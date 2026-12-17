package endpoint

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"reflect"
	"slices"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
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

func (row loopExcerpt) checkRoute(t *testing.T, stream, on bool) {
	body := wireJSON(t, toolRequest(stream))
	sent := make(chan int, 1)
	x := switchedRoute(t, ChatCompletions{LoopChecks: on}, row.engine(t, stream, 1, sent))
	got := readClient(t, x.post(body).Body.String(), stream)

	loop := on && row.TokensBeforeLoop != nil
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

// A recorded history and the call that the model proposed next. Repeat tells whether the call ran twice before
// with the same result.
type callRecording struct {
	Source   string
	Messages []json.RawMessage
	Proposal openai.ToolCall
	Repeat   bool
}

func readCallRecordings(t *testing.T) []callRecording {
	t.Helper()
	data, err := os.ReadFile(fixtureDir + "/loops/calls.json")
	if err != nil {
		t.Fatal(err)
	}
	var cases []callRecording
	if err := json.Unmarshal(data, &cases); err != nil || len(cases) != 2 {
		t.Fatalf("read %d call recordings: %v", len(cases), err)
	}
	return cases
}

var solveTask = json.RawMessage(`{"role":"user","content":"Solve the task."}`)

func TestLoopSwitchOnRecordedCalls(t *testing.T) {
	task := solveTask
	next := json.RawMessage(`{"role":"user","content":"Next task."}`)
	clientRow := json.RawMessage(wireJSON(t, chatRow{"user", profiles.Compaction.ClientRows[0] + " (stop reason: length)."}))
	for _, recording := range readCallRecordings(t) {
		for _, stream := range []bool{false, true} {
			for _, on := range []bool{false, true} {
				withoutList := ChatCompletions{LoopChecks: on}
				withList := ChatCompletions{LoopChecks: on, Sessions: session.NewStore(session.Options{Disabled: true, Compaction: profiles.Compaction})}
				history := slices.Concat([]json.RawMessage{task}, recording.Messages)
				afterNext := slices.Concat(history, []json.RawMessage{next})
				afterClientRow := slices.Concat(history, []json.RawMessage{clientRow})
				same := postProposal(t, withoutList, history, recording.Proposal, stream)
				fresh := postProposal(t, withoutList, afterNext, recording.Proposal, stream)
				kept := postProposal(t, withList, afterClientRow, recording.Proposal, stream)
				lost := postProposal(t, withoutList, afterClientRow, recording.Proposal, stream)
				want := on && recording.Repeat
				if same != want || fresh || kept != want || lost {
					t.Fatalf("%s, stream %t, switch %t: same %t, after a new task %t, with the client row and the list %t, with the client row and no list %t",
						recording.Source, stream, on, same, fresh, kept, lost)
				}
			}
		}
	}
}

// postProposal sends the history to the route h and reports whether the route asked for a repair.
func postProposal(t *testing.T, h ChatCompletions, messages []json.RawMessage, call openai.ToolCall, stream bool) bool {
	t.Helper()
	proposal := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{call}}
	repair := openai.AssistantReply{Role: "assistant", Content: &differentStep}
	x := switchedRoute(t, h, func(n int, _ *http.Request) (*http.Response, error) {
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

// The loop check cuts the first reply of a stream, and no repair is accepted. The client gets the first reply up
// to the cut, then the finish reason length. With the switch off, the client gets the whole recorded reply.
// The repairs loop in the other channel, so a repair that reached the client would show.
func TestLoopFailureDeliversTheCutStream(t *testing.T) {
	excerpts := readLoopExcerpts(t)
	answer, arguments := excerpts[0], excerpts[1] // The two recorded loops: the same tokens as text and as arguments.
	cases := []cutStreamCase{
		{"text, two repairs spent", answer, arguments, 0, false, 3},
		{"text, output allowance spent", answer, arguments, 20, false, 1},
		{"text, repair refused", answer, arguments, 0, true, 2},
		{"call, two repairs spent", arguments, answer, 0, false, 3},
		{"call, output allowance spent", arguments, answer, 20, false, 1},
		{"call, repair refused", arguments, answer, 0, true, 2},
	}
	for _, c := range cases {
		t.Run(c.name, c.run)
	}
}

type cutStreamCase struct {
	name          string
	first, repair loopExcerpt
	limit         int  // max_completion_tokens of the request, or 0 for no limit.
	refuse        bool // The engine refuses the first repair.
	generations   int  // The engine calls with the switch on.
}

// What the test reads of one exchange, apart from the message.
type loopDelivery struct {
	status, generations int
	failure, finish     string
	engineSentAll       bool
}

func (c cutStreamCase) run(t *testing.T) {
	request := toolRequest(true)
	if c.limit > 0 {
		request["max_completion_tokens"] = c.limit
	}
	firstSent := make(chan int, 1)
	engine := func(call int, _ *http.Request) (*http.Response, error) {
		switch {
		case call == 1:
			return pipeFrames(c.first.frames(t), firstSent), nil
		case c.refuse:
			return wireResponse(400, `{"error":{"message":"refused"}}`), nil
		}
		return pipeFrames(c.repair.frames(t), make(chan int, 1)), nil
	}
	recorded, recordedFinish := c.first.message()
	frames := len(c.first.Tokens) + 4

	off := switchedRoute(t, ChatCompletions{LoopChecks: false}, engine)
	response := off.post(wireJSON(t, request))
	whole := readClient(t, response.Body.String(), true)
	offGot := loopDelivery{response.Code, len(off.generations), whole.failure, whole.finish, <-firstSent == frames}
	if want := (loopDelivery{200, 1, "", recordedFinish, true}); offGot != want {
		t.Fatalf("switch off: got %+v, want %+v", offGot, want)
	}
	if !reflect.DeepEqual(whole.message.Content, recorded.Content) || !reflect.DeepEqual(whole.message.ToolCalls, recorded.ToolCalls) {
		t.Fatal("switch off: the client did not get the recorded reply")
	}

	on := switchedRoute(t, ChatCompletions{LoopChecks: true}, engine)
	response = on.post(wireJSON(t, request))
	got := readClient(t, response.Body.String(), true)
	onGot := loopDelivery{response.Code, len(on.generations), got.failure, got.finish, <-firstSent == frames}
	if want := (loopDelivery{200, c.generations, "", "length", false}); onGot != want {
		t.Fatalf("switch on: got %+v, want %+v", onGot, want)
	}
	if got.usage == nil || got.usage.PromptTokens != 0 || got.usage.CompletionTokens < 2 {
		t.Fatalf("usage %+v, want the frame count with the prompt count 0", got.usage)
	}
	// The frame count has the thinking frame and the frame at which the check stopped the read.
	// The other frames are the tokens of the first reply that the client gets.
	cut := c.first
	cut.Tokens = c.first.Tokens[:got.usage.CompletionTokens-2]
	want, _ := cut.message()
	if len(cut.Tokens) >= len(c.first.Tokens) || !reflect.DeepEqual(got.message.Content, want.Content) || !reflect.DeepEqual(got.message.ToolCalls, want.ToolCalls) {
		t.Fatalf("the client did not get the first reply up to the cut: %+v", got.message)
	}
	t.Logf("measure: case B, finish %s, delivered %d bytes of %d recorded", got.finish,
		len(strings.Join(cut.Tokens, "")), len(strings.Join(c.first.Tokens, "")))
}

// The first reply is complete and fails the loop check, and the engine gives the same reply for both repairs.
// The client gets the first reply as it is, equal to the reply with the switch off.
func TestLoopFailureDeliversTheCompleteReply(t *testing.T) {
	excerpts := readLoopExcerpts(t)
	repeatedText, _ := excerpts[0].message()
	repeatedArguments, _ := excerpts[1].message()
	recording := readCallRecordings(t)[1]
	if !recording.Repeat {
		t.Fatal("the second call recording is not a repeated call")
	}
	repeatedCall := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{recording.Proposal}}
	history := slices.Concat([]json.RawMessage{solveTask}, recording.Messages)
	cases := []completeReplyCase{
		{"repeated text, complete reply", []json.RawMessage{solveTask}, repeatedText, "stop", false},
		{"repeated arguments, complete reply", []json.RawMessage{solveTask}, repeatedArguments, "tool_calls", false},
		{"repeated call, complete reply", history, repeatedCall, "tool_calls", false},
		{"repeated call, stream", history, repeatedCall, "tool_calls", true},
	}
	for _, c := range cases {
		t.Run(c.name, c.run)
	}
}

type completeReplyCase struct {
	name     string
	messages []json.RawMessage
	reply    openai.AssistantReply // The first reply and each repair.
	finish   string
	stream   bool
}

func (c completeReplyCase) run(t *testing.T) {
	usage := openai.Usage{PromptTokens: 700, CompletionTokens: 90}
	engine := func(int, *http.Request) (*http.Response, error) {
		return wireResponse(200, engineWire(t, c.reply, c.finish, usage, c.stream)), nil
	}
	request := wireJSON(t, map[string]any{
		"messages": c.messages, "tools": json.RawMessage(repairTools),
		"stream": c.stream, "stream_options": openai.StreamOptions{IncludeUsage: true},
	})

	off := switchedRoute(t, ChatCompletions{LoopChecks: false}, engine)
	offBody := off.post(request).Body.String()
	want := readClient(t, offBody, c.stream)
	on := switchedRoute(t, ChatCompletions{LoopChecks: true}, engine)
	response := on.post(request)
	got := readClient(t, response.Body.String(), c.stream)

	onGot := loopDelivery{response.Code, len(on.generations), got.failure, got.finish, true}
	if want := (loopDelivery{200, 3, "", c.finish, true}); onGot != want || len(off.generations) != 1 {
		t.Fatalf("got %+v and %d engine calls with the switch off, want %+v and 1", onGot, len(off.generations), want)
	}
	// The text, the calls with their identifiers and argument bytes, the finish reason and the usage.
	delivered := []any{got.message.Content, got.message.ToolCalls, got.finish, got.usage}
	if !reflect.DeepEqual(delivered, []any{want.message.Content, want.message.ToolCalls, want.finish, want.usage}) {
		t.Fatalf("the reply differs from the reply with the switch off: %+v", got)
	}
	if !reflect.DeepEqual(delivered, []any{c.reply.Content, c.reply.ToolCalls, c.finish, &usage}) {
		t.Fatalf("the reply differs from the first reply of the engine: %+v", got)
	}
	if !c.stream && response.Body.String() != offBody {
		t.Fatal("the bytes of the complete reply differ from the bytes with the switch off")
	}
	// The measure counts the bytes of the text and of the arguments.
	size := 0
	if got.message.Content != nil {
		size = len(*got.message.Content)
	}
	for _, call := range got.message.ToolCalls {
		size += len(call.Function.Arguments)
	}
	t.Logf("measure: case A, finish %s, delivered %d bytes of %d recorded", got.finish, size, size)
}

// The first reply is a repeated call. Both repairs repeat text and end with stop. The client gets the call, so
// the saved request has the outcome unrepaired and the turn stays open: the record uses the finish reason of
// the delivered call, not the stop of the last repair. Each candidate keeps one loop record.
func TestLoopFailureRecord(t *testing.T) {
	dataDir := t.TempDir()
	recording := readCallRecordings(t)[1]
	repeatedCall := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{recording.Proposal}}
	repeatedText, _ := readLoopExcerpts(t)[0].message()
	x := switchedRoute(t, ChatCompletions{LoopChecks: true, Sessions: session.NewStore(session.Options{DataDir: dataDir})},
		func(call int, _ *http.Request) (*http.Response, error) {
			switch call {
			case 1:
				return wireResponse(200, engineWire(t, repeatedCall, "tool_calls", openai.Usage{}, false)), nil
			case 2, 3:
				return wireResponse(200, engineWire(t, repeatedText, "stop", openai.Usage{}, false)), nil
			}
			return wireResponse(200, engineWire(t, finalAnswer, "stop", openai.Usage{}, false)), nil
		})
	history := slices.Concat([]json.RawMessage{solveTask}, recording.Messages)
	request := map[string]any{"model": "test-model", "messages": history, "tools": json.RawMessage(repairTools)}

	delivered := readClient(t, x.post(wireJSON(t, request)).Body.String(), false)
	if len(x.generations) != 3 || !reflect.DeepEqual(delivered.message.ToolCalls, repeatedCall.ToolCalls) || delivered.finish != "tool_calls" {
		t.Fatalf("%d engine calls, the client got %+v, want the first reply", len(x.generations), delivered.message)
	}
	records, _ := filepath.Glob(filepath.Join(dataDir, "sessions", "*", "record"))
	if len(records) != 0 {
		t.Fatal("the turn ended at the delivered tool call")
	}
	result := fmt.Sprintf(`{"role":"tool","tool_call_id":%q,"content":"result"}`, recording.Proposal.ID)
	request["messages"] = slices.Concat(history, []json.RawMessage{wireJSON(t, repeatedCall), json.RawMessage(result)})
	x.post(wireJSON(t, request))

	want := []string{
		"stage session_wait acquired", "candidate c1", "gate loop repair c1", "repair loop 1 c2", "candidate c2",
		"gate loop repair c2", "repair loop 2 c3", "candidate c3", "gate loop reject c3", "request unrepaired",
		"stage session_wait acquired", "candidate c1", "gate loop pass c1", "request complete",
	}
	turns := savedTurns(t, dataDir)
	if len(turns) != 1 || turns[0].Summary["outcome"] != "not_verified" || !slices.Equal(eventSummaries(turns[0].Events), want) {
		t.Fatalf("saved turns %+v, want one not_verified turn with the events %q", turns, want)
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

// The made reasoning loop: one sentence 60 times. The engine sends one word in each frame, then the answer.
var (
	reasoningLoop       = strings.Repeat("The value is wrong, so I check the next value again. ", 60)
	reasoningLoopAnswer = "The value is 4."
)

func reasoningLoopFrames(t *testing.T) []string {
	t.Helper()
	frame := func(delta openai.Delta, finish *string) string {
		chunk := openai.Chunk{Choices: []openai.ChunkChoice{{Delta: delta, FinishReason: finish}}}
		return fmt.Sprintf("data: %s\n\n", wireJSON(t, chunk))
	}
	frames := []string{frame(openai.Delta{Role: "assistant"}, nil)}
	for _, word := range strings.Fields(reasoningLoop) {
		frames = append(frames, frame(openai.Delta{ReasoningContent: word + " "}, nil))
	}
	stop := "stop"
	usage := fmt.Sprintf("data: %s\n\n", wireJSON(t, openai.Chunk{Usage: &openai.Usage{CompletionTokens: len(frames)}}))
	return append(frames, frame(openai.Delta{Content: &reasoningLoopAnswer}, nil), frame(openai.Delta{}, &stop), usage, "data: [DONE]\n\n")
}

// reasoningLoopEngine streams the made loop for each call.
func reasoningLoopEngine(t *testing.T, sent chan<- int) func(int, *http.Request) (*http.Response, error) {
	return func(int, *http.Request) (*http.Response, error) {
		return pipeFrames(reasoningLoopFrames(t), sent), nil
	}
}

func TestReasoningLoopSwitchOnGivesTheCutReplyToTheClient(t *testing.T) {
	sent := make(chan int, 1)
	x := switchedRoute(t, ChatCompletions{ReasoningLoops: true}, reasoningLoopEngine(t, sent))

	got := readClient(t, x.post(wireJSON(t, toolRequest(true))).Body.String(), true)

	if len(x.generations) != 1 {
		t.Fatalf("got %d engine calls, want one call and no repair", len(x.generations))
	}
	if n, frames := <-sent, len(reasoningLoopFrames(t)); n >= frames {
		t.Fatalf("the engine sent %d of %d frames", n, frames)
	}
	if got.failure != "" || got.finish != "length" || got.message.Content != nil {
		t.Fatalf("got failure %q, finish reason %q and answer %v; want only the finish reason length", got.failure, got.finish, got.message.Content)
	}
	// The endpoint puts a progress line before and after the thinking text of the engine.
	_, thinking, _ := strings.Cut(got.message.ReasoningContent, "ATLAS: generating (candidate 1)\n")
	thinking, _, _ = strings.Cut(thinking, "\nATLAS: selected")
	if thinking == "" || !strings.HasPrefix(reasoningLoop, thinking) {
		t.Fatalf("the thinking text is not the start of the loop text: %q", thinking)
	}
	// The endpoint counts one chunk for each word of the client and one for the word on which the check fired.
	// The client does not get that last word.
	chunks := 1 + len(strings.Fields(thinking))
	if got.usage == nil || got.usage.PromptTokens != 0 || got.usage.CompletionTokens != chunks {
		t.Fatalf("got usage %+v, want 0 prompt tokens and %d completion tokens", got.usage, chunks)
	}
}

// The first reply has an invalid call, and the reply of its form repair has a reasoning loop.
func TestReasoningLoopInAFormRepairGivesTheFirstReply(t *testing.T) {
	invalid := oneCall("act", "{\"x\":") // Not JSON: the form check fails.
	engine := &recordingEngine{replies: []string{
		engineWire(t, invalid, "tool_calls", openai.Usage{CompletionTokens: 5}, true),
		strings.Join(reasoningLoopFrames(t), ""),
	}}
	x := recordingRoute(ChatCompletions{FormChecks: true, ReasoningLoops: true}, engine)

	got := readClient(t, x.post(wireJSON(t, toolRequest(true))).Body.String(), true)

	if len(engine.chats) != 2 {
		t.Fatalf("got %d engine calls, want the first call and one form repair", len(engine.chats))
	}
	if got.failure != "" || got.finish != "tool_calls" || !slices.Equal(got.message.ToolCalls, invalid.ToolCalls) {
		t.Fatalf("the client did not receive the first reply: %+v", got)
	}
}

func TestReasoningLoopSwitchOffForwardsTheStream(t *testing.T) {
	sent := make(chan int, 1)
	body := wireJSON(t, toolRequest(true))
	x := switchedRoute(t, ChatCompletions{ReasoningLoops: false}, reasoningLoopEngine(t, sent))

	got := readClient(t, x.post(body).Body.String(), true)

	if n, frames := <-sent, len(reasoningLoopFrames(t)); n != frames {
		t.Fatalf("the engine sent %d of %d frames", n, frames)
	}
	if len(x.generations) != 1 || !bytes.Equal(x.generations[0], body) {
		t.Fatalf("got %d engine calls, or the engine request is not the client request", len(x.generations))
	}
	if got.message.Content == nil || *got.message.Content != reasoningLoopAnswer || got.message.ReasoningContent != reasoningLoop {
		t.Fatal("the client did not receive the whole reply")
	}
}

func TestLoopChecksAloneDoNotCutAReasoningLoop(t *testing.T) {
	sent := make(chan int, 1)
	x := switchedRoute(t, ChatCompletions{LoopChecks: true}, reasoningLoopEngine(t, sent))

	got := readClient(t, x.post(wireJSON(t, toolRequest(true))).Body.String(), true)

	if n, frames := <-sent, len(reasoningLoopFrames(t)); n != frames || len(x.generations) != 1 {
		t.Fatalf("the engine sent %d of %d frames in %d calls", n, frames, len(x.generations))
	}
	if got.message.Content == nil || *got.message.Content != reasoningLoopAnswer {
		t.Fatal("the client did not receive the answer")
	}
}

func TestReasoningLoopSwitchAloneDoesNotCutAnswerLoops(t *testing.T) {
	checked := 0
	for _, row := range readLoopExcerpts(t) {
		if row.Channel != "answer" || row.TokensBeforeLoop == nil {
			continue
		}
		checked++
		sent := make(chan int, 1)
		x := switchedRoute(t, ChatCompletions{ReasoningLoops: true}, row.engine(t, true, 1, sent))

		got := readClient(t, x.post(wireJSON(t, toolRequest(true))).Body.String(), true)

		if n, frames := <-sent, len(row.Tokens)+4; n != frames || len(x.generations) != 1 {
			t.Fatalf("%s: the engine sent %d of %d frames in %d calls", row.Source, n, frames, len(x.generations))
		}
		if got.message.Content == nil || *got.message.Content != strings.Join(row.Tokens, "") {
			t.Fatalf("%s: the client did not receive the whole answer", row.Source)
		}
	}
	if checked == 0 {
		t.Fatal("no excerpt has a loop in the answer")
	}
}

// A complete reply cannot be cut early, so the check does not read it.
func TestReasoningLoopSwitchLeavesACompleteReply(t *testing.T) {
	for _, on := range []bool{false, true} {
		reply := openai.AssistantReply{Role: "assistant", Content: &reasoningLoopAnswer, ReasoningContent: reasoningLoop}
		x := switchedRoute(t, ChatCompletions{ReasoningLoops: on}, func(int, *http.Request) (*http.Response, error) {
			return wireResponse(200, engineWire(t, reply, "stop", openai.Usage{CompletionTokens: 9}, false)), nil
		})

		got := readClient(t, x.post(wireJSON(t, toolRequest(false))).Body.String(), false)

		if len(x.generations) != 1 || got.message.Content == nil || *got.message.Content != reasoningLoopAnswer {
			t.Fatalf("switch %t: got %d engine calls, or the client did not receive the answer", on, len(x.generations))
		}
	}
}

// Level 0 turns the loop checks off. The form check of the repair faults, so the engine answers the client
// body again, and a loop in that reply is not cut.
func TestLevelZeroDoesNotCutALoop(t *testing.T) {
	loop := readLoopExcerpts(t)[0] // A recorded loop in the answer text.
	request := toolRequest(true)
	request["tools"] = json.RawMessage(faultTools)
	body := wireJSON(t, request)
	usage := openai.Usage{CompletionTokens: 5}
	engine := &recordingEngine{replies: []string{
		engineWire(t, oneCall("act", "{\"x\":"), "tool_calls", usage, true), // Not JSON: the form check fails.
		engineWire(t, oneCall("act", "{}"), "tool_calls", usage, true),      // The validator faults.
		strings.Join(loop.frames(t), ""),
	}}
	x := recordingRoute(ChatCompletions{FormChecks: true, LoopChecks: true}, engine)

	got := readClient(t, x.post(body).Body.String(), true)

	if len(engine.chats) != 3 || !bytes.Equal(engine.chats[2], body) {
		t.Fatalf("engine got %d requests, want the client body in the third one", len(engine.chats))
	}
	if got.message.Content == nil || *got.message.Content != strings.Join(loop.Tokens, "") {
		t.Fatalf("the client did not receive the whole Level 0 reply: %q", got.failure)
	}
}

// Level 0 turns the reasoning check off. The form check of the repair faults, so the engine answers the client
// body again, and a reasoning loop in that reply is not cut.
func TestLevelZeroDoesNotCutAReasoningLoop(t *testing.T) {
	request := toolRequest(true)
	request["tools"] = json.RawMessage(faultTools)
	body := wireJSON(t, request)
	usage := openai.Usage{CompletionTokens: 5}
	engine := &recordingEngine{replies: []string{
		engineWire(t, oneCall("act", "{\"x\":"), "tool_calls", usage, true), // Not JSON: the form check fails.
		engineWire(t, oneCall("act", "{}"), "tool_calls", usage, true),      // The validator faults.
		strings.Join(reasoningLoopFrames(t), ""),
	}}
	x := recordingRoute(ChatCompletions{FormChecks: true, ReasoningLoops: true}, engine)

	got := readClient(t, x.post(body).Body.String(), true)

	if len(engine.chats) != 3 || !bytes.Equal(engine.chats[2], body) {
		t.Fatalf("engine got %d requests, want the client body in the third one", len(engine.chats))
	}
	if got.message.Content == nil || *got.message.Content != reasoningLoopAnswer || !strings.Contains(got.message.ReasoningContent, reasoningLoop) {
		t.Fatalf("the client did not receive the whole Level 0 reply: %q", got.failure)
	}
}

// With only ReasoningLoops on, the session record gives the loop gate decision, and no repair.
func TestReasoningLoopSwitchAloneRecordsTheLoopGate(t *testing.T) {
	dataDir := t.TempDir()
	store := session.NewStore(session.Options{DataDir: dataDir})
	x := switchedRoute(t, ChatCompletions{ReasoningLoops: true, Sessions: store}, reasoningLoopEngine(t, make(chan int, 1)))

	x.post(recordRequest(t, true, "Solve the task.", 0))

	want := []string{
		"stage session_wait acquired", "candidate c1", "gate loop reject c1", "request unrepaired",
	}
	turns := savedTurns(t, dataDir)
	if len(turns) != 1 || !slices.Equal(eventSummaries(turns[0].Events), want) {
		t.Fatalf("saved turns %+v, want one turn with the events %q", turns, want)
	}
}
