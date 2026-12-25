package endpoint

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/events"
	"github.com/itigges22/atlas-proxy/internal/gates"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/internal/transcript"
	"github.com/itigges22/atlas-proxy/internal/wire"
)

// The tests of this file send requests through the handler to a recording engine. They force the failures
// "Internal error at Level 1", "Session store cannot be written" and "Request larger than the window".

// readTools offers one tool with a parameter schema, so that the form check runs.
const readTools = `[{"type":"function","function":{"name":"read","parameters":{"type":"object","properties":{"filePath":{"type":"string"}},"required":["filePath"]}}}]`

// faultTools offers one tool with a schema that refers to itself. The validator compiles it, but faults on each call.
const faultTools = `[{"type":"function","function":{"name":"act","parameters":{"anyOf":[{"type":"string"},{"$ref":"#"}]}}}]`

// recordingEngine keeps each chat request body and answers the chat requests in order with replies.
// It counts tokens by byte. When countFailsFrom is set, the counting routes fail from that counting request on.
// One token count takes two counting requests: the template and the tokens.
// When outageAt is set, that one counting request gets a transport error. The engine then answers again.
type recordingEngine struct {
	replies        []string
	countFailsFrom int
	outageAt       int
	counts         int
	chats          [][]byte
}

func (e *recordingEngine) RoundTrip(req *http.Request) (*http.Response, error) {
	switch req.URL.Path {
	case "/health":
		return wireResponse(http.StatusOK, "{}"), nil
	case chatPath:
		body, err := io.ReadAll(req.Body)
		if err != nil {
			return nil, err
		}
		e.chats = append(e.chats, body)
		if len(e.chats) > len(e.replies) {
			return wireResponse(http.StatusInternalServerError, `{"error":{"message":"no more replies"}}`), nil
		}
		return wireResponse(http.StatusOK, e.replies[len(e.chats)-1]), nil
	}
	e.counts++
	if e.counts == e.outageAt {
		return nil, errors.New("connection refused")
	}
	if e.countFailsFrom > 0 && e.counts >= e.countFailsFrom {
		return wireResponse(http.StatusNotFound, `{"error":{"message":"no such route"}}`), nil
	}
	count := httptest.NewRecorder()
	countTokensByByte(count, req)
	return count.Result(), nil
}

// recordingRoute registers the route with the switches of h and the engine e.
func recordingRoute(h ChatCompletions, e *recordingEngine) *formExchange {
	x := &formExchange{handler: http.NewServeMux()}
	h.ClientKey = func() string { return "client" }
	h.EngineURL = "http://engine.invalid"
	h.Transport = e
	h.Logger = slog.New(slog.NewJSONHandler(&x.log, nil))
	if h.Sessions == nil {
		h.Sessions = session.NewStore(session.Options{Disabled: true})
	}
	h.Register(x.handler)
	return x
}

// oneCall is an assistant reply with one call of the tool name.
func oneCall(name, args string) openai.AssistantReply {
	return openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
		{ID: "call-9", Type: "function", Function: openai.FunctionCall{Name: name, Arguments: args}},
	}}
}

// drainEvents returns the events that the handler sent to sub. Each event must be a valid saved event
// of the debug format without request text.
func drainEvents(t *testing.T, sub chan wire.Envelope) []wire.Envelope {
	t.Helper()
	var got []wire.Envelope
	for {
		select {
		case event := <-sub:
			checkedSavedEvent(t, event)
			got = append(got, event)
		default:
			return got
		}
	}
}

// stageEvents returns the stage events with the stage and the outcome.
func stageEvents(all []wire.Envelope, stage, outcome string) []wire.Envelope {
	var got []wire.Envelope
	for _, event := range all {
		if event.Payload["record_type"] == "stage" && event.Stage == stage && event.Payload["outcome"] == outcome {
			got = append(got, event)
		}
	}
	return got
}

// levelDowns counts the level_down events that the handler sent to sub.
func levelDowns(t *testing.T, sub chan wire.Envelope) int {
	t.Helper()
	return len(stageEvents(drainEvents(t, sub), "level", "level_down"))
}

