package gates

import (
	"encoding/json"
	"os"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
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
	var task []Execution
	for i := 0; i < len(recording.Messages); i += 2 {
		call := recording.Messages[i].ToolCalls[0]
		result := recording.Messages[i+1]
		var visible string
		if err := json.Unmarshal(result.Content, &visible); err != nil {
			t.Fatal(err)
		}
		task = append(task, Execution{Call: call, ResultID: result.ToolCallID, ResultText: visible})
	}
	for _, enabled := range []bool{false, true} {
		gate := LoopGate{Enabled: enabled}
		if err := gate.CheckCalls(task[:1], []openai.ToolCall{recording.Proposal}); err != nil {
			t.Fatalf("one execution: %v", err)
		}
		err := gate.CheckReply(task, openai.AssistantReply{ToolCalls: []openai.ToolCall{recording.Proposal}})
		if (err != nil) != (enabled && recording.Repeat) {
			t.Fatalf("switch %v, expected repeat %v, got %v", enabled, recording.Repeat, err)
		}
		if err := gate.CheckCalls(nil, []openai.ToolCall{recording.Proposal}); err != nil {
			t.Fatalf("inherited a call from the previous task: %v", err)
		}
	}
}

func TestCallEvidence(t *testing.T) {
	call := openai.ToolCall{ID: "one", Function: openai.FunctionCall{Name: "read", Arguments: `{"path":"a","line":3}`}}
	first := Execution{Call: call, ResultID: "one", ResultText: "missing"}
	second := first
	second.Call.ID, second.ResultID = "two", "two"
	proposal := call
	proposal.Function.Arguments = `{ "line": 3, "path": "a" }`
	gate := LoopGate{Enabled: true}
	different := proposal
	different.Function.Arguments = `{"path":"b","line":3}`
	failure := gate.CheckCalls([]Execution{first, second}, []openai.ToolCall{different, proposal})
	if failure == nil || failure.Call != 2 || failure.Check != "loop" ||
		failure.Reason != `tool "read" already ran twice with the same arguments and the same result` {
		t.Fatalf("wrong repair reason for the second proposal: %+v", failure)
	}
	for _, test := range []struct {
		name   string
		change func(*Execution)
	}{
		{"missing result", func(e *Execution) { e.ResultID = "" }},
		{"unmatched result", func(e *Execution) { e.ResultID = "other" }},
		{"missing text", func(e *Execution) { e.ResultText = "" }},
		{"same execution", func(e *Execution) { *e = first }},
		{"changed argument", func(e *Execution) { e.Call.Function.Arguments = `{"line":4,"path":"a"}` }},
		{"other tool", func(e *Execution) { e.Call.Function.Name = "write" }},
	} {
		t.Run(test.name, func(t *testing.T) {
			last := second
			test.change(&last)
			if err := gate.CheckCalls([]Execution{first, last}, []openai.ToolCall{proposal}); err != nil {
				t.Fatal(err)
			}
		})
	}
}
