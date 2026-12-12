package gates

import (
	"bytes"
	"encoding/json"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

type replayCase struct {
	Name      string `json:"case"`
	Calls     []openai.FunctionCall
	Content   *string
	Reasoning string
	Finish    string
	Want      []Failure
}

func TestFormReplay(t *testing.T) {
	data, err := os.ReadFile("testdata/cases.json")
	if err != nil {
		t.Fatal(err)
	}
	var groups []struct {
		Source string
		Tools  []openai.Tool
		Cases  []replayCase
	}
	if err := json.Unmarshal(data, &groups); err != nil {
		t.Fatal(err)
	}
	for _, group := range groups {
		for _, enabled := range []bool{false, true} {
			form, err := NewForm(enabled, group.Tools)
			if err != nil {
				t.Fatal(err)
			}
			for _, tc := range group.Cases {
				t.Run(group.Source+"/"+tc.Name+"/enabled="+strconv.FormatBool(enabled), func(t *testing.T) {
					checkReplayCase(t, form, tc, enabled)
				})
			}
		}
	}
}

func TestFormForbiddenPropertyReplay(t *testing.T) {
	tools := []openai.Tool{{Type: "function", Function: openai.FunctionDefinition{
		Name:       "edit",
		Parameters: json.RawMessage(`{"type":"object","properties":{"path":{"type":"string"}},"additionalProperties":false}`),
	}}}
	// The extra fields carry sample values. The reason must name the fields and omit the values.
	cases := []replayCase{
		{
			Calls: []openai.FunctionCall{{Name: "edit", Arguments: `{"path":"notes.md","other":"sample-value"}`}},
			Want:  []Failure{{Call: 1, Check: "additionalProperties", Path: "", Reason: "additional properties 'other' not allowed"}},
		},
		// The names are in reverse order, so an unsorted reason cannot pass.
		{
			Calls: []openai.FunctionCall{{Name: "edit", Arguments: `{"path":"notes.md","gamma":"c","beta":"b","alpha":"a"}`}},
			Want:  []Failure{{Call: 1, Check: "additionalProperties", Path: "", Reason: "additional properties 'alpha', 'beta', 'gamma' not allowed"}},
		},
	}
	for _, tc := range cases {
		for _, enabled := range []bool{false, true} {
			form, err := NewForm(enabled, tools)
			if err != nil {
				t.Fatal(err)
			}
			checkReplayCase(t, form, tc, enabled)
		}
	}
}

func TestFormFailureOrder(t *testing.T) {
	cases := []struct {
		parameters string
		arguments  string
		want       Failure
	}{
		{
			parameters: `{"type":"object","properties":{"a":{"type":"string"},"b":{"type":"integer"}}}`,
			arguments:  `{"b":"x","a":1}`,
			want:       Failure{Call: 1, Check: "type", Path: "/a"},
		},
		{
			parameters: `{"type":"object","properties":{"a":{"type":"string"}},"additionalProperties":false}`,
			arguments:  `{"a":1,"extra":2}`,
			want:       Failure{Call: 1, Check: "additionalProperties", Path: ""},
		},
		{
			parameters: `{"type":"object","properties":{"l":{"type":"array","items":{"type":"string"}}}}`,
			arguments:  `{"l":["s","s",1,"s","s","s","s","s","s","s",1]}`,
			want:       Failure{Call: 1, Check: "type", Path: "/l/2"},
		},
		{
			parameters: `{"type":"object","patternProperties":{"^a":{"type":"integer"},"a$":{"type":"boolean"}}}`,
			arguments:  `{"a":"x"}`,
			want:       Failure{Call: 1, Check: "type", Path: "/a", Reason: "got string, want integer"},
		},
		{
			parameters: `{"type":"object","dependentRequired":{"x":["p"],"y":["q"]}}`,
			arguments:  `{"x":1,"y":1}`,
			want:       Failure{Call: 1, Check: "dependentRequired", Path: "", Reason: "properties 'p' required, if 'x' exists"},
		},
		{
			parameters: `{"type":"object","additionalProperties":{"type":"integer"}}`,
			arguments:  `{"9":"x","10":"x","1a":"x"}`,
			want:       Failure{Call: 1, Check: "type", Path: "/9"},
		},
		{
			parameters: `{"type":"object","additionalProperties":{"type":"integer"}}`,
			arguments:  `{"1":"x","01":"x"}`,
			want:       Failure{Call: 1, Check: "type", Path: "/1"},
		},
	}
	for _, tc := range cases {
		tools := []openai.Tool{{Type: "function", Function: openai.FunctionDefinition{
			Name:       "edit",
			Parameters: json.RawMessage(tc.parameters),
		}}}
		call := replayCase{Calls: []openai.FunctionCall{{Name: "edit", Arguments: tc.arguments}}, Want: []Failure{tc.want}}
		for _, enabled := range []bool{false, true} {
			form, err := NewForm(enabled, tools)
			if err != nil {
				t.Fatal(err)
			}
			// The map order changes from run to run, so a single check can find the expected failure by chance.
			for range 100 {
				checkReplayCase(t, form, call, enabled)
			}
		}
	}
}

func checkReplayCase(t *testing.T, form Form, tc replayCase, enabled bool) {
	t.Helper()
	message := openai.Message{Role: "assistant", ReasoningContent: tc.Reasoning}
	message.Content = marshal(t, tc.Content)
	selected := openai.SelectedReply{Content: tc.Content, FinishReason: tc.Finish}
	var tails []openai.ToolCallDelta
	for i, fn := range tc.Calls {
		id := "sample-" + strconv.Itoa(i)
		message.ToolCalls = append(message.ToolCalls, openai.ToolCall{ID: id, Type: "function", Function: fn})
		nameMid, mid := len(fn.Name)/2, len(fn.Arguments)/2
		selected.ToolCalls = append(selected.ToolCalls, openai.ToolCallDelta{
			Index: i, ID: id, Type: "function", Function: &openai.FunctionDelta{Name: fn.Name[:nameMid], Arguments: fn.Arguments[:mid]},
		})
		tails = append(tails, openai.ToolCallDelta{Index: i, Function: &openai.FunctionDelta{Name: fn.Name[nameMid:], Arguments: fn.Arguments[mid:]}})
	}
	selected.ToolCalls = append(selected.ToolCalls, tails...)
	var reply openai.AssistantReply
	if err := json.Unmarshal(marshal(t, message), &reply); err != nil {
		t.Fatal(err)
	}
	beforeReply, beforeStream := marshal(t, reply), marshal(t, selected)
	want := tc.Want
	if !enabled {
		want = nil
	}
	got, err := form.Check(reply, tc.Finish)
	checkFailures(t, got, want, err)
	got, err = form.CheckStream(selected)
	checkFailures(t, got, want, err)
	if !bytes.Equal(beforeReply, marshal(t, reply)) || !bytes.Equal(beforeStream, marshal(t, selected)) {
		t.Fatal("validation changed the candidate")
	}
}

func marshal(t *testing.T, value any) []byte {
	t.Helper()
	b, err := json.Marshal(value)
	if err != nil {
		t.Fatal(err)
	}
	return b
}

func checkFailures(t *testing.T, got, want []Failure, err error) {
	t.Helper()
	if err != nil {
		t.Fatal(err)
	}
	if len(got) != len(want) {
		t.Fatalf("got %+v, want %+v", got, want)
	}
	for i, w := range want {
		g := got[i]
		if g.Call != w.Call || g.Check != w.Check || g.Path != w.Path || g.Reason == "" {
			t.Fatalf("got %+v, want %+v", g, w)
		}
		if w.Reason != "" && g.Reason != w.Reason {
			t.Fatalf("reason %q, want %q", g.Reason, w.Reason)
		}
	}
}

func TestFormDefinitions(t *testing.T) {
	file := filepath.Join(t.TempDir(), "parameters.json")
	if err := os.WriteFile(file, []byte(`{"type":"object"}`), 0600); err != nil {
		t.Fatal(err)
	}
	for _, raw := range []string{
		`{"type":7}`, `{"properties":{"body":{"type":"word"}}}`, `null`,
		`{"$ref":"file://` + file + `"}`, `{"$ref":"https://example.invalid/tool.json"}`,
	} {
		tools := []openai.Tool{{Type: "function", Function: openai.FunctionDefinition{Name: "read", Parameters: json.RawMessage(raw)}}}
		if _, err := NewForm(true, tools); err == nil {
			t.Errorf("accepted invalid or external definition %s", raw)
		}
		if _, err := NewForm(false, tools); err != nil {
			t.Errorf("disabled gate compiled %s: %v", raw, err)
		}
	}

	tool := openai.Tool{Type: "function", Function: openai.FunctionDefinition{Name: "read"}}
	if _, err := NewForm(true, []openai.Tool{tool, tool}); err == nil {
		t.Error("accepted duplicate tool definitions")
	}
	form, err := NewForm(true, []openai.Tool{tool})
	if err != nil {
		t.Fatal(err)
	}
	checkReplayCase(t, form, replayCase{
		Calls: []openai.FunctionCall{{Name: "read", Arguments: "{}"}, {Name: "read", Arguments: `{"x":1}`}, {Name: "other"}},
		Want:  []Failure{{Call: 2, Check: "maxProperties"}, {Call: 3, Check: "unknown"}},
	}, true)
	checkReplayCase(t, form, replayCase{
		Calls: []openai.FunctionCall{{Name: "re"}}, Finish: "length", Want: []Failure{{Call: 1, Check: "length"}},
	}, true)
	bypass, err := NewForm(true, nil)
	if err != nil {
		t.Fatal(err)
	}
	checkReplayCase(t, bypass, replayCase{}, true)
}

func TestFormLocalReference(t *testing.T) {
	schema := json.RawMessage(`{"$defs":{"text":{"type":"string"}},"properties":{"a/b~":{"$ref":"#/$defs/text"}}}`)
	form, err := NewForm(true, []openai.Tool{{Type: "function", Function: openai.FunctionDefinition{Name: "edit", Parameters: schema}}})
	if err != nil {
		t.Fatal(err)
	}
	checkReplayCase(t, form, replayCase{
		Calls: []openai.FunctionCall{{Name: "edit", Arguments: `{"a/b~":123}`}},
		Want:  []Failure{{Call: 1, Check: "type", Path: "/a~1b~0"}},
	}, true)

	failures, err := form.CheckStream(openai.SelectedReply{ToolCalls: []openai.ToolCallDelta{{Index: 1000}}})
	if err != nil || len(failures) != 1 || failures[0].Check != "index" {
		t.Fatalf("sparse call indices: %v, %v", failures, err)
	}
}

func TestFormSchemaEvaluationFault(t *testing.T) {
	schema := json.RawMessage(`{"anyOf":[{"type":"string"},{"$ref":"#"}]}`)
	form, err := NewForm(true, []openai.Tool{{Type: "function", Function: openai.FunctionDefinition{Name: "edit", Parameters: schema}}})
	if err != nil {
		t.Fatal(err)
	}
	reply := openai.AssistantReply{ToolCalls: []openai.ToolCall{{Function: openai.FunctionCall{Name: "edit", Arguments: "{}"}}}}
	failures, err := form.Check(reply, "tool_calls")
	if err == nil || !strings.Contains(err.Error(), "schema") || len(failures) != 0 {
		t.Fatalf("schema evaluation fault: got failures %v, error %v", failures, err)
	}
	fault := reply.ToolCalls[0]
	bad := openai.ToolCall{Function: openai.FunctionCall{Name: "unknown", Arguments: "{}"}}
	for _, calls := range [][]openai.ToolCall{{fault, bad}, {bad, fault}} {
		failures, err := form.Check(openai.AssistantReply{ToolCalls: calls}, "tool_calls")
		if err != nil || len(failures) != 1 || failures[0].Check != "unknown" {
			t.Fatal("a validator fault masked a known invalid sibling")
		}
	}
}