// sentMessages returns the messages and the output limit of an engine request.
func sentMessages(t *testing.T, body []byte) ([]map[string]any, int) {
	t.Helper()
	var request struct {
		Messages  []map[string]any `json:"messages"`
		MaxTokens int              `json:"max_tokens"`
	}
	if err := json.Unmarshal(body, &request); err != nil {
		t.Fatal(err)
	}
	return request.Messages, request.MaxTokens
}

// cutReasoningPair returns a trailing output-limit pair that triggers cut reasoning return when enabled.
func cutReasoningPair() []any {
	return []any{
		map[string]any{"role": "assistant", "content": "", "reasoning_content": "unfinished thought"},
		map[string]any{"role": "user", "content": profiles.Compaction.ClientRows[0] + " (stop reason: length)."},
	}
}

type cutReasoningLevelZeroCase struct {
	name           string
	tools          string
	withReadStep   bool
	countFailsFrom int
	engineSlots    int
	wantCounts     int
	wantCause      string
}

// Level 0 paths (invalid schema, failed token count, and plain chat without tools) must forward the client
// request bytes unchanged, even when ReturnCutReasoning or multi-slot routing is enabled.
func TestCutReasoningLevelZero(t *testing.T) {
	uncompilable := strings.Replace(readTools, `"filePath":{"type":"string"}`, `"filePath":{"type":"string","pattern":"^(?!/etc)"}`, 1)
	cases := []cutReasoningLevelZeroCase{
		{"invalid schema", uncompilable, false, 0, 1, 0, "form"},
		{"failed count", readTools, true, 1, 1, 1, "mask"},
		{"plain chat", "", false, 0, 1, 0, ""},
		{"invalid schema two slots", uncompilable, false, 0, 2, 0, "form"},
		{"failed count two slots", readTools, true, 1, 2, 1, "mask"},
	}
	for _, tc := range cases {
		for _, returnCut := range []bool{false, true} {
			for _, stream := range []bool{false, true} {
				name := fmt.Sprintf("%s/cut=%t/stream=%t", tc.name, returnCut, stream)
				t.Run(name, func(t *testing.T) { checkCutReasoningLevelZero(t, tc, returnCut, stream) })
			}
		}
	}
}

func checkCutReasoningLevelZero(t *testing.T, tc cutReasoningLevelZeroCase, returnCut, stream bool) {
	var steps [][]any
	if tc.withReadStep {
		steps = append(steps, readStep("call_1", "a.go", "private request text"))
	}
	steps = append(steps, cutReasoningPair())
	request := agentRequest(steps...)
	if tc.tools == "" {
		delete(request, "tools")
	} else {
		request["tools"] = json.RawMessage(tc.tools)
	}
	request["stream"] = stream
	body := marshal(t, request)
	reply := engineWire(t, finalAnswer, "stop", openai.Usage{CompletionTokens: 5}, stream)
	engine := &recordingEngine{replies: []string{reply}, countFailsFrom: tc.countFailsFrom}
	x := recordingRoute(ChatCompletions{
		FormChecks:         true,
		LoopChecks:         false,
		Masking:            true,
		ReturnCutReasoning: returnCut,
		ContextTokens:      32768,
		OutputTokens:       4096,
		CompactionPrompts:  profiles.Compaction.SummaryPrompts,
		TitleSystemPrompt:  profiles.TitlePrompt,
		EngineSlots:        tc.engineSlots,
		AgentSlot:          true,
		SessionSlots:       true,
		Sessions:           session.NewStore(session.Options{Disabled: true, Compaction: profiles.Compaction}),
	}, engine)
	sub := events.Default.Subscribe()
	defer events.Default.Unsubscribe(sub)

	w := x.post(body)

	if w.Code != http.StatusOK || w.Body.String() != reply {
		t.Errorf("client got %d %q, want 200 and the complete engine reply", w.Code, w.Body.String())
	}
	if len(engine.chats) != 1 || !bytes.Equal(engine.chats[0], body) {
		t.Errorf("engine got %d chat requests, want the exact client body once", len(engine.chats))
	}
	if engine.counts != tc.wantCounts {
		t.Errorf("counting requests = %d, want %d", engine.counts, tc.wantCounts)
	}
	checkLevelZeroLog(t, x.log.String(), levelDowns(t, sub), tc.wantCause)
}

