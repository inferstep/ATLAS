package gates

import (
	"encoding/json"
	"os"
	"slices"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/transcript"
)

func TestRecordedCalls(t *testing.T) {
	data, err := os.ReadFile("testdata/loops/calls.json")
	if err != nil {
		t.Fatal(err)
	}
	var cases []recordedCalls
	if err := json.Unmarshal(data, &cases); err != nil || len(cases) != 2 {
		t.Fatalf("read %d call recordings: %v", len(cases), err)
	}
	for _, recording := range cases {
		t.Run(recording.Source, recording.checkCalls)
	}
}

type recordedCalls struct {
	Source   string
	Messages []openai.Message
	Proposal openai.ToolCall
	Repeat   bool
}

func (recording recordedCalls) checkCalls(t *testing.T) {
	proposals := []openai.ToolCall{recording.Proposal}
	history := transcript.Derive(recording.Messages, transcript.AgentTurn, nil)
	off := LoopGate{}
	if err := off.CheckCalls(history, proposals); err != nil {
		t.Fatalf("switch off: %v", err)
	}
	gate := LoopGate{Enabled: true}
	if err := gate.CheckCalls(history, proposals); (err != nil) != recording.Repeat {
		t.Fatalf("expected repeat %v, got %v", recording.Repeat, err)
	}
	// The count is two executions. One execution is below the count.
	one := transcript.Derive(recording.Messages[:2], transcript.AgentTurn, nil)
	if err := gate.CheckCalls(one, proposals); err != nil {
		t.Fatalf("one execution: %v", err)
	}
	next := append(slices.Clone(recording.Messages), openai.Message{Role: "user", Content: json.RawMessage(`"Next task."`)})
	fresh := transcript.Derive(next, transcript.AgentTurn, map[int]transcript.UserOrigin{len(recording.Messages): transcript.Typed})
	if err := gate.CheckCalls(fresh, proposals); err != nil {
		t.Fatalf("inherited a call from the previous task: %v", err)
	}
}

func TestCallEvidence(t *testing.T) {
	execution := func(id, name, arguments, result string) []openai.Message {
		content, _ := json.Marshal(result)
		return []openai.Message{
			{Role: "assistant", ToolCalls: []openai.ToolCall{{ID: id, Type: "function", Function: openai.FunctionCall{Name: name, Arguments: arguments}}}},
			{Role: "tool", ToolCallID: id, Content: content},
		}
	}
	first := execution("one", "read", `{"path":"a","line":3}`, "missing")
	proposal := openai.ToolCall{ID: "three", Function: openai.FunctionCall{Name: "read", Arguments: `{ "line": 3.0, "path": "a" }`}}
	different := openai.ToolCall{ID: "four", Function: openai.FunctionCall{Name: "read", Arguments: `{"path":"b","line":3}`}}
	gate := LoopGate{Enabled: true}

	repeated := transcript.Derive(slices.Concat(first, execution("two", "read", `{"line":3,"path":"a"}`, "missing")), transcript.AgentTurn, nil)
	failure := gate.CheckCalls(repeated, []openai.ToolCall{different, proposal})
	if failure == nil || failure.Call != 2 || failure.Check != "loop" ||
		failure.Reason != `tool "read" already ran twice with the same arguments and the same result` {
		t.Fatalf("wrong repair reason for the second proposal: %+v", failure)
	}

	unmatched := execution("two", "read", `{"path":"a","line":3}`, "missing")
	unmatched[1].ToolCallID = "other"
	for name, second := range map[string][]openai.Message{
		"changed result":    execution("two", "read", `{"path":"a","line":3}`, "found"),
		"missing result":    execution("two", "read", `{"path":"a","line":3}`, "missing")[:1],
		"unmatched result":  unmatched,
		"empty result":      execution("two", "read", `{"path":"a","line":3}`, ""),
		"same execution":    execution("one", "read", `{"path":"a","line":3}`, "missing"),
		"result seen twice": first[1:],
		"changed argument":  execution("two", "read", `{"path":"a","line":4}`, "missing"),
		"other tool":        execution("two", "write", `{"path":"a","line":3}`, "missing"),
	} {
		t.Run(name, func(t *testing.T) {
			history := transcript.Derive(slices.Concat(first, second), transcript.AgentTurn, nil)
			if err := gate.CheckCalls(history, []openai.ToolCall{proposal}); err != nil {
				t.Fatal(err)
			}
		})
	}
}
