package endpoint

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"reflect"
	"slices"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

// A row of the frozen loop excerpts. Each token is one original engine fragment.
type loopExcerpt struct {
	Source           string
	Channel          string
	Tokens           []string
	TokensBeforeLoop *int `json:"tokens_before_loop"`
}

func readLoopExcerpts(t *testing.T) []loopExcerpt {
	t.Helper()
	data, err := os.ReadFile(fixtureDir + "/loops/streams.jsonl")
	if err != nil {
		t.Fatal(err)
	}
	var rows []loopExcerpt
	for line := range strings.Lines(string(data)) {
		var row loopExcerpt
		if err := json.Unmarshal([]byte(line), &row); err != nil {
			t.Fatal(err)
		}
		rows = append(rows, row)
	}
	if len(rows) != 6 {
		t.Fatalf("read %d loop excerpts", len(rows))
	}
	return rows
}

// The answer channel delivers the tokens as text. The arguments channel delivers them as one call to act.
func (row loopExcerpt) message() (openai.AssistantReply, string) {
	joined := strings.Join(row.Tokens, "")
	if row.Channel == "arguments" {
		call := openai.ToolCall{ID: "call-1", Type: "function", Function: openai.FunctionCall{Name: "act", Arguments: joined}}
		return openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{call}}, "tool_calls"
	}
	return openai.AssistantReply{Role: "assistant", Content: &joined}, "stop"
}

// The engine sends thinking first and then one recorded token in each frame.
func (row loopExcerpt) frames(t *testing.T) []string {
	t.Helper()
	frame := func(c openai.Chunk) string { return fmt.Sprintf("data: %s\n\n", wireJSON(t, c)) }
	frames := []string{frame(openai.Chunk{Choices: []openai.ChunkChoice{{Delta: openai.Delta{Role: "assistant", ReasoningContent: "Plan the step."}}}})}
	for i, token := range row.Tokens {
		delta := openai.Delta{Content: &token}
		if row.Channel == "arguments" {
			call := openai.ToolCallDelta{Index: 0, Function: &openai.FunctionDelta{Arguments: token}}
			if i == 0 {
				call.ID, call.Type, call.Function.Name = "call-1", "function", "act"
			}
			delta = openai.Delta{ToolCalls: []openai.ToolCallDelta{call}}
		}
		frames = append(frames, frame(openai.Chunk{Choices: []openai.ChunkChoice{{Delta: delta}}}))
	}
	_, finish := row.message()
	return append(frames, frame(openai.Chunk{Choices: []openai.ChunkChoice{{FinishReason: &finish}}}),
		frame(openai.Chunk{Usage: &openai.Usage{CompletionTokens: len(row.Tokens)}}), "data: [DONE]\n\n")
}

// pipeFrames sends each frame only when the reader asks for more, as an engine does.
// The channel receives the number of frames that the reader took before it closed the body.
func pipeFrames(frames []string, sent chan<- int) *http.Response {
	reader, writer := io.Pipe()
	go func() {
		n := 0
		for _, frame := range frames {
			if _, err := io.WriteString(writer, frame); err != nil {
				break
			}
			n++
		}
		_ = writer.Close()
		sent <- n
	}()
	return &http.Response{StatusCode: 200, Header: http.Header{"Content-Type": {"text/event-stream"}}, Body: reader}
}

// engine replays the excerpt for the first loops calls. It answers each later call with a different step.
func (row loopExcerpt) engine(t *testing.T, stream bool, loops int, sent chan<- int) func(int, *http.Request) (*http.Response, error) {
	recorded, finish := row.message()
	return func(call int, _ *http.Request) (*http.Response, error) {
		if call > loops {
			repair := openai.AssistantReply{Role: "assistant", Content: &differentStep}
			return wireResponse(200, engineWire(t, repair, "stop", openai.Usage{CompletionTokens: 9}, stream)), nil
		}
		if !stream {
			return wireResponse(200, engineWire(t, recorded, finish, openai.Usage{CompletionTokens: len(row.Tokens)}, false)), nil
		}
		return pipeFrames(row.frames(t), sent), nil
	}
}

// feedback is the private repair message after the check stops this excerpt.
func (row loopExcerpt) feedback() string {
	reason := "answer text repeats"
	if row.Channel == "arguments" {
		reason = "arguments repeat in tool call 1"
	}
	return "A loop check stopped your last reply: " + reason + ". Do not repeat it. Choose a different next step."
}