func checkLevelZeroLog(t *testing.T, logText string, events int, wantCause string) {
	t.Helper()
	if strings.Contains(logText, `"stage":"cut_reasoning"`) {
		t.Errorf("log holds stage=cut_reasoning:\n%s", logText)
	}
	if wantCause == "" {
		if events != 0 || strings.Contains(logText, `"level_down"`) {
			t.Errorf("level_down events = %d, want 0 and no level_down log:\n%s", events, logText)
		}
		return
	}
	wantLog := fmt.Sprintf(`"from":1,"to":0,"cause":%q`, wantCause)
	if events != 1 || !strings.Contains(logText, wantLog) {
		t.Errorf("level_down events = %d, want 1 and log %s:\n%s", events, wantLog, logText)
	}
}

// An internal error before the engine call moves the request to Level 0. The engine gets the client body
// byte for byte in one call, and the client gets the engine reply unchanged.
func TestLevelDownBeforeTheEngineCall(t *testing.T) {
	// The validator cannot compile this pattern.
	uncompilable := strings.Replace(readTools, `"filePath":{"type":"string"}`, `"filePath":{"type":"string","pattern":"^(?!/etc)"}`, 1)
	for _, tc := range []struct {
		name           string
		tools          string
		countFailsFrom int
		stream         bool
	}{
		{"form check", uncompilable, 0, false},
		{"form check stream", uncompilable, 0, true},
		{"masking", readTools, 1, false},
		{"masking stream", readTools, 1, true},
		// The masking fault comes first. At Level 0 the form check does not run, so its fault does not happen.
		{"masking and form check", faultTools, 1, false},
		{"masking and form check stream", faultTools, 1, true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			request := agentRequest(readStep("call_1", "big.go", strings.Repeat("private request text\n", 300)))
			request["tools"] = json.RawMessage(tc.tools)
			request["stream"] = tc.stream
			body := marshal(t, request)
			reply := engineWire(t, finalAnswer, "stop", openai.Usage{CompletionTokens: 5}, tc.stream)
			engine := &recordingEngine{replies: []string{reply}, countFailsFrom: tc.countFailsFrom}
			// The tool result does not fit the window, so masking changes the body when it runs.
			x := recordingRoute(ChatCompletions{FormChecks: true, LoopChecks: true, Masking: true, ContextTokens: 4096 + 1000}, engine)
			sub := events.Default.Subscribe()
			defer events.Default.Unsubscribe(sub)

			w := x.post(body)

			if w.Code != http.StatusOK || w.Body.String() != reply {
				t.Errorf("client got %d %q, want the engine reply", w.Code, w.Body.String())
			}
			if len(engine.chats) != 1 || !bytes.Equal(engine.chats[0], body) {
				t.Errorf("engine got %d requests, want the client body once", len(engine.chats))
			}
			if n := levelDowns(t, sub); n != 1 || !strings.Contains(x.log.String(), `"from":1,"to":0`) {
				t.Errorf("level_down events = %d, want 1 and a log line from Level 1 to Level 0", n)
			}
		})
	}
}

// The loop gate has no error path, so this test makes the repeated-call check panic after the engine reply.
// The client gets that reply without the gates, and no further engine call follows.
func TestLevelDownAfterTheEngineReply(t *testing.T) {
	original := checkCalls
	t.Cleanup(func() { checkCalls = original })
	checkCalls = func(*gates.LoopGate, transcript.Transcript, []openai.ToolCall) *gates.Failure { panic("test fault") }
	for _, stream := range []bool{false, true} {
		t.Run(fmt.Sprintf("stream=%t", stream), func(t *testing.T) {
			request := agentRequest(readStep("call_1", "a.go", "private request text"))
			request["tools"] = json.RawMessage(readTools)
			request["stream"] = stream
			call := oneCall("read", `{"filePath":"b.go"}`)
			engine := &recordingEngine{replies: []string{engineWire(t, call, "tool_calls", openai.Usage{CompletionTokens: 5}, stream)}}
			x := recordingRoute(ChatCompletions{LoopChecks: true}, engine)
			sub := events.Default.Subscribe()
			defer events.Default.Unsubscribe(sub)

			w := x.post(marshal(t, request))

			got := readClient(t, w.Body.String(), stream)
			if w.Code != http.StatusOK || !reflect.DeepEqual(got.message.ToolCalls, call.ToolCalls) {
				t.Errorf("client got %d %+v, want the engine reply", w.Code, got)
			}
			if len(engine.chats) != 1 {
				t.Errorf("engine got %d requests, want 1", len(engine.chats))
			}
			if n := levelDowns(t, sub); n != 1 {
				t.Errorf("level_down events = %d, want 1", n)
			}
		})
	}
}

