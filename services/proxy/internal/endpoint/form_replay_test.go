package endpoint

import (
	"bytes"
	"encoding/json"
	"fmt"
	"maps"
	"net/http"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/gates"
	"github.com/itigges22/atlas-proxy/internal/gates/gatestest"
	"github.com/itigges22/atlas-proxy/internal/openai"
)

const fixtureDir = "../gates/testdata"

type replayInput struct {
	source  string
	body    map[string]json.RawMessage
	initial clientReply
	stream  string
	failed  []gates.Failure
	repair  *openai.AssistantReply
}

type replayTotals struct {
	Rows, ValidCalls, InvalidCalls, Empty, Repaired, Reported, Controls, Altered, Extra, Probes int
}

func replayThroughRoute(t *testing.T, row replayInput, stream, on bool, totals *replayTotals) {
	t.Helper()
	fields := maps.Clone(row.body)
	fields["stream"] = wireJSON(t, stream)
	if !stream {
		delete(fields, "stream_options")
	}
	body := wireJSON(t, fields)
	wire := row.stream
	if !stream || wire == "" {
		wire = engineWire(t, row.initial.message, row.initial.finish, *row.initial.usage, stream)
	}
	x := scriptedRoute(t, on, nil, func(call int, _ *http.Request) (*http.Response, error) {
		if call > 1 && row.repair != nil {
			return wireResponse(200, engineWire(t, *row.repair, "tool_calls", *row.initial.usage, stream)), nil
		}
		return wireResponse(200, wire), nil
	})
	w := x.post(body)
	got := readClient(t, w.Body.String(), stream && w.Code == 200)
	totals.Rows++
	totals.Extra += len(x.generations) - 1
	totals.Probes += x.probes
	if len(x.generations) != row.expectedCalls(on) {
		t.Fatalf("got %d generations for %s", len(x.generations), row.source)
	}
	if !on && (len(x.generations) != 1 || !bytes.Equal(body, x.generations[0])) {
		t.Fatal("off changed the engine request")
	}
	totals.countDelivery(t, row, got, on, len(x.generations))
}

func (row replayInput) expectedCalls(on bool) int {
	if !on || len(row.failed) == 0 || row.stream != "" {
		return 1
	} // The recorded failures spent their entire allowance.
	if row.repair != nil {
		return 2
	}
	return 3
}

func (totals *replayTotals) countDelivery(t *testing.T, row replayInput, got clientReply, on bool, calls int) {
	t.Helper()
	if len(row.failed) == 0 {
		totals.Controls++
		if calls != 1 || !sameVisible(got, row.initial) {
			totals.Altered++
			t.Fatal("changed a frozen valid control")
		}
	}
	if got.failure != "" {
		row.checkReported(t, got, on)
		totals.Reported++
		return
	}
	if on && len(row.failed) > 0 {
		if row.repair == nil || !reflect.DeepEqual(row.repair.ToolCalls, got.message.ToolCalls) {
			t.Fatal("delivered an invalid or unexpected repair")
		}
		totals.Repaired += len(row.failed)
	} else if !sameVisible(got, row.initial) {
		t.Fatal("forwarded reply differs from frozen source")
	}
	invalid := 0
	if !on {
		invalid = row.invalidCalls()
	}
	totals.ValidCalls += len(got.message.ToolCalls) - invalid
	totals.InvalidCalls += invalid
	if len(got.message.ToolCalls) == 0 && (got.message.Content == nil || strings.TrimSpace(*got.message.Content) == "") {
		totals.Empty++
	}
}

func (row replayInput) invalidCalls() int {
	n := 0
	for _, failure := range row.failed {
		if failure.Call != 0 {
			n++
		}
	}
	return n
}

func (row replayInput) checkReported(t *testing.T, got clientReply, on bool) {
	t.Helper()
	if !on || row.repair != nil || len(row.failed) == 0 || len(got.message.ToolCalls) > 0 || got.message.Content != nil || got.finish != "" {
		t.Fatal("unexpected error or partial reply")
	}
	if !strings.Contains(got.failure, "form check "+row.failed[0].Check+" failed") {
		t.Fatal("reported a different failure")
	}
}

