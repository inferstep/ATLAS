package openai

import (
	"encoding/json"
	"reflect"
	"testing"
)

// Compare complete JSON values, including the absence of extra fields.
func checkJSON(t *testing.T, value any, expected string) {
	t.Helper()
	data, err := json.Marshal(value)
	if err != nil {
		t.Fatal(err)
	}
	var got, want any
	if err := json.Unmarshal(data, &got); err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal([]byte(expected), &want); err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(got, want) {
		t.Errorf("got %s\nwant %s", data, expected)
	}
}

func TestCompleteTextReply(t *testing.T) {
	request, err := DecodeRequest([]byte(`{"model":"test-model","messages":[{"role":"user","content":"Color?"}],"stream":false}`))
	if err != nil {
		t.Fatal(err)
	}
	if request.Stream {
		t.Fatal("expected a complete reply")
	}
	content := "violet"
	usage := Usage{PromptTokens: 81, CompletionTokens: 2, TotalTokens: 83}
	reply := NewCompletion("chatcmpl-text", request.Model, 1700000000, AssistantReply{Content: &content}, "stop", usage)
	checkJSON(t, reply, `{
		"id":"chatcmpl-text","object":"chat.completion","created":1700000000,"model":"test-model",
		"choices":[{"index":0,"message":{"role":"assistant","content":"violet"},"finish_reason":"stop"}],
		"usage":{"prompt_tokens":81,"completion_tokens":2,"total_tokens":83}
	}`)
}

func TestCompleteToolReply(t *testing.T) {
	message := AssistantReply{ToolCalls: []ToolCall{{
		ID: "call_read_note", Type: "function", Function: FunctionCall{Name: "read", Arguments: `{"path":"note.txt"}`},
	}}}
	usage := Usage{PromptTokens: 57, CompletionTokens: 13, TotalTokens: 70}
	reply := NewCompletion("chatcmpl-tool", "test-model", 1700000001, message, "tool_calls", usage)
	checkJSON(t, reply, `{
		"id":"chatcmpl-tool","object":"chat.completion","created":1700000001,"model":"test-model",
		"choices":[{"index":0,"finish_reason":"tool_calls","message":{"role":"assistant","content":null,
			"tool_calls":[{"id":"call_read_note","type":"function","function":{"name":"read","arguments":"{\"path\":\"note.txt\"}"}}]}}],
		"usage":{"prompt_tokens":57,"completion_tokens":13,"total_tokens":70}
	}`)
}

func TestErrorResponse(t *testing.T) {
	code := "model_not_found"
	response := ErrorResponse{Error: ErrorDetail{Message: "Unknown model", Type: "invalid_request_error", Code: &code}}
	checkJSON(t, response, `{"error":{"message":"Unknown model","type":"invalid_request_error","param":null,"code":"model_not_found"}}`)
}

func TestChunkCarriesPartialToolArguments(t *testing.T) {
	delta := ToolCallDelta{Index: 1, Function: &FunctionDelta{Arguments: `"note.txt"}`}}
	chunk := Chunk{
		ID: "chatcmpl-tool", Object: "chat.completion.chunk", Created: 1700000001, Model: "test-model",
		Choices: []ChunkChoice{{Delta: Delta{ToolCalls: []ToolCallDelta{delta}}}},
	}
	checkJSON(t, chunk, `{
		"id":"chatcmpl-tool","object":"chat.completion.chunk","created":1700000001,"model":"test-model",
		"choices":[{"index":0,"finish_reason":null,"delta":{"tool_calls":[
			{"index":1,"function":{"arguments":"\"note.txt\"}"}}
		]}}]
	}`)
}