// After a repair, the first reply failed a check, so the endpoint cannot deliver it. When the check of the repair
// has an internal error, the last engine call sends the client body byte for byte, and the client gets that reply.
func TestLevelDownAfterARepair(t *testing.T) {
	for _, stream := range []bool{false, true} {
		t.Run(fmt.Sprintf("stream=%t", stream), func(t *testing.T) {
			request := agentRequest(readStep("call_1", "a.go", "private request text"))
			request["tools"] = json.RawMessage(faultTools)
			request["stream"] = stream
			body := marshal(t, request)
			usage := openai.Usage{CompletionTokens: 5}
			engine := &recordingEngine{replies: []string{
				engineWire(t, oneCall("act", `{"x":`), "tool_calls", usage, stream), // Not JSON: the form check fails.
				engineWire(t, oneCall("act", `{}`), "tool_calls", usage, stream),    // The validator faults.
				engineWire(t, finalAnswer, "stop", usage, stream),
			}}
			x := recordingRoute(ChatCompletions{FormChecks: true, LoopChecks: true}, engine)
			sub := events.Default.Subscribe()
			defer events.Default.Unsubscribe(sub)

			w := x.post(body)

			got := readClient(t, w.Body.String(), stream)
			if w.Code != http.StatusOK || got.message.Content == nil || *got.message.Content != answerText {
				t.Errorf("client got %d %+v, want the last engine reply", w.Code, got)
			}
			if len(engine.chats) != 3 || !bytes.Equal(engine.chats[2], body) {
				t.Errorf("engine got %d requests, want the client body in the last one", len(engine.chats))
			}
			if n := levelDowns(t, sub); n != 1 {
				t.Errorf("level_down events = %d, want 1", n)
			}
		})
	}
}

// When masking cannot count the tokens of a repair request, the repair goes to Level 0. The last engine call
// sends the client body byte for byte, and the client gets that reply.
func TestLevelDownWhenTheRepairCannotBeCounted(t *testing.T) {
	for _, tc := range []struct {
		name      string
		returnCut bool
	}{
		{"control", false},
		{"cut_reasoning", true},
	} {
		for _, stream := range []bool{false, true} {
			t.Run(fmt.Sprintf("%s/stream=%t", tc.name, stream), func(t *testing.T) {
				checkLevelDownWhenTheRepairCannotBeCounted(t, tc.returnCut, stream)
			})
		}
	}
}

func checkLevelDownWhenTheRepairCannotBeCounted(t *testing.T, returnCut, stream bool) {
	steps := [][]any{readStep("call_1", "a.go", "private request text")}
	if returnCut {
		steps = append(steps, cutReasoningPair())
	}
	request := agentRequest(steps...)
	request["tools"] = json.RawMessage(readTools)
	request["stream"] = stream
	body := marshal(t, request)
	usage := openai.Usage{CompletionTokens: 5}
	engine := &recordingEngine{replies: []string{
		engineWire(t, oneCall("read", `{"filePath":"e.go"`), "tool_calls", usage, stream), // Not JSON: the form check fails.
		engineWire(t, finalAnswer, "stop", usage, stream),
	}, countFailsFrom: 3} // The first request counts its tokens once. The count of the repair request fails.
	// The fixed slot size keeps the count of counting requests: with none, masking also reads the slot size from the engine.
	x := recordingRoute(ChatCompletions{
		FormChecks:         true,
		Masking:            true,
		ReturnCutReasoning: returnCut,
		ContextTokens:      32768,
	}, engine)
	sub := events.Default.Subscribe()
	defer events.Default.Unsubscribe(sub)

	w := x.post(body)

	got := readClient(t, w.Body.String(), stream)
	if w.Code != http.StatusOK || got.message.Content == nil || *got.message.Content != answerText {
		t.Errorf("client got %d %+v, want the last engine reply", w.Code, got)
	}
	if len(engine.chats) != 2 || !bytes.Equal(engine.chats[1], body) {
		t.Errorf("engine got %d requests, want the client body in the last one", len(engine.chats))
	}
	if n := levelDowns(t, sub); n != 1 {
		t.Errorf("level_down events = %d, want 1", n)
	}
	if !returnCut {
		return
	}
	if len(engine.chats) >= 1 && !bytes.Contains(engine.chats[0], []byte(cutReasoningLine)) {
		t.Errorf("first engine chat body missing %q", cutReasoningLine)
	}
	if lines := strings.Count(x.log.String(), `"stage":"cut_reasoning"`); lines != 1 {
		t.Errorf("stage=cut_reasoning lines = %d, want 1 (for the first body only)", lines)
	}
}