// toolRequest is a client request with one tool. A streamed request asks for usage.
func toolRequest(stream bool) map[string]any {
	request := map[string]any{
		"messages": []map[string]string{{"role": "user", "content": "Solve the task."}},
		"tools":    json.RawMessage(repairTools), "stream": stream,
	}
	if stream {
		request["stream_options"] = openai.StreamOptions{IncludeUsage: true}
	}
	return request
}

func lastMessage(t *testing.T, body []byte) string {
	t.Helper()
	var request struct{ Messages []openai.Message }
	var text string
	if json.Unmarshal(body, &request) != nil || json.Unmarshal(request.Messages[len(request.Messages)-1].Content, &text) != nil {
		t.Fatal("unreadable engine request")
	}
	return text
}

var differentStep = "Run the program and read the error first."

func TestLoopSwitchOnRecordedStreams(t *testing.T) {
	for _, row := range readLoopExcerpts(t) {
		for _, stream := range []bool{false, true} {
			for _, on := range []bool{false, true} {
				t.Run(fmt.Sprintf("%s/stream=%t/on=%t", row.Source, stream, on), func(t *testing.T) {
					row.checkRoute(t, stream, on)
				})
			}
		}
	}
}

// stoppedByGate reports whether the switched-on gate stops this excerpt.
// The gate misses the long edit. The gates tests and the replay report list it.
func (row loopExcerpt) stoppedByGate() bool {
	return row.TokensBeforeLoop != nil && row.Source != "66c61a0/smallrung_toml-rep1.jsonl/5"
}

func (row loopExcerpt) checkRoute(t *testing.T, stream, on bool) {
	body := wireJSON(t, toolRequest(stream))
	sent := make(chan int, 1)
	x := switchedRoute(t, ChatCompletions{LoopChecks: on}, row.engine(t, stream, 1, sent))
	got := readClient(t, x.post(body).Body.String(), stream)

	loop := on && row.stoppedByGate()
	want, _ := row.message()
	generations := 1
	if loop {
		want, generations = openai.AssistantReply{Role: "assistant", Content: &differentStep}, 2
	}
	if len(x.generations) != generations {
		t.Fatalf("got %d engine calls, want %d", len(x.generations), generations)
	}
	if !loop && !bytes.Equal(x.generations[0], body) {
		t.Fatal("the route changed the engine request")
	}
	if loop && lastMessage(t, x.generations[1]) != row.feedback() {
		t.Fatal("the repair request does not give the exact reason")
	}
	if !reflect.DeepEqual(got.message.Content, want.Content) || !reflect.DeepEqual(got.message.ToolCalls, want.ToolCalls) || got.finish == "" {
		t.Fatal("the client did not receive the expected reply and finish reason")
	}
	if stream {
		frames := len(row.Tokens) + 4
		if n := <-sent; (n < frames) != loop {
			t.Fatalf("the engine sent %d of %d frames", n, frames)
		}
		if !strings.Contains(got.message.ReasoningContent, "Plan the step.") || got.usage == nil {
			t.Fatal("the client lost the live thinking or the requested usage")
		}
	}
}

func TestLoopSwitchOnRecordedCalls(t *testing.T) {
	data, err := os.ReadFile(fixtureDir + "/loops/calls.json")
	if err != nil {
		t.Fatal(err)
	}
	var cases []struct {
		Source   string
		Messages []json.RawMessage
		Proposal openai.ToolCall
		Repeat   bool
	}
	if err := json.Unmarshal(data, &cases); err != nil || len(cases) != 2 {
		t.Fatalf("read %d call recordings: %v", len(cases), err)
	}
	task := json.RawMessage(`{"role":"user","content":"Solve the task."}`)
	next := json.RawMessage(`{"role":"user","content":"Next task."}`)
	for _, recording := range cases {
		for _, stream := range []bool{false, true} {
			for _, on := range []bool{false, true} {
				same := postProposal(t, slices.Concat([]json.RawMessage{task}, recording.Messages), recording.Proposal, stream, on)
				fresh := postProposal(t, slices.Concat([]json.RawMessage{task}, recording.Messages, []json.RawMessage{next}), recording.Proposal, stream, on)
				if same != (on && recording.Repeat) || fresh {
					t.Fatalf("%s, stream %t, switch %t: repair %t, repair after a new task %t", recording.Source, stream, on, same, fresh)
				}
			}
		}
	}
}

