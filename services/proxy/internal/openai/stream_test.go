package openai

import (
	"bufio"
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"reflect"
	"strings"
	"testing"
	"time"
)

func openTestStream(t *testing.T, handler http.HandlerFunc) *http.Response {
	t.Helper()
	server := httptest.NewServer(handler)
	t.Cleanup(server.Close)
	client := server.Client()
	client.Timeout = 5 * time.Second
	resp, err := client.Get(server.URL)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { resp.Body.Close() })
	return resp
}

// Decode the HTTP body independently of the production encoder.
func readData(t *testing.T, r *bufio.Reader) string {
	t.Helper()
	line, err := r.ReadString('\n')
	if err != nil {
		t.Fatalf("reading data line %q: %v", line, err)
	}
	payload, ok := strings.CutPrefix(line, "data: ")
	if !ok {
		t.Fatalf("expected data event, got %q", line)
	}
	if blank, err := r.ReadString('\n'); blank != "\n" || err != nil {
		t.Fatalf("event separator = %q, err = %v", blank, err)
	}
	return strings.TrimSuffix(payload, "\n")
}

type receivedChunk struct {
	ID      string
	Model   string
	Object  string
	Created int64
	Choices json.RawMessage
	Usage   json.RawMessage
}

func readChunk(t *testing.T, r *bufio.Reader) receivedChunk {
	t.Helper()
	var chunk receivedChunk
	if err := json.Unmarshal([]byte(readData(t, r)), &chunk); err != nil {
		t.Fatal(err)
	}
	return chunk
}

// The engine holds every draft until the test chooses one.
type pausedTurn struct {
	progress chan Progress
	choose   chan int
	drafts   []SelectedReply
}

func newPausedTurn(drafts ...SelectedReply) *pausedTurn {
	return &pausedTurn{make(chan Progress, 1), make(chan int, 1), drafts}
}

func (turn *pausedTurn) produce(ctx context.Context, report func(Progress) error) (SelectedReply, error) {
	for {
		select {
		case p := <-turn.progress:
			if err := report(p); err != nil {
				return SelectedReply{}, err
			}
		case i := <-turn.choose:
			return turn.drafts[i], nil
		case <-ctx.Done():
			return SelectedReply{}, ctx.Err()
		}
	}
}

func TestManagedProgressPrecedesSelection(t *testing.T) {
	rejected, selected := "discard this", "keep this"
	turn := newPausedTurn(
		SelectedReply{Candidate: 1, Content: &rejected},
		SelectedReply{Candidate: 3, Content: &selected, FinishReason: "stop"},
	)
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		_ = (Stream{}).WriteManaged(r.Context(), w, true, turn.produce)
	})
	if resp.StatusCode != http.StatusOK || resp.Header.Get("Content-Type") != "text/event-stream" {
		t.Fatalf("before first token: status %s, headers %v", resp.Status, resp.Header)
	}
	reader := bufio.NewReader(resp.Body)
	steps := []struct {
		progress Progress
		want     []string
	}{
		{Progress{"draft", 1, "first"}, []string{"\nATLAS: draft (candidate 1)\n", "first"}},
		{Progress{"draft", 1, ` checking "a\b"`}, []string{` checking "a\b"`}},
		{Progress{"draft", 2, "second"}, []string{"\nATLAS: draft (candidate 2)\n", "second"}},
		{Progress{"repair", 3, "repaired"}, []string{"\nATLAS: repair (candidate 3)\n", "repaired"}},
		{Progress{Stage: "checking"}, []string{"\nATLAS: checking\n"}},
	}
	for _, step := range steps {
		turn.progress <- step.progress
		for _, want := range step.want {
			choices, err := json.Marshal([]map[string]any{{
				"index":         0,
				"delta":         map[string]string{"reasoning_content": want},
				"finish_reason": nil,
			}})
			if err != nil {
				t.Fatal(err)
			}
			checkJSON(t, readChunk(t, reader).Choices, string(choices))
		}
	}
	// Each read above completed with the producer still waiting for selection.
	turn.choose <- 1
	checkJSON(t, readChunk(t, reader).Choices, `[{"index":0,"delta":{"reasoning_content":"\nATLAS: selected (candidate 3)\n"},"finish_reason":null}]`)
	checkJSON(t, readChunk(t, reader).Choices, `[{"index":0,"delta":{"role":"assistant","content":"keep this"},"finish_reason":null}]`)
}