// The engine is unavailable for one token count of an overflow request, and then it answers again.
// The engine gets the request without masking, and /events gets no mask stage and no level_down.
func TestEngineOutageDuringTheOverflowFit(t *testing.T) {
	for _, checks := range []bool{false, true} {
		t.Run(fmt.Sprintf("checks=%t", checks), func(t *testing.T) { checkEngineOutageDuringTheOverflowFit(t, checks) })
	}
}

func checkEngineOutageDuringTheOverflowFit(t *testing.T, checks bool) {
	old := strings.Repeat("private request text\n", 300)
	request := agentRequest(readStep("call_1", "old.go", old),
		readStep("call_2", "b.go", "b\n"), readStep("call_3", "c.go", "c\n"), readStep("call_4", "d.go", "d\n"))
	request["tools"] = json.RawMessage(readTools)
	body := marshal(t, request)
	window := 4096 + len(body) - 1 // The request asks for 4096 output tokens, so it is one token too large.
	reply := engineWire(t, finalAnswer, "stop", openai.Usage{CompletionTokens: 5}, false)
	// Counting requests 1 and 2 count the client body. Request 3 starts the count of the masked body.
	engine := &recordingEngine{replies: []string{reply}, outageAt: 3}
	x := recordingRoute(ChatCompletions{FormChecks: checks, Masking: true, ContextTokens: window}, engine)
	sub := events.Default.Subscribe()
	defer events.Default.Unsubscribe(sub)

	w := x.post(body)

	if w.Code != http.StatusOK || len(engine.chats) != 1 {
		t.Fatalf("client got %d after %d engine requests, want status 200 after 1", w.Code, len(engine.chats))
	}
	if records := maskRecords(t, &x.log); len(records) != 1 || records[0].Outcome != "engine_unavailable" {
		t.Fatalf("mask records %+v, want one with the outcome engine_unavailable", records)
	}
	if messages, _ := sentMessages(t, engine.chats[0]); messages[3]["content"] != old {
		t.Errorf("engine got the old result %.60q, want it in full", messages[3]["content"])
	}
	all := drainEvents(t, sub)
	if len(stageEvents(all, "mask", "overflow_masked")) != 0 || len(stageEvents(all, "level", "level_down")) != 0 {
		t.Errorf("events %+v, want no mask stage and no level_down", all)
	}
}

// A file where the sessions folder must be is a real write failure. The request completes without the store,
// and the endpoint reports store_off. A later successful write clears the status of the store.
func TestStoreWriteFailure(t *testing.T) {
	for _, checks := range []bool{false, true} {
		for _, stream := range []bool{false, true} {
			t.Run(fmt.Sprintf("checks=%t/stream=%t", checks, stream), func(t *testing.T) { checkStoreWriteFailure(t, checks, stream) })
		}
	}
}