// postProposal sends the history to the route and reports whether the route asked for a repair.
func postProposal(t *testing.T, messages []json.RawMessage, call openai.ToolCall, stream, on bool) bool {
	t.Helper()
	proposal := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{call}}
	repair := openai.AssistantReply{Role: "assistant", Content: &differentStep}
	x := switchedRoute(t, ChatCompletions{LoopChecks: on}, func(n int, _ *http.Request) (*http.Response, error) {
		if n > 1 {
			return wireResponse(200, engineWire(t, repair, "stop", openai.Usage{CompletionTokens: 9}, stream)), nil
		}
		return wireResponse(200, engineWire(t, proposal, "tool_calls", openai.Usage{CompletionTokens: 9}, stream)), nil
	})
	body := wireJSON(t, map[string]any{"messages": messages, "tools": json.RawMessage(repairTools), "stream": stream})
	got := readClient(t, x.post(body).Body.String(), stream)
	want := proposal
	if len(x.generations) > 1 {
		want = repair
		feedback := fmt.Sprintf("A loop check stopped your last reply: tool %q already ran twice with the same arguments and the same result. "+
			"Do not repeat it. Choose a different next step.", call.Function.Name)
		if len(x.generations) != 2 || lastMessage(t, x.generations[1]) != feedback {
			t.Fatal("the repair request does not give the exact reason")
		}
	}
	if !reflect.DeepEqual(got.message.Content, want.Content) || !reflect.DeepEqual(got.message.ToolCalls, want.ToolCalls) {
		t.Fatal("the client did not receive the expected reply")
	}
	return len(x.generations) > 1
}

// argumentsLoop is the excerpt with a loop in the arguments of a tool call.
func argumentsLoop(t *testing.T) loopExcerpt {
	for _, row := range readLoopExcerpts(t) {
		if row.Channel == "arguments" && row.TokensBeforeLoop != nil {
			return row
		}
	}
	t.Fatal("no excerpt has a loop in tool arguments")
	return loopExcerpt{}
}

// The repair request gets the token limit less the frames of the cut reply.
func TestLoopRepairSpendsTokens(t *testing.T) {
	row := argumentsLoop(t)
	request := toolRequest(true)
	request["max_completion_tokens"] = 5000
	x := switchedRoute(t, ChatCompletions{LoopChecks: true}, row.engine(t, true, 1, make(chan int, 1)))
	got := readClient(t, x.post(wireJSON(t, request)).Body.String(), true)

	var repair struct {
		Limit int `json:"max_completion_tokens"`
	}
	if len(x.generations) != 2 || json.Unmarshal(x.generations[1], &repair) != nil {
		t.Fatalf("got %d engine calls, want 2", len(x.generations))
	}
	if repair.Limit <= 0 || repair.Limit >= 5000-*row.TokensBeforeLoop {
		t.Fatalf("the repair had %d tokens left", repair.Limit)
	}
	if got.message.Content == nil || *got.message.Content != differentStep {
		t.Fatal("the client did not receive the repair")
	}
}

// A request gets at most two repairs. A third loop returns the check failure and no output.
func TestLoopRepairLimit(t *testing.T) {
	x := switchedRoute(t, ChatCompletions{LoopChecks: true}, argumentsLoop(t).engine(t, true, 3, make(chan int, 3)))
	got := readClient(t, x.post(wireJSON(t, toolRequest(true))).Body.String(), true)

	if len(x.generations) != 3 {
		t.Fatalf("got %d engine calls, want 3", len(x.generations))
	}
	if !strings.Contains(got.failure, "check loop failed") || got.message.Content != nil || got.message.ToolCalls != nil {
		t.Fatalf("an exhausted repair limit delivered output or the wrong error: %q", got.failure)
	}
}

func TestLoopChecksLeaveLevelZero(t *testing.T) {
	recorded, finish := readLoopExcerpts(t)[0].message()
	x := switchedRoute(t, ChatCompletions{LoopChecks: true}, func(int, *http.Request) (*http.Response, error) {
		return wireResponse(200, engineWire(t, recorded, finish, openai.Usage{}, false)), nil
	})
	body := wireJSON(t, map[string]any{"messages": []map[string]string{{"role": "user", "content": "Solve the task."}}})
	got := readClient(t, x.post(body).Body.String(), false)
	if len(x.generations) != 1 || !reflect.DeepEqual(got.message.Content, recorded.Content) {
		t.Fatal("a request without tools did not keep its Level 0 reply")
	}
}