func TestManagedToolFragmentsAndThinkingOff(t *testing.T) {
	turn := newPausedTurn(
		SelectedReply{Candidate: 1, ToolCalls: []ToolCallDelta{{ID: "discard", Function: &FunctionDelta{Name: "wrong"}}}},
		SelectedReply{Candidate: 2, FinishReason: "tool_calls", ToolCalls: []ToolCallDelta{
			{Index: 0, ID: "call_a", Type: "function", Function: &FunctionDelta{Name: "read", Arguments: `{"path":`}},
			{Index: 1, ID: "call_b", Type: "function", Function: &FunctionDelta{Name: "count", Arguments: `{"n":`}},
			{Index: 0, Function: &FunctionDelta{Arguments: `"notes"}`}},
			{Index: 1, Function: &FunctionDelta{Arguments: `12}`}},
		}},
	)
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		_ = (Stream{}).WriteManaged(r.Context(), w, false, turn.produce)
	})
	reader := bufio.NewReader(resp.Body)
	turn.progress <- Progress{"draft", 1, "private reasoning"}
	checkJSON(t, readChunk(t, reader).Choices, `[{"index":0,"delta":{"reasoning_content":"\nATLAS: draft (candidate 1)\n"},"finish_reason":null}]`)
	turn.progress <- Progress{"draft", 2, "more private reasoning"}
	checkJSON(t, readChunk(t, reader).Choices, `[{"index":0,"delta":{"reasoning_content":"\nATLAS: draft (candidate 2)\n"},"finish_reason":null}]`)
	turn.choose <- 1
	checkJSON(t, readChunk(t, reader).Choices, `[{"index":0,"delta":{"reasoning_content":"\nATLAS: selected (candidate 2)\n"},"finish_reason":null}]`)
	checkJSON(t, readChunk(t, reader).Choices, `[{"index":0,"delta":{"role":"assistant"},"finish_reason":null}]`)
	calls := map[int]ToolCall{}
	for range 4 {
		var choices []struct {
			Delta struct {
				Calls []struct {
					Index int
					ToolCall
				} `json:"tool_calls"`
			}
		}
		if err := json.Unmarshal(readChunk(t, reader).Choices, &choices); err != nil {
			t.Fatal(err)
		}
		if len(choices) != 1 {
			t.Fatalf("tool fragment has %d choices, want one", len(choices))
		}
		for _, fragment := range choices[0].Delta.Calls {
			call := calls[fragment.Index]
			call.ID += fragment.ID
			call.Type += fragment.Type
			call.Function.Name += fragment.Function.Name
			call.Function.Arguments += fragment.Function.Arguments
			calls[fragment.Index] = call
		}
	}
	want := map[int]ToolCall{
		0: {ID: "call_a", Type: "function", Function: FunctionCall{"read", `{"path":"notes"}`}},
		1: {ID: "call_b", Type: "function", Function: FunctionCall{"count", `{"n":12}`}},
	}
	if !reflect.DeepEqual(calls, want) {
		t.Errorf("reconstructed calls = %+v, want %+v", calls, want)
	}
	checkJSON(t, readChunk(t, reader).Choices, `[{"index":0,"delta":{},"finish_reason":"tool_calls"}]`)
	if got := readData(t, reader); got != "[DONE]" {
		t.Errorf("terminal data = %q", got)
	}
}

func TestManagedLengthAndRequestedUsage(t *testing.T) {
	s := Stream{ID: "chatcmpl-7", Model: "engine", Created: 12345, Options: &StreamOptions{IncludeUsage: true}}
	reply := "violet"
	turn := newPausedTurn(SelectedReply{Candidate: 1, Content: &reply, FinishReason: "length", Usage: Usage{81, 2, 83}})
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		_ = s.WriteManaged(r.Context(), w, true, turn.produce)
	})
	turn.choose <- 0
	reader := bufio.NewReader(resp.Body)
	want := []string{
		`[{"index":0,"delta":{"reasoning_content":"\nATLAS: selected (candidate 1)\n"},"finish_reason":null}]`,
		`[{"index":0,"delta":{"role":"assistant","content":"violet"},"finish_reason":null}]`,
		`[{"index":0,"delta":{},"finish_reason":"length"}]`,
	}
	for _, choices := range want {
		chunk := readChunk(t, reader)
		if chunk.ID != s.ID || chunk.Model != s.Model || chunk.Object != "chat.completion.chunk" || chunk.Created != s.Created {
			t.Fatalf("metadata changed: %+v", chunk)
		}
		checkJSON(t, chunk.Choices, choices)
		if string(chunk.Usage) != "null" {
			t.Errorf("usage = %q, want null", chunk.Usage)
		}
	}
	checkJSON(t, json.RawMessage(readData(t, reader)), `{"id":"chatcmpl-7","model":"engine","created":12345,"object":"chat.completion.chunk","choices":[],"usage":{"prompt_tokens":81,"completion_tokens":2,"total_tokens":83}}`)
	if got := readData(t, reader); got != "[DONE]" {
		t.Errorf("terminal data = %q", got)
	}
	if rest, err := io.ReadAll(reader); len(rest) != 0 || err != nil {
		t.Errorf("after [DONE]: %q, err = %v", rest, err)
	}
}

func TestManagedOmitsUnrequestedUsage(t *testing.T) {
	for _, tc := range []struct {
		name    string
		options *StreamOptions
	}{
		{"disabled", &StreamOptions{}},
		{"omitted", nil},
	} {
		t.Run(tc.name, func(t *testing.T) {
			s := Stream{Options: tc.options}
			reply := "violet"
			turn := newPausedTurn(SelectedReply{Candidate: 1, Content: &reply, FinishReason: "stop", Usage: Usage{81, 2, 83}})
			resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
				_ = s.WriteManaged(r.Context(), w, true, turn.produce)
			})
			turn.choose <- 0
			reader := bufio.NewReader(resp.Body)
			var chunk receivedChunk
			for range 3 {
				chunk = readChunk(t, reader)
				if chunk.Usage != nil {
					t.Errorf("unexpected usage = %s", chunk.Usage)
				}
			}
			checkJSON(t, chunk.Choices, `[{"index":0,"delta":{},"finish_reason":"stop"}]`)
			if got := readData(t, reader); got != "[DONE]" {
				t.Errorf("after finish: got %q, want [DONE]", got)
			}
			if rest, err := io.ReadAll(reader); len(rest) != 0 || err != nil {
				t.Errorf("after [DONE]: %q, err = %v", rest, err)
			}
		})
	}
}