func checkStoreWriteFailure(t *testing.T, checks, stream bool) {
	dataDir := t.TempDir()
	blocker := filepath.Join(dataDir, "sessions")
	if err := os.WriteFile(blocker, nil, 0o600); err != nil {
		t.Fatal(err)
	}
	store := session.NewStore(session.Options{DataDir: dataDir})
	request := agentRequest(readStep("call_1", "a.go", "private request text"))
	delete(request, "max_tokens") // Without a limit, the checked path also sends the client body unchanged.
	request["tools"] = json.RawMessage(readTools)
	request["stream"] = stream
	body := marshal(t, request)
	reply := engineWire(t, finalAnswer, "stop", openai.Usage{CompletionTokens: 5}, stream)
	engine := &recordingEngine{replies: []string{reply, reply}}
	x := recordingRoute(ChatCompletions{FormChecks: checks, Sessions: store}, engine)
	sub := events.Default.Subscribe()
	defer events.Default.Unsubscribe(sub)

	w := x.post(body)

	if w.Code != http.StatusOK || readClient(t, w.Body.String(), stream).finish != "stop" {
		t.Errorf("client got %d %q, want the complete reply", w.Code, w.Body.String())
	}
	if len(engine.chats) != 1 || !bytes.Equal(engine.chats[0], body) {
		t.Errorf("engine got %d requests, want the client body once", len(engine.chats))
	}
	off := stageEvents(drainEvents(t, sub), "session_store", "store_off")
	if len(off) != 1 {
		t.Fatalf("store_off events = %d, want 1", len(off))
	}
	if raw := marshal(t, off[0]); bytes.Contains(raw, []byte(dataDir)) {
		t.Errorf("the store_off event holds the path of the store: %s", raw)
	}
	if store.Status() != session.StoreOff {
		t.Errorf("store status %q, want %q", store.Status(), session.StoreOff)
	}
	health := getHealth(x)
	if health != `{"session_store":"store_off","status":"degraded"}`+"\n" {
		t.Errorf("GET /health with the store off = %s", health)
	}
	if strings.Contains(health, dataDir) || strings.Contains(health, "private request text") {
		t.Errorf("GET /health holds the path of the store or request text: %s", health)
	}

	if err := os.Remove(blocker); err != nil {
		t.Fatal(err)
	}
	x.post(body)

	if store.Status() != "" {
		t.Errorf("store status %q after a successful write, want none", store.Status())
	}
	if health := getHealth(x); health != `{"session_store":"ok","status":"ok"}`+"\n" {
		t.Errorf("GET /health after a successful write = %s", health)
	}
}

// getHealth gives the body of GET /health without a key.
func getHealth(x *formExchange) string {
	w := httptest.NewRecorder()
	x.handler.ServeHTTP(w, httptest.NewRequest(http.MethodGet, "/health", nil))
	return w.Body.String()
}

// A store that the caller turned off is a setting, not a failure. It keeps the status store_off,
// but the endpoint sends no session_store event and logs no store_off warning for it.
func TestDisabledStoreSendsNoStoreOff(t *testing.T) {
	for _, checks := range []bool{false, true} {
		t.Run(fmt.Sprintf("checks=%t", checks), func(t *testing.T) {
			store := session.NewStore(session.Options{Disabled: true})
			request := agentRequest(readStep("call_1", "a.go", "private request text"))
			request["tools"] = json.RawMessage(readTools)
			body := marshal(t, request)
			reply := engineWire(t, finalAnswer, "stop", openai.Usage{CompletionTokens: 5}, false)
			engine := &recordingEngine{replies: []string{reply}}
			x := recordingRoute(ChatCompletions{FormChecks: checks, Sessions: store}, engine)
			sub := events.Default.Subscribe()
			defer events.Default.Unsubscribe(sub)

			w := x.post(body)

			if w.Code != http.StatusOK {
				t.Errorf("status = %d, want 200", w.Code)
			}
			if off := stageEvents(drainEvents(t, sub), "session_store", "store_off"); len(off) != 0 {
				t.Errorf("store_off events = %d, want 0", len(off))
			}
			if strings.Contains(x.log.String(), "store_off") {
				t.Errorf("the log has a store_off warning:\n%s", x.log.String())
			}
			if store.Status() != session.StoreOff {
				t.Errorf("store status %q, want %q", store.Status(), session.StoreOff)
			}
		})
	}
}

// With masking, form checks and loop checks on, the engine gets the masked body of an overflow request.
// The first reply fails the form check. The repair request is masked too, and it fits the window.
func TestOverflowMaskedWithChecks(t *testing.T) {
	for _, stream := range []bool{false, true} {
		t.Run(fmt.Sprintf("stream=%t", stream), func(t *testing.T) { checkOverflowMaskedWithChecks(t, stream) })
	}
}

