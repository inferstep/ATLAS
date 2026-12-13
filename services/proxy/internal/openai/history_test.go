package openai

import (
	"encoding/json"
	"os"
	"reflect"
	"strings"
	"testing"
)

// zedMessages reads the messages of the Zed 1.32.0 title request: a user message, the assistant message
// with the returned progress text as its first text part, and the title instruction.
func zedMessages(t *testing.T) []Message {
	t.Helper()
	recording, err := os.ReadFile("../../../../tests/conformance/writer/zed-title.json")
	if err != nil {
		t.Fatal(err)
	}
	var request Request
	if err := json.Unmarshal(recording, &request); err != nil {
		t.Fatal(err)
	}
	if len(request.Messages) != 3 {
		t.Fatalf("the recording has %d messages", len(request.Messages))
	}
	return request.Messages
}

func TestCleanHistoryRemovesZedProgressPart(t *testing.T) {
	messages := zedMessages(t)

	first, firstChanged := CleanHistory(messages[0])
	reply, replyChanged := CleanHistory(messages[1])
	last, lastChanged := CleanHistory(messages[2])

	if !replyChanged || string(reply.Content) != `[{"type":"text","text":"Hello from the selected reply."}]` {
		t.Fatalf("assistant content = %s, changed = %t", reply.Content, replyChanged)
	}
	if firstChanged || lastChanged || !reflect.DeepEqual(first, messages[0]) || !reflect.DeepEqual(last, messages[2]) {
		t.Fatal("a user message changed")
	}
}

func TestCleanHistoryKeepsDeliveredThinkingOfZedText(t *testing.T) {
	var parts []struct{ Text string }
	if err := json.Unmarshal(zedMessages(t)[1].Content, &parts); err != nil {
		t.Fatal(err)
	}

	got, changed := CleanHistory(Message{Role: "assistant", ReasoningContent: parts[0].Text})

	if !changed || !strings.Contains(got.ReasoningContent, "Checking the greeting.") {
		t.Fatalf("reasoning = %q, changed = %t", got.ReasoningContent, changed)
	}
	for _, removed := range []string{"ATLAS:", "First draft.", "Second draft."} {
		if strings.Contains(got.ReasoningContent, removed) {
			t.Fatalf("reasoning %q still holds %q", got.ReasoningContent, removed)
		}
	}
}

func TestCleanHistoryReasoning(t *testing.T) {
	for _, tc := range []struct{ name, reasoning, want string }{
		{"an idle line is removed",
			"\nATLAS: draft (candidate 2)\nDelivered.\n\nATLAS: draft (candidate 2), 15 s\nMore.\n\nATLAS: selected (candidate 2)\n",
			"Delivered.\n\nMore."},
		{"no selected line removes each numbered candidate",
			"\nATLAS: draft (candidate 1)\nFirst draft.\n\nATLAS: repair (candidate 2)\nSecond draft.\n",
			""},
		{"text after a line with no candidate number stays",
			"\nATLAS: draft (candidate 1)\nFirst draft.\n\nATLAS: waiting for session\nKept text.\n",
			"Kept text."},
		{"text with no status line is unchanged",
			" The word ATLAS: in a sentence. \n",
			" The word ATLAS: in a sentence. \n"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			got, _ := CleanHistory(Message{Role: "assistant", ReasoningContent: tc.reasoning})
			if got.ReasoningContent != tc.want {
				t.Fatalf("reasoning = %q, want %q", got.ReasoningContent, tc.want)
			}
		})
	}
}

func TestCleanHistoryLeavesOtherTextUnchanged(t *testing.T) {
	const line = "\nATLAS: draft (candidate 1)\nFirst draft.\n"
	const text = `"\nATLAS: draft (candidate 1)\nFirst draft.\n"` // The same line as a JSON string.
	for _, message := range []Message{
		{Role: "user", Content: json.RawMessage(text), ReasoningContent: line},
		{Role: "system", Content: json.RawMessage(`[{"type":"text","text":` + text + `}]`)},
		{Role: "tool", Content: json.RawMessage(text), ToolCallID: "call-1"},
		// Content that is a string.
		{Role: "assistant", Content: json.RawMessage(text)},
		// The status line is not the first non-empty line of the part.
		{Role: "assistant", Content: json.RawMessage(`[{"type":"text","text":"The answer.\nATLAS: draft (candidate 1)\n"}]`)},
		// A part of a type other than text.
		{Role: "assistant", Content: json.RawMessage(`[{"type":"image_url","text":` + text + `}]`)},
	} {
		got, changed := CleanHistory(message)
		if changed || !reflect.DeepEqual(got, message) {
			t.Errorf("%s message with content %s changed to %s", message.Role, message.Content, got.Content)
		}
	}
}
