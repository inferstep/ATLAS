package transcript

import (
	"encoding/json"
	"reflect"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

func TestOnlyTypedRowsStartTasks(t *testing.T) {
	const recovery = "Your last response hit the output token limit"
	messages := []openai.Message{
		{Role: "user", Content: json.RawMessage(`"An unlabeled message"`)},
		{Role: "user", Content: json.RawMessage(`[{"type":"text","text":"Read "},{"type":"text","text":"this.\n"}]`)},
		{Role: "assistant", Content: json.RawMessage(`"A partial reply"`)},
		{Role: "user", Content: json.RawMessage(`"Your last response hit the output token limit"`)},
		{Role: "assistant", Content: json.RawMessage(`"Done"`)},
		{Role: "user", Content: json.RawMessage(`"Your last response hit the output token limit"`)},
	}
	origins := map[int]UserOrigin{1: Typed, 3: Client, 5: Typed}
	got := Derive(messages, AgentTurn, origins)
	if len(got.Facts) != len(messages) {
		t.Fatalf("got %d facts, want %d", len(got.Facts), len(messages))
	}
	for i, want := range []struct {
		task, request int
		kind          Kind
		text          string
	}{
		{0, 0, UnknownUser, "An unlabeled message"},
		{1, 1, TypedUser, "Read this.\n"},
		{1, 1, AssistantText, "A partial reply"},
		{1, 2, ClientContinuation, recovery},
		{1, 2, AssistantText, "Done"},
		{2, 1, TypedUser, recovery},
	} {
		fact := got.Facts[i]
		if fact.Task != want.task || fact.Request != want.request || fact.Message != i || fact.Kind != want.kind || fact.Text == nil || *fact.Text != want.text {
			t.Errorf("row %d: got %+v, want %+v", i, fact, want)
		}
	}
	if side := Derive(messages, SideCall, origins); !reflect.DeepEqual(side, Transcript{}) {
		t.Fatalf("side call contributed work: %+v", side)
	}
}

func TestClientWritten(t *testing.T) {
	clientRows := []string{"The reply was cut", "The reply was stopped"}
	for _, test := range []struct {
		name       string
		role       string
		content    string
		clientRows []string
		want       bool
	}{
		{"a user row that starts with an entry", "user", `"The reply was stopped. Continue."`, clientRows, true},
		{"a user row that quotes an entry after other words", "user", `"Copy the words \"The reply was cut\"."`, clientRows, false},
		{"a nil list", "user", `"The reply was cut. Continue."`, nil, false},
		{"an empty entry", "user", `"Fix the test."`, []string{""}, false},
		{"an array of text parts", "user", `[{"type":"text","text":"The reply was cut. Continue."}]`, clientRows, false},
		{"an assistant row", "assistant", `"The reply was cut. Continue."`, clientRows, false},
	} {
		message := openai.Message{Role: test.role, Content: json.RawMessage(test.content)}
		if got := ClientWritten(message, test.clientRows); got != test.want {
			t.Errorf("%s: got %t, want %t", test.name, got, test.want)
		}
	}
}

func TestResultsLinkToRequestsInObservedOrder(t *testing.T) {
	request, err := openai.DecodeRequest([]byte(`{
		"messages": [
			{"role":"user","content":"Update the file and run the checks."},
			{"role":"assistant","content":null,"tool_calls":[
				{"id":"w","function":{"name":"write","arguments":"{\"path\":\"requested.txt\",\"content\":\"hello\"}"}},
				{"id":"c","function":{"name":"command","arguments":"{\"command\":\"make check\"}"}}
			]},
			{"role":"tool","tool_call_id":"c","content":"  stdout\nFAIL?\n\tstderr\r\n"},
			{"role":"tool","tool_call_id":"w","content":"Wrote reported.txt"},
			{"role":"assistant","tool_calls":[
				{"id":"w2","function":{"name":"write","arguments":"{ \"content\" : \"hello\", \"path\" : \"requested.txt\" }"}}
			]},
			{"role":"tool","tool_call_id":"w2","content":"Error: permission denied"}
		]
	}`))
	if err != nil {
		t.Fatal(err)
	}
	got := Derive(request.Messages, AgentTurn, map[int]UserOrigin{0: Typed})
	if len(got.Facts) != 7 || got.Task != 1 || got.Request != 3 {
		t.Fatalf("result history: %+v", got)
	}
	for _, want := range []struct {
		row, message, request       int
		id, name, arguments, output string
	}{
		{3, 2, 2, "c", "command", `{"command":"make check"}`, "  stdout\nFAIL?\n\tstderr\r\n"},
		{4, 3, 2, "w", "write", `{"path":"requested.txt","content":"hello"}`, "Wrote reported.txt"},
		{6, 5, 3, "w2", "write", `{ "content" : "hello", "path" : "requested.txt" }`, "Error: permission denied"},
	} {
		result := got.Facts[want.row]
		call, ok := got.CallForResult(result)
		if !ok || call.ID != want.id || call.Name != want.name || call.Arguments != want.arguments {
			t.Errorf("%s linked to %+v", want.id, call)
		}
		expected := Fact{Task: 1, Request: want.request, Message: want.message, Kind: ToolResult, ID: want.id, Text: &want.output}
		if !reflect.DeepEqual(result, expected) {
			t.Errorf("row %d: got %+v, want %+v", want.row, result, expected)
		}
	}
	if !got.Facts[1].SameToolRequest(got.Facts[5]) || got.Facts[1].ID == got.Facts[5].ID {
		t.Fatal("two distinct calls requested the same write")
	}
}

func TestMissingAndUnrecognizedEvidence(t *testing.T) {
	call := openai.ToolCall{ID: "x", Function: openai.FunctionCall{Name: "unknown", Arguments: "{broken"}}
	messages := []openai.Message{
		{Role: "user", Content: json.RawMessage(`"Try it"`)},
		{Role: "assistant", ToolCalls: []openai.ToolCall{call}},
		{Role: "tool", ToolCallID: "orphan", Content: json.RawMessage(`"orphan result"`)},
		{Role: "tool", ToolCallID: "x", Content: json.RawMessage(`[{"type":"image","data":"opaque"}]`)},
		{Role: "tool", ToolCallID: "x", Content: json.RawMessage(`null`)},
		{Role: "tool", ToolCallID: "x"},
		{Role: "tool", ToolCallID: "x", Content: json.RawMessage(`""`)},
	}
	got := Derive(messages, AgentTurn, map[int]UserOrigin{0: Typed})
	orphan, cleared := "orphan result", ""
	want := []Fact{
		{Task: 1, Request: 1, Message: 1, Kind: ToolCall, ID: "x", Name: "unknown", Arguments: "{broken"},
		{Task: 1, Request: 2, Message: 2, Kind: ToolResult, ID: "orphan", Text: &orphan},
		{Task: 1, Request: 2, Message: 3, Kind: ToolResult, ID: "x", RawContent: json.RawMessage(`[{"type":"image","data":"opaque"}]`)},
		{Task: 1, Request: 2, Message: 4, Kind: ToolResult, ID: "x", RawContent: json.RawMessage(`null`)},
		{Task: 1, Request: 2, Message: 5, Kind: ToolResult, ID: "x"},
		{Task: 1, Request: 2, Message: 6, Kind: ToolResult, ID: "x", Text: &cleared},
	}
	if len(got.Facts) != len(messages) || !reflect.DeepEqual(got.Facts[1:], want) {
		t.Fatalf("unexpected evidence: %+v", got.Facts)
	}
	if _, ok := got.CallForResult(got.Facts[2]); ok {
		t.Fatal("an unmatched result linked to a call")
	}
	for _, observation := range got.Facts[3:] {
		if linked, ok := got.CallForResult(observation); !ok || !reflect.DeepEqual(linked, got.Facts[1]) {
			t.Fatalf("result %d lost its call", observation.Message)
		}
	}
}

func TestEquivalentToolArguments(t *testing.T) {
	for _, tc := range []struct {
		left, right string
		equal       bool
	}{
		{`{"a":[{"b":1,"c":"x"},null]}`, `{ "a" : [ {"c":"x","b":1.0}, null ] }`, true},
		{`{"n":-0}`, `{"n":0e80}`, true},
		{`{"n":-0.01200}`, `{"n":-12E-3}`, true},
		{`{"n":9007199254740992}`, `{"n":9007199254740993}`, false},
		{`{"n":[1,2]}`, `{"n":[2,1]}`, false},
		{`{"n":1}`, `{"n":"1"}`, false},
		{`{"n":true}`, `{"n":[]}`, false},
		{`{}`, `{} trailing`, false},
		{`null`, `null`, false},
		{"", "", false},
	} {
		left := Fact{Kind: ToolCall, Name: "tool", Arguments: tc.left}
		right := Fact{Kind: ToolCall, Name: "tool", Arguments: tc.right}
		if left.SameToolRequest(right) != tc.equal {
			t.Errorf("compare %q with %q: want %t", tc.left, tc.right, tc.equal)
		}
		right.Name = "another tool"
		if left.SameToolRequest(right) {
			t.Errorf("matched different tools with arguments %q and %q", tc.left, tc.right)
		}
	}
}

func TestTextPartBoundaries(t *testing.T) {
	const parts = `[{"type":"text","text":"a"},{"type":"text","text":"b"}]`
	messages := []openai.Message{
		{Role: "user", Content: json.RawMessage(parts)},
		{Role: "user", Content: json.RawMessage(`"ab"`)},
	}
	got := Derive(messages, AgentTurn, map[int]UserOrigin{0: Typed, 1: Client})
	if len(got.Facts) != 2 {
		t.Fatalf("got %d facts, want 2", len(got.Facts))
	}
	for i, fact := range got.Facts {
		if fact.Text == nil || *fact.Text != "ab" {
			t.Errorf("fact %d: got text %v, want \"ab\"", i, fact.Text)
		}
	}
	if string(got.Facts[0].RawContent) != parts {
		t.Errorf("array fact raw content %s, want %s", got.Facts[0].RawContent, parts)
	}
	if got.Facts[1].RawContent != nil {
		t.Errorf("plain string fact has raw content %s", got.Facts[1].RawContent)
	}
}