func checkOverflowMaskedWithChecks(t *testing.T, stream bool) {
	const removed = "[result removed: read of old.go, 300 lines]"
	request := agentRequest(readStep("call_1", "old.go", strings.Repeat("private request text\n", 300)),
		readStep("call_2", "b.go", "b\n"), readStep("call_3", "c.go", "c\n"), readStep("call_4", "d.go", "d\n"))
	request["tools"] = json.RawMessage(readTools)
	request["stream"] = stream
	body := marshal(t, request)
	window := 4096 + len(body) - 1 // The request asks for 4096 output tokens, so it is one token too large.
	usage := openai.Usage{CompletionTokens: 5}
	fixed := oneCall("read", `{"filePath":"e.go"}`)
	engine := &recordingEngine{replies: []string{
		engineWire(t, oneCall("read", `{"filePath":"e.go"`), "tool_calls", usage, stream), // Not JSON: the form check fails.
		engineWire(t, fixed, "tool_calls", usage, stream),
	}}
	x := recordingRoute(ChatCompletions{FormChecks: true, LoopChecks: true, Masking: true, ContextTokens: window}, engine)
	sub := events.Default.Subscribe()
	defer events.Default.Unsubscribe(sub)

	w := x.post(body)

	got := readClient(t, w.Body.String(), stream)
	if w.Code != http.StatusOK || !reflect.DeepEqual(got.message.ToolCalls, fixed.ToolCalls) {
		t.Errorf("client got %d %+v, want the repaired reply", w.Code, got)
	}
	if len(engine.chats) != 2 {
		t.Fatalf("engine got %d requests, want the request and its repair", len(engine.chats))
	}
	for i, sent := range engine.chats {
		messages, limit := sentMessages(t, sent)
		// Each byte is one token.
		if messages[3]["content"] != removed || len(sent)+limit > window {
			t.Errorf("engine request %d: old result %.60q, %d tokens and %d output tokens for a window of %d",
				i+1, messages[3]["content"], len(sent), limit, window)
		}
	}
	all := drainEvents(t, sub)
	if len(stageEvents(all, "mask", "overflow_masked")) != 2 || len(stageEvents(all, "level", "level_down")) != 0 {
		t.Errorf("events %+v, want two overflow_masked events and no level_down", all)
	}
}

// With masking, form checks and loop checks on, one tool result that is too large after masking is cut.
// The engine gets its first and last lines around the line that counts the removed lines.
func TestOverflowCutWithChecks(t *testing.T) {
	for _, stream := range []bool{false, true} {
		t.Run(fmt.Sprintf("stream=%t", stream), func(t *testing.T) { checkOverflowCutWithChecks(t, stream) })
	}
}

func checkOverflowCutWithChecks(t *testing.T, stream bool) {
	var lines []string
	for i := range 400 {
		lines = append(lines, fmt.Sprintf("private request text %d\n", i+1))
	}
	request := agentRequest(readStep("call_1", "recent.go", strings.Join(lines, "")))
	delete(request, "max_tokens") // The configured output allowance applies.
	request["tools"] = json.RawMessage(readTools)
	request["stream"] = stream
	body := marshal(t, request)
	budget := len(body) / 2
	call := oneCall("read", `{"filePath":"e.go"}`)
	engine := &recordingEngine{replies: []string{engineWire(t, call, "tool_calls", openai.Usage{CompletionTokens: 5}, stream)}}
	x := recordingRoute(ChatCompletions{FormChecks: true, LoopChecks: true, Masking: true, ContextTokens: 1000 + budget, OutputTokens: 1000}, engine)
	sub := events.Default.Subscribe()
	defer events.Default.Unsubscribe(sub)

	w := x.post(body)

	if got := readClient(t, w.Body.String(), stream); w.Code != http.StatusOK || !reflect.DeepEqual(got.message.ToolCalls, call.ToolCalls) {
		t.Errorf("client got %d %+v, want the engine reply", w.Code, got)
	}
	records := maskRecords(t, &x.log)
	if len(records) != 1 || records[0].Outcome != "overflow_cut" || len(engine.chats) != 1 {
		t.Fatalf("mask records %+v and %d engine requests, want one cut", records, len(engine.chats))
	}
	removed := records[0].Removed
	head := (len(lines) - removed + 1) / 2
	tail := len(lines) - removed - head
	want := strings.Join(lines[:head], "") + fmt.Sprintf("[%d lines removed by ATLAS]\n", removed) + strings.Join(lines[len(lines)-tail:], "")
	messages, _ := sentMessages(t, engine.chats[0])
	if messages[3]["content"] != want || len(engine.chats[0]) > budget {
		t.Errorf("engine got %d tokens for a budget of %d, with the result\n%s", len(engine.chats[0]), budget, messages[3]["content"])
	}
	all := drainEvents(t, sub)
	if len(stageEvents(all, "mask", "overflow_cut")) != 1 || len(stageEvents(all, "level", "level_down")) != 0 {
		t.Errorf("events %+v, want one overflow_cut event and no level_down", all)
	}
}

