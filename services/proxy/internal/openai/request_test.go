package openai

import (
	"encoding/json"
	"os"
	"testing"
)

func TestDecodeOpenCodeToolResult(t *testing.T) {
	body, err := os.ReadFile("../../../../tests/conformance/opencode/2.5.1-read-result.json")
	if err != nil {
		t.Fatal(err)
	}
	request, err := DecodeRequest(body)
	if err != nil {
		t.Fatal(err)
	}
	if request.Model != "test-model" || !request.Stream {
		t.Fatalf("unexpected model or stream flag: %q, %t", request.Model, request.Stream)
	}
	checkJSON(t, request.StreamOptions, `{"include_usage":true}`)
	if request.MaxCompletionTokens == nil || *request.MaxCompletionTokens != 1024 {
		t.Fatal("expected a limit of 1024 completion tokens")
	}
	if len(request.Messages) != 4 {
		t.Fatalf("got %d messages, want 4", len(request.Messages))
	}
	checkJSON(t, request.Messages[1:], `[
		{"role":"user","content":"Read note.txt and tell me the color."},
		{"role":"assistant","content":null,"tool_calls":[{
			"id":"call_read_note","type":"function","function":{"name":"read","arguments":"{\"path\":\"note.txt\"}"}
		}]},
		{"role":"tool","tool_call_id":"call_read_note","content":"Read file note.txt, lines 1-1\n1: violet"}
	]`)

	var captured struct{ Tools json.RawMessage }
	if err := json.Unmarshal(body, &captured); err != nil {
		t.Fatal(err)
	}
	checkJSON(t, request.Tools, string(captured.Tools))
}

func TestLevelZeroRequestPreservesInput(t *testing.T) {
	// Synthetic input covers structured content, an unknown option, and a number beyond float64 integer precision.
	const input = `{
		"messages": [{"role":"user","content":[{"type":"text","text":"hello"}]}],
		"unknown": 9007199254740993, "temperature": 1.00
	}
`
	body := []byte(input)
	request, err := DecodeRequest(body)
	if err != nil {
		t.Fatal(err)
	}
	if request.Stream || request.StreamOptions != nil {
		t.Fatal("omitted stream options must allow a complete reply")
	}
	if len(request.Messages) != 1 || string(request.Messages[0].Content) != `[{"type":"text","text":"hello"}]` {
		t.Fatalf("lost structured content: %+v", request.Messages)
	}
	clear(body)
	if string(request.RawBody) != input {
		t.Errorf("forwarded bytes differ from the input: %q", request.RawBody)
	}
}

func TestDecodeRequestRejectsInvalidObjects(t *testing.T) {
	for _, input := range []string{"null", "[]", `{"messages":`, `{"stream":"false"}`} {
		if _, err := DecodeRequest([]byte(input)); err == nil {
			t.Errorf("expected an error for %s", input)
		}
	}
}