func sameVisible(a, b clientReply) bool {
	return a.failure == "" && a.finish == b.finish && reflect.DeepEqual(a.message.Content, b.message.Content) && reflect.DeepEqual(a.message.ToolCalls, b.message.ToolCalls)
}

func measureRows(t *testing.T, rows []replayInput) {
	t.Helper()
	for _, stream := range []bool{false, true} {
		for _, on := range []bool{false, true} {
			counts := map[string]*replayTotals{}
			for _, row := range rows {
				total := counts[row.source]
				if total == nil {
					total = &replayTotals{}
					counts[row.source] = total
				}
				replayThroughRoute(t, row, stream, on, total)
			}
			for source, count := range counts {
				t.Logf("%s stream=%t checks=%t %+v", source, stream, on, *count)
			}
		}
	}
}

type publicFormCase struct {
	Calls     []openai.FunctionCall
	Content   *string
	Reasoning string
	Finish    string
	Want      []gates.Failure
}

func TestRegisteredFormReplay(t *testing.T) {
	data := gatestest.ReadVerified(t, filepath.Join(fixtureDir, "cases.json"), "be41918ec231dc820ec970383d72638b1284e4d45a3f86b6dfccb24359f03f85")
	var groups []struct {
		Source string
		Tools  json.RawMessage
		Cases  []publicFormCase
	}
	if json.Unmarshal(data, &groups) != nil {
		t.Fatal("invalid public fixture")
	}
	var rows []replayInput
	for _, group := range groups {
		for i, tc := range group.Cases {
			row := tc.input(group.Source, group.Tools)
			msg := row.initial.message
			if row.source == "historical" && i == 0 {
				fixed := msg
				fixed.ToolCalls = append([]openai.ToolCall(nil), msg.ToolCalls...)
				fixed.ToolCalls[0].Function.Arguments = `{"body":"pass"}`
				row.repair = &fixed // Scripted removal of the extra key. No historic repair response exists.
			}
			rows = append(rows, row)
		}
	}
	measureRows(t, rows)
}

func (tc publicFormCase) input(group string, tools json.RawMessage) replayInput {
	msg := openai.AssistantReply{Role: "assistant", Content: tc.Content, ReasoningContent: tc.Reasoning}
	for j, fn := range tc.Calls {
		msg.ToolCalls = append(msg.ToolCalls, openai.ToolCall{ID: fmt.Sprintf("sample-%d", j), Type: "function", Function: fn})
	}
	finish := tc.Finish
	if finish == "" {
		finish = "stop"
		if len(tc.Calls) > 0 {
			finish = "tool_calls"
		}
	}
	source := "public invalid"
	if group == "issue 217 reconstructions" {
		source = "historical"
	} else if len(tc.Want) == 0 {
		source = "public controls"
	}
	return replayInput{source: source, body: map[string]json.RawMessage{"tools": tools, "messages": json.RawMessage(`[{"role":"user","content":"sample"}]`)},
		initial: clientReply{message: msg, finish: finish, usage: &openai.Usage{CompletionTokens: 7}}, failed: tc.Want}
}

func TestRegisteredCalibrationReplay(t *testing.T) {
	var rows []replayInput
	missing := 0
	gatestest.EachRecording(t, os.Getenv("ATLAS_FORM_CALIBRATION"), fixtureDir, func(raw []byte, label string) {
		var capture struct {
			Body  map[string]json.RawMessage
			Reply *string
		}
		if json.Unmarshal(raw, &capture) != nil {
			t.Fatal("invalid calibration row")
		}

		if capture.Reply == nil {
			if label != "missing" {
				t.Fatal("missing captured reply")
			}
			missing++
			return
		}
		row := replayInput{body: capture.Body, stream: *capture.Reply, source: "private " + label, initial: readClient(t, *capture.Reply, true)}
		if label == "length" {
			row.failed = []gates.Failure{{Call: 1, Check: label}}
		}
		if label == "empty" {
			row.failed = []gates.Failure{{Check: label}}
		}
		rows = append(rows, row)
	})
	if len(rows) != 810 || missing != 28 {
		t.Fatal("recording count changed")
	}
	measureRows(t, rows)
}