// With masking, the checks and the evidence chain on (Level 2), the engine gets the masked body of an overflow
// request. The V3 service gets its request after the reply, with the file text that the client sent.
func TestOverflowMaskedWithTheEvidenceChain(t *testing.T) {
	eachWireFormat(t, checkOverflowMaskedWithTheEvidenceChain)
}

func checkOverflowMaskedWithTheEvidenceChain(t *testing.T, stream bool) {
	const removed = "[result removed: read of old.py, 301 lines]"
	var steps []map[string]any
	steps = append(steps, numberedRead("call_1", "old.py", 300)...)
	steps = append(steps, numberedRead("call_2", "b.txt", 1)...)
	steps = append(steps, numberedRead("call_3", "c.txt", 1)...)
	steps = append(steps, numberedRead("call_4", "d.txt", 1)...)
	steps = append(steps, failedTests(1)...)
	// The first 2 messages of the recorded request are the system prompt and the task.
	body := recordedRequest(t, 2, stream, steps...)
	const output = 1024              // max_completion_tokens of the recorded request
	window := output + len(body) - 1 // Each byte is one token, so the request is one token too large.
	reply := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
		toolCall("call_5", "write", map[string]string{"path": "total.py", "content": modelTotal})}}
	engine := &recordingEngine{replies: []string{engineWire(t, reply, "tool_calls", openai.Usage{CompletionTokens: 5}, stream)}}
	service := newStandInService(t, newFile(serviceTotal))
	x := recordingRoute(ChatCompletions{FormChecks: true, LoopChecks: true, Masking: true, ContextTokens: window,
		EvidenceChain: true, V3URL: service.url, V3Limits: wire.V3Limits{ModelCalls: 40, Candidates: 6, Repairs: 2}}, engine)
	sub := events.Default.Subscribe()
	defer events.Default.Unsubscribe(sub)

	w := x.post(body)

	got := readClient(t, w.Body.String(), stream)
	want := []openai.ToolCall{toolCall("call_5", "write", map[string]string{"path": "total.py", "content": serviceTotal})}
	if w.Code != http.StatusOK || !sameCalls(t, got.message.ToolCalls, want) {
		t.Errorf("client got %d %+v, want the write with the file of the service", w.Code, got.message.ToolCalls)
	}
	if len(engine.chats) != 1 || len(service.requests) != 1 {
		t.Fatalf("got %d engine requests and %d service requests, want 1 and 1", len(engine.chats), len(service.requests))
	}
	messages, _ := sentMessages(t, engine.chats[0])
	if messages[3]["content"] != removed || len(engine.chats[0])+output > window {
		t.Errorf("engine got the old result %.60q and %d tokens for a window of %d", messages[3]["content"], len(engine.chats[0]), window)
	}
	sent := service.requests[0]
	if sent.FilePath != "total.py" || sent.BaselineCode != versionOfTotal(1) || len(sent.Turn.Failures) != 1 ||
		strings.Count(sent.ProjectContext["old.py"], "private request text") != 300 {
		t.Errorf("the service got %+v with turn %+v", sent, sent.Turn)
	}
	all := drainEvents(t, sub)
	if len(stageEvents(all, "mask", "overflow_masked")) != 1 || len(stageEvents(all, "level", "level_down")) != 0 {
		t.Errorf("events %+v, want one overflow_masked event and no level_down", all)
	}
}

// numberedRead gives the two messages of a read of a file with this number of lines, in the form of the client.
func numberedRead(id, path string, lines int) []map[string]any {
	result := fmt.Sprintf("Read file %s, lines 1-%d", path, lines)
	for n := 1; n <= lines; n++ {
		result += fmt.Sprintf("\n%d: private request text", n)
	}
	return []map[string]any{
		{"role": "assistant", "content": nil, "tool_calls": []openai.ToolCall{toolCall(id, "read", map[string]string{"path": path})}},
		{"role": "tool", "tool_call_id": id, "content": result},
	}
}
