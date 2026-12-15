package endpoint

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"reflect"
	"slices"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/events"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/internal/wire"
	"github.com/santhosh-tekuri/jsonschema/v6"
)

// recordTools has a parameter schema, so that the checked path checks the calls and does not fall back to level 0.
const recordTools = `[{"type":"function","function":{"name":"read","parameters":{"type":"object","properties":{"path":{"type":"string"}},"required":["path"]}}}]`

var (
	readCall = openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
		{ID: "call-1", Type: "function", Function: openai.FunctionCall{Name: "read", Arguments: `{"path":"main.go"}`}},
	}}
	answerText  = "The file prints the version."
	finalAnswer = openai.AssistantReply{Role: "assistant", Content: &answerText}
)

// recordRequest is a client request of one task: the user message, then a call and its result for each earlier reply.
func recordRequest(t *testing.T, stream bool, userText string, toolResults int) []byte {
	t.Helper()
	messages := []any{map[string]string{"role": "user", "content": userText}}
	for i := range toolResults {
		messages = append(messages,
			map[string]any{"role": "assistant", "tool_calls": readCall.ToolCalls},
			map[string]string{"role": "tool", "tool_call_id": "call-1", "content": fmt.Sprintf("result %d", i+1)})
	}
	return wireJSON(t, map[string]any{
		"model": "test-model", "stream": stream, "messages": messages, "tools": json.RawMessage(recordTools),
	})
}

type savedTurnLine struct {
	SessionID string          `json:"session_id"`
	TaskID    string          `json:"task_id"`
	TurnID    string          `json:"turn_id"`
	Level     int             `json:"level"`
	Events    []wire.Envelope `json:"events"`
	Summary   map[string]any  `json:"summary"`
	Debug     map[string]any  `json:"debug"`
}

// savedTurns reads the record of the one session under dataDir. Each line must be a valid saved turn.
func savedTurns(t *testing.T, dataDir string) []savedTurnLine {
	t.Helper()
	paths, err := filepath.Glob(filepath.Join(dataDir, "sessions", "*", "record"))
	if err != nil || len(paths) != 1 {
		t.Fatalf("record files %v, %v; want one", paths, err)
	}
	raw, err := os.ReadFile(paths[0])
	if err != nil {
		t.Fatal(err)
	}
	schema := jsonschema.NewCompiler().MustCompile(debugSchema + "#/$defs/turn")
	var turns []savedTurnLine
	for line := range bytes.SplitSeq(bytes.TrimSuffix(raw, []byte("\n")), []byte("\n")) {
		value, err := jsonschema.UnmarshalJSON(bytes.NewReader(line))
		if err != nil {
			t.Fatal(err)
		}
		if err := schema.Validate(value); err != nil {
			t.Fatal(err)
		}
		var turn savedTurnLine
		if err := json.Unmarshal(line, &turn); err != nil {
			t.Fatal(err)
		}
		turns = append(turns, turn)
	}
	return turns
}

// eventSummaries names each saved event with the fields that the tests compare.
func eventSummaries(events []wire.Envelope) []string {
	var names []string
	for _, event := range events {
		p := event.Payload
		switch p["record_type"] {
		case "stage":
			names = append(names, fmt.Sprint("stage ", event.Stage, " ", p["outcome"]))
		case "candidate":
			names = append(names, fmt.Sprint("candidate ", p["candidate_id"]))
		case "gate":
			names = append(names, fmt.Sprint("gate ", p["gate"], " ", p["decision"], " ", p["candidate_id"]))
		case "repair":
			names = append(names, fmt.Sprint("repair ", p["gate"], " ", p["attempt"], " ", p["candidate_id"]))
		default:
			names = append(names, fmt.Sprint(p["record_type"], " ", p["outcome"]))
		}
	}
	return names
}

// The endpoint has no verifier, so no saved event may hold a score or a checked fact.
func checkNoUnmeasuredValues(t *testing.T, events []wire.Envelope) {
	t.Helper()
	for _, event := range events {
		_, hasP := event.Payload["p"]
		kind := event.Payload["record_type"]
		if hasP || kind == "verifier_score" || kind == "checked_fact" {
			t.Fatalf("saved event with an unmeasured value: %+v", event)
		}
	}
}

// Two replies with tool calls keep the turn open. The final answer ends it, and the record gets one line.
func TestRecordJoinsTheRequestsOfATurn(t *testing.T) {
	for _, checked := range []bool{false, true} {
		for _, stream := range []bool{false, true} {
			t.Run(fmt.Sprintf("checked=%t/stream=%t", checked, stream), func(t *testing.T) {
				checkTurnOfThreeRequests(t, checked, stream)
			})
		}
	}
}

func checkTurnOfThreeRequests(t *testing.T, checked, stream bool) {
	dataDir := t.TempDir()
	usage := openai.Usage{PromptTokens: 10, CompletionTokens: 4, TotalTokens: 14}
	store := session.NewStore(session.Options{DataDir: dataDir})
	x := switchedRoute(t, ChatCompletions{FormChecks: checked, Sessions: store}, func(call int, _ *http.Request) (*http.Response, error) {
		if call < 3 {
			return wireResponse(200, engineWire(t, readCall, "tool_calls", usage, stream)), nil
		}
		return wireResponse(200, engineWire(t, finalAnswer, "stop", usage, stream)), nil
	})
	var requestIDs []string
	for toolResults := range 3 {
		w := x.post(recordRequest(t, stream, "Read main.go.", toolResults))
		if w.Code != http.StatusOK {
			t.Fatalf("request %d: status %d", toolResults+1, w.Code)
		}
		requestIDs = append(requestIDs, w.Header().Get("X-Request-ID"))
	}

	turns := savedTurns(t, dataDir)
	if len(turns) != 1 {
		t.Fatalf("the record has %d turns, want 1", len(turns))
	}
	turn := turns[0]
	level, perRequest := 0, []string{"stage session_wait acquired", "stage engine complete", "request complete"}
	if checked {
		level, perRequest = 1, []string{"stage session_wait acquired", "candidate c1", "gate form pass c1", "request complete"}
	}
	want := slices.Concat(perRequest, perRequest, perRequest)
	if got := eventSummaries(turn.Events); !slices.Equal(got, want) {
		t.Fatalf("saved events\n%q\nwant\n%q", got, want)
	}
	if turn.TurnID != requestIDs[0] || turn.TaskID != "task-1" || turn.Level != level || turn.Summary["outcome"] != "not_verified" {
		t.Fatalf("turn %s, task %s, level %d, summary %v", turn.TurnID, turn.TaskID, turn.Level, turn.Summary)
	}
	if turn.Summary["prompt_tokens"] != 30.0 || turn.Summary["completion_tokens"] != 12.0 {
		t.Fatalf("summary %v, want the tokens of the three requests", turn.Summary)
	}
	turnSpan := requestIDs[0] + "/turn"
	if got, want := requestSpans(turn.Events), []string{requestIDs[0] + " in " + turnSpan, requestIDs[1] + " in " + turnSpan, requestIDs[2] + " in " + turnSpan}; !slices.Equal(got, want) {
		t.Fatalf("request spans %q, want %q", got, want)
	}
	checkNoUnmeasuredValues(t, turn.Events)
	checkOwnerOnlyRecord(t, filepath.Join(dataDir, "sessions", turn.SessionID))
}

func TestRecordKeepsTheTurnOfALargeCompleteReply(t *testing.T) {
	for _, checked := range []bool{false, true} {
		t.Run(fmt.Sprintf("checked=%t", checked), func(t *testing.T) { checkLargeCompleteReply(t, checked) })
	}
}

// A complete reply over 1 MiB with tool calls keeps the turn open, so the next request of the task joins it.
func checkLargeCompleteReply(t *testing.T, checked bool) {
	largeCall := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{{ID: "call-1", Type: "function",
		Function: openai.FunctionCall{Name: "read", Arguments: `{"path":"` + strings.Repeat("a", 1<<20) + `"}`}}}}
	usage := openai.Usage{PromptTokens: 10, CompletionTokens: 4, TotalTokens: 14}
	replies := []string{
		engineWire(t, largeCall, "tool_calls", usage, false),
		engineWire(t, finalAnswer, "stop", usage, false),
	}
	dataDir := t.TempDir()
	store := session.NewStore(session.Options{DataDir: dataDir})
	x := switchedRoute(t, ChatCompletions{FormChecks: checked, Sessions: store}, func(call int, _ *http.Request) (*http.Response, error) {
		return wireResponse(200, replies[call-1]), nil
	})
	for toolResults := range 2 {
		if w := x.post(recordRequest(t, false, "Read main.go.", toolResults)); w.Code != http.StatusOK {
			t.Fatalf("request %d: status %d", toolResults+1, w.Code)
		}
	}
	turns := savedTurns(t, dataDir)
	if len(turns) != 1 {
		t.Fatalf("the record has %d turns, want 1", len(turns))
	}
	if summary := turns[0].Summary; summary["outcome"] != "not_verified" || summary["prompt_tokens"] != 20.0 || summary["completion_tokens"] != 8.0 {
		t.Fatalf("summary %v, want one not_verified turn with the tokens of both requests", summary)
	}
}

// flushCancel cancels the request when the client gets the [DONE] frame. Such a client may close the connection after it.
type flushCancel struct {
	*httptest.ResponseRecorder
	cancel context.CancelFunc
}

func (w flushCancel) FlushError() error {
	w.Flush()
	if strings.Contains(w.Body.String(), "data: [DONE]") {
		w.cancel()
	}
	return nil
}

// A client that leaves after a complete reply keeps its turn open after a reply with tool calls.
func TestRecordKeepsTheTurnOfAClientThatLeavesAfterTheReply(t *testing.T) {
	for _, checked := range []bool{false, true} {
		t.Run(fmt.Sprintf("checked=%t", checked), func(t *testing.T) { checkClientLeavesAfterTheReply(t, checked) })
	}
}

func checkClientLeavesAfterTheReply(t *testing.T, checked bool) {
	dataDir := t.TempDir()
	usage := openai.Usage{PromptTokens: 10, CompletionTokens: 4, TotalTokens: 14}
	store := session.NewStore(session.Options{DataDir: dataDir})
	x := switchedRoute(t, ChatCompletions{FormChecks: checked, Sessions: store}, func(call int, _ *http.Request) (*http.Response, error) {
		if call == 1 {
			return wireResponse(200, engineWire(t, readCall, "tool_calls", usage, true)), nil
		}
		return wireResponse(200, engineWire(t, finalAnswer, "stop", usage, true)), nil
	})

	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	first := flushCancel{httptest.NewRecorder(), cancel}
	req := httptest.NewRequestWithContext(ctx, http.MethodPost, chatPath, bytes.NewReader(recordRequest(t, true, "Read main.go.", 0)))
	req.Header.Set("Authorization", "Bearer client")
	x.handler.ServeHTTP(first, req)
	if got := readClient(t, first.Body.String(), true); got.finish != "tool_calls" {
		t.Fatalf("client finish %q, want tool_calls", got.finish)
	}

	second := x.post(recordRequest(t, true, "Read main.go.", 1))
	if second.Code != http.StatusOK {
		t.Fatalf("second request: status %d", second.Code)
	}

	turns := savedTurns(t, dataDir)
	if len(turns) != 1 || turns[0].Summary["outcome"] != "not_verified" {
		t.Fatalf("saved turns %+v, want one not_verified turn", turns)
	}
	events := eventSummaries(turns[0].Events)
	complete := 0
	for _, event := range events {
		if event == "request complete" {
			complete++
		}
	}
	if complete != 2 {
		t.Fatalf("saved events %q, want two complete requests", events)
	}
	if slices.Contains(events, "request client_gone") {
		t.Fatalf("saved events %q, want no client_gone request", events)
	}
}

// cancelOnClose is an engine reply whose body cancels the request when the endpoint closes it after reading.
type cancelOnClose struct {
	io.Reader
	cancel context.CancelFunc
}

func (b cancelOnClose) Close() error {
	b.cancel()
	return nil
}

// A client that leaves before the endpoint writes gets no reply. Its turn stops.
func TestRecordStopsTheTurnOfAClientThatLeavesBeforeTheWrite(t *testing.T) {
	dataDir := t.TempDir()
	store := session.NewStore(session.Options{DataDir: dataDir})
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	x := switchedRoute(t, ChatCompletions{FormChecks: true, Sessions: store}, func(int, *http.Request) (*http.Response, error) {
		reply := engineWire(t, finalAnswer, "stop", openai.Usage{}, false)
		return &http.Response{StatusCode: http.StatusOK, Header: http.Header{}, Body: cancelOnClose{strings.NewReader(reply), cancel}}, nil
	})

	w, done := startFormStream(ctx, x.handler, recordRequest(t, false, "Read main.go.", 0))
	<-done

	if w.Body.Len() != 0 {
		t.Fatalf("client body %q, want none", w.Body.String())
	}
	turns := savedTurns(t, dataDir)
	if len(turns) != 1 || turns[0].Summary["outcome"] != "stopped" {
		t.Fatalf("saved turns %+v, want one stopped turn", turns)
	}
	if events := eventSummaries(turns[0].Events); !slices.Contains(events, "request client_gone") {
		t.Fatalf("saved events %q, want request client_gone", events)
	}
}

// requestSpans gives each request record as "<span id> in <parent span id>".
func requestSpans(events []wire.Envelope) []string {
	var spans []string
	for _, event := range events {
		if event.Payload["record_type"] == "request" {
			span := event.Payload["span"].(map[string]any)
			spans = append(spans, fmt.Sprint(span["id"], " in ", span["parent_id"]))
		}
	}
	return spans
}

func checkOwnerOnlyRecord(t *testing.T, sessionDir string) {
	t.Helper()
	folder, err := os.Stat(sessionDir)
	if err != nil || folder.Mode().Perm() != 0o700 {
		t.Fatalf("session folder: %v, %v", folder, err)
	}
	record, err := os.Stat(filepath.Join(sessionDir, "record"))
	if err != nil || record.Mode().Perm() != 0o600 {
		t.Fatalf("record file: %v, %v", record, err)
	}
	if _, err := os.Stat(filepath.Join(sessionDir, "open-turn")); !errors.Is(err, fs.ErrNotExist) {
		t.Fatalf("the open turn is still saved: %v", err)
	}
}

// A turn fails at once when the client gets an engine failure.
func TestRecordFailedTurns(t *testing.T) {
	noEngine := func(int, *http.Request) (*http.Response, error) { return nil, errors.New("connection refused") }
	rejected := func(int, *http.Request) (*http.Response, error) {
		return wireResponse(http.StatusBadRequest, `{"error":{"message":"bad request"}}`), nil
	}
	for _, tc := range []struct {
		name       string
		formChecks bool
		stream     bool
		engine     func(int, *http.Request) (*http.Response, error)
		lastEvent  string
	}{
		{"engine unavailable", false, false, noEngine, "request engine_unavailable"},
		{"engine rejected", false, false, rejected, "request engine_rejected"},
		{"checked engine unavailable", true, false, noEngine, "request engine_unavailable"},
		{"checked engine rejected", true, false, rejected, "request engine_rejected"},
		{"streamed engine unavailable", false, true, noEngine, "request engine_unavailable"},
		{"streamed engine rejected", false, true, rejected, "request engine_rejected"},
		{"streamed checked engine unavailable", true, true, noEngine, "request engine_unavailable"},
		{"streamed checked engine rejected", true, true, rejected, "request engine_rejected"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			dataDir := t.TempDir()
			store := session.NewStore(session.Options{DataDir: dataDir})
			x := switchedRoute(t, ChatCompletions{FormChecks: tc.formChecks, Sessions: store}, tc.engine)

			x.post(recordRequest(t, tc.stream, "Read main.go.", 0))

			turns := savedTurns(t, dataDir)
			if len(turns) != 1 || turns[0].Summary["outcome"] != "failed" {
				t.Fatalf("saved turns %+v, want one failed turn", turns)
			}
			got := eventSummaries(turns[0].Events)
			if got[len(got)-1] != tc.lastEvent {
				t.Fatalf("saved events %q, want the last one %q", got, tc.lastEvent)
			}
			if _, has := turns[0].Summary["prompt_tokens"]; has {
				t.Fatalf("summary %v has tokens that the engine did not report", turns[0].Summary)
			}
			checkNoUnmeasuredValues(t, turns[0].Events)
		})
	}
}

// A stream checks the readiness of the engine first. When that check also fails, the turn fails.
// The helper switchedRoute always answers the readiness check, so this test has its own engine.
func TestRecordFailedStreams(t *testing.T) {
	for _, formChecks := range []bool{false, true} {
		t.Run(fmt.Sprintf("checked=%t", formChecks), func(t *testing.T) {
			dataDir := t.TempDir()
			mux := http.NewServeMux()
			ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: "http://engine.invalid", FormChecks: formChecks,
				Sessions:  session.NewStore(session.Options{DataDir: dataDir}),
				Logger:    slog.New(slog.NewJSONHandler(io.Discard, nil)),
				Transport: transportFunc(func(*http.Request) (*http.Response, error) { return nil, errors.New("connection refused") }),
			}.Register(mux)
			req := httptest.NewRequest(http.MethodPost, chatPath, bytes.NewReader(recordRequest(t, true, "Read main.go.", 0)))
			req.Header.Set("Authorization", "Bearer client")
			w := httptest.NewRecorder()

			mux.ServeHTTP(w, req)

			if w.Code != http.StatusBadGateway {
				t.Fatalf("status %d, want %d", w.Code, http.StatusBadGateway)
			}
			turns := savedTurns(t, dataDir)
			if len(turns) != 1 || turns[0].Summary["outcome"] != "failed" {
				t.Fatalf("saved turns %+v, want one failed turn", turns)
			}
			if got := eventSummaries(turns[0].Events); got[len(got)-1] != "request engine_unavailable" {
				t.Fatalf("saved events %q, want the last one %q", got, "request engine_unavailable")
			}
		})
	}
}

// A lost client stops the turn.
func TestRecordStopsTheTurnOfALostClient(t *testing.T) {
	for _, formChecks := range []bool{false, true} {
		t.Run(fmt.Sprintf("checked=%t", formChecks), func(t *testing.T) {
			dataDir := t.TempDir()
			ctx, cancel := context.WithCancel(context.Background())
			store := session.NewStore(session.Options{DataDir: dataDir})
			x := switchedRoute(t, ChatCompletions{FormChecks: formChecks, Sessions: store}, func(int, *http.Request) (*http.Response, error) {
				cancel() // The client goes away while the engine works.
				return nil, context.Canceled
			})
			req := httptest.NewRequestWithContext(ctx, http.MethodPost, chatPath, bytes.NewReader(recordRequest(t, false, "Read main.go.", 0)))
			req.Header.Set("Authorization", "Bearer client")

			x.handler.ServeHTTP(httptest.NewRecorder(), req)

			turns := savedTurns(t, dataDir)
			if len(turns) != 1 || turns[0].Summary["outcome"] != "stopped" {
				t.Fatalf("saved turns %+v, want one stopped turn", turns)
			}
		})
	}
}

// A client that went away before its request asked for its session leaves no folder for a new session.
func TestRecordOfALostClientMakesNoSessionFolder(t *testing.T) {
	dataDir := t.TempDir()
	store := session.NewStore(session.Options{DataDir: dataDir})
	x := switchedRoute(t, ChatCompletions{Sessions: store}, func(int, *http.Request) (*http.Response, error) {
		t.Error("the engine got a request")
		return nil, errors.New("unexpected engine request")
	})
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	req := httptest.NewRequestWithContext(ctx, http.MethodPost, chatPath, bytes.NewReader(recordRequest(t, false, "Read main.go.", 0)))
	req.Header.Set("Authorization", "Bearer client")

	x.handler.ServeHTTP(httptest.NewRecorder(), req)

	if _, err := os.Stat(filepath.Join(dataDir, "sessions")); !errors.Is(err, fs.ErrNotExist) {
		t.Fatalf("the sessions folder exists: %v", err)
	}
}

// A new user message while a turn is open saves the open turn as stopped. The new task gets its own turn.
func TestRecordStopsTheOpenTurnAtANewTask(t *testing.T) {
	dataDir := t.TempDir()
	store := session.NewStore(session.Options{DataDir: dataDir})
	x := switchedRoute(t, ChatCompletions{Sessions: store}, func(call int, _ *http.Request) (*http.Response, error) {
		if call == 1 {
			return wireResponse(200, engineWire(t, readCall, "tool_calls", openai.Usage{}, false)), nil
		}
		return wireResponse(200, engineWire(t, finalAnswer, "stop", openai.Usage{}, false)), nil
	})
	newTask := wireJSON(t, map[string]any{"model": "test-model", "tools": json.RawMessage(recordTools), "messages": []any{
		map[string]string{"role": "user", "content": "Read main.go."},
		map[string]any{"role": "assistant", "tool_calls": readCall.ToolCalls},
		map[string]string{"role": "tool", "tool_call_id": "call-1", "content": "result 1"},
		map[string]string{"role": "user", "content": "Stop. Read go.mod instead."},
	}})

	first := x.post(recordRequest(t, false, "Read main.go.", 0))
	second := x.post(newTask)

	turns := savedTurns(t, dataDir)
	if len(turns) != 2 {
		t.Fatalf("the record has %d turns, want 2", len(turns))
	}
	if turns[0].TurnID != first.Header().Get("X-Request-ID") || turns[0].TaskID != "task-1" || turns[0].Summary["outcome"] != "stopped" {
		t.Fatalf("first turn %+v, want task-1 stopped", turns[0])
	}
	if turns[1].TurnID != second.Header().Get("X-Request-ID") || turns[1].TaskID != "task-2" || turns[1].Summary["outcome"] != "not_verified" {
		t.Fatalf("second turn %+v, want task-2 not_verified", turns[1])
	}
}

// The recorded request has two typed messages and, between them, the row that the client writes after a cut reply.
// That row starts no task when the client profile lists it.
func TestRecordTaskOfARequestWithAClientRow(t *testing.T) {
	body, err := os.ReadFile("../../../../tests/conformance/opencode/2.2.7-two-tasks/04.json")
	if err != nil {
		t.Fatal(err)
	}
	withoutClientRows := profiles.Compaction
	withoutClientRows.ClientRows = nil
	for _, position := range []struct {
		rules    session.CompactionRules
		wantTask string
	}{
		{profiles.Compaction, "task-2"},
		{withoutClientRows, "task-3"},
	} {
		dataDir := t.TempDir()
		store := session.NewStore(session.Options{DataDir: dataDir, Compaction: position.rules})
		x := switchedRoute(t, ChatCompletions{Sessions: store}, func(int, *http.Request) (*http.Response, error) {
			return wireResponse(200, engineWire(t, finalAnswer, "stop", openai.Usage{}, true)), nil
		})

		x.post(body)

		turns := savedTurns(t, dataDir)
		if len(turns) != 1 || turns[0].TaskID != position.wantTask {
			t.Errorf("client rows %q: saved turns %+v, want one turn of %s", position.rules.ClientRows, turns, position.wantTask)
		}
		if len(x.generations) != 1 || !bytes.Equal(x.generations[0], body) {
			t.Errorf("client rows %q: the engine did not receive the bytes that the client sent", position.rules.ClientRows)
		}
	}
}

// The checked path saves each candidate, each gate decision and each repair, and sends the same events live.
func TestRecordSavesTheChecksOfARepair(t *testing.T) {
	t.Run("loop checks off", func(t *testing.T) {
		checkRepairRecord(t, false, []string{
			"stage session_wait acquired", "candidate c1", "gate form repair c1", "repair form 1 c2", "candidate c2",
			"gate form pass c2", "request complete",
			"stage session_wait acquired", "candidate c1", "gate form pass c1", "request complete",
		})
	})
	t.Run("loop checks on", func(t *testing.T) {
		checkRepairRecord(t, true, []string{
			"stage session_wait acquired", "candidate c1", "gate form repair c1", "gate loop pass c1", "repair form 1 c2", "candidate c2",
			"gate form pass c2", "gate loop pass c2", "request complete",
			"stage session_wait acquired", "candidate c1", "gate form pass c1", "gate loop pass c1", "request complete",
		})
	})
}

// The first reply fails the form check, and both repairs repeat it. The client gets the first reply, so the saved
// request has the outcome unrepaired, and the last candidate keeps reject. The reply has a tool call, so the turn
// stays open until the final answer.
func TestRecordAnUnrepairedDelivery(t *testing.T) {
	dataDir := t.TempDir()
	numberPath := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
		{ID: "call-1", Type: "function", Function: openai.FunctionCall{Name: "read", Arguments: `{"path":7}`}},
	}}
	store := session.NewStore(session.Options{DataDir: dataDir})
	x := switchedRoute(t, ChatCompletions{FormChecks: true, Sessions: store}, func(call int, _ *http.Request) (*http.Response, error) {
		if call <= 3 {
			return wireResponse(200, engineWire(t, numberPath, "tool_calls", openai.Usage{}, false)), nil
		}
		return wireResponse(200, engineWire(t, finalAnswer, "stop", openai.Usage{}, false)), nil
	})

	delivered := readClient(t, x.post(recordRequest(t, false, "Read main.go.", 0)).Body.String(), false)
	if !reflect.DeepEqual(delivered.message.ToolCalls, numberPath.ToolCalls) {
		t.Fatalf("the client got %+v, want the first reply", delivered.message.ToolCalls)
	}
	sessionDirs, _ := filepath.Glob(filepath.Join(dataDir, "sessions", "*"))
	if _, err := os.Stat(filepath.Join(sessionDirs[0], "record")); !errors.Is(err, fs.ErrNotExist) {
		t.Fatalf("the turn ended at the delivered tool call: %v", err)
	}
	x.post(recordRequest(t, false, "Read main.go.", 1))

	want := []string{
		"stage session_wait acquired", "candidate c1", "gate form repair c1", "repair form 1 c2", "candidate c2",
		"gate form repair c2", "repair form 2 c3", "candidate c3", "gate form reject c3", "request unrepaired",
		"stage session_wait acquired", "candidate c1", "gate form pass c1", "request complete",
	}
	turns := savedTurns(t, dataDir)
	if len(turns) != 1 || turns[0].Summary["outcome"] != "not_verified" || !slices.Equal(eventSummaries(turns[0].Events), want) {
		t.Fatalf("saved turns %+v, want one not_verified turn with the events %q", turns, want)
	}
}

// checkRepairRecord runs a turn with one repair and checks its saved events, and the live events, against want.
func checkRepairRecord(t *testing.T, loopChecks bool, want []string) {
	sub := events.Default.Subscribe()
	defer events.Default.Unsubscribe(sub)
	dataDir := t.TempDir()
	// The engine cut the arguments of the call. The repair adds only the missing end.
	cutCall := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
		{ID: "call-1", Type: "function", Function: openai.FunctionCall{Name: "read", Arguments: `{"path":"main.go"`}},
	}}
	store := session.NewStore(session.Options{DataDir: dataDir})
	x := switchedRoute(t, ChatCompletions{FormChecks: true, LoopChecks: loopChecks, Sessions: store}, func(call int, _ *http.Request) (*http.Response, error) {
		switch call {
		case 1:
			return wireResponse(200, engineWire(t, cutCall, "length", openai.Usage{}, false)), nil
		case 2:
			return wireResponse(200, engineWire(t, readCall, "tool_calls", openai.Usage{}, false)), nil
		default:
			return wireResponse(200, engineWire(t, finalAnswer, "stop", openai.Usage{}, false)), nil
		}
	})

	x.post(recordRequest(t, false, "Read main.go.", 0))
	x.post(recordRequest(t, false, "Read main.go.", 1))

	turns := savedTurns(t, dataDir)
	if len(turns) != 1 || !slices.Equal(eventSummaries(turns[0].Events), want) {
		t.Fatalf("saved turns %+v, want one turn with the events %q", turns, want)
	}
	var saved, live []string
	for _, event := range turns[0].Events {
		if event.Payload["record_type"] != "request" {
			saved = append(saved, event.EventID)
		}
	}
	for len(live) < len(saved) {
		live = append(live, (<-sub).EventID)
	}
	if !slices.Equal(live, saved) {
		t.Fatalf("live events %q, saved events %q", live, saved)
	}
}

// faultTurn is one case of TestRecordAValidatorFault.
type faultTurn struct {
	name    string
	replies []string // The engine replies, in the order of the requests.
	status  int      // The status of the client reply.
	failure string   // The error message that the client gets, when the turn fails.
	outcome string
	level   int
	events  []string
}

// A form validator fault does not fail a first candidate, which goes out as Level 0 without a gate record.
// On a repair, the first candidate failed a check, so the engine answers the client body again at Level 0.
func TestRecordAValidatorFault(t *testing.T) {
	// The request offers only "act". Its schema refers to itself, so the form validator faults on the call.
	const faultTools = `[{"type":"function","function":{"name":"act","parameters":{"anyOf":[{"type":"string"},{"$ref":"#"}]}}}]`
	faultCall := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
		{ID: "call-1", Type: "function", Function: openai.FunctionCall{Name: "act", Arguments: `{}`}},
	}}
	for _, stream := range []bool{false, true} {
		request := wireJSON(t, map[string]any{
			"model": "test-model", "stream": stream, "tools": json.RawMessage(faultTools),
			"messages": []any{map[string]string{"role": "user", "content": "Act."}},
		})
		for _, tc := range []faultTurn{
			{
				name:    "first candidate",
				replies: []string{engineWire(t, faultCall, "stop", openai.Usage{}, stream)},
				status:  http.StatusOK,
				outcome: "not_verified",
				level:   0,
				events:  []string{"stage session_wait acquired", "candidate c1", "stage level level_down", "request complete"},
			},
			{
				name: "repair",
				replies: []string{
					engineWire(t, readCall, "tool_calls", openai.Usage{}, stream),
					engineWire(t, faultCall, "tool_calls", openai.Usage{}, stream),
					engineWire(t, finalAnswer, "stop", openai.Usage{}, stream),
				},
				status:  http.StatusOK,
				outcome: "not_verified",
				level:   0,
				events: []string{
					"stage session_wait acquired", "candidate c1", "gate form repair c1", "gate loop pass c1", "repair form 1 c2", "candidate c2",
					"stage level level_down", "candidate c3", "request complete",
				},
			},
		} {
			t.Run(fmt.Sprintf("%s stream %t", tc.name, stream), func(t *testing.T) {
				runFaultTurn(t, tc, request, stream)
			})
		}
	}
}

// runFaultTurn sends the request of one fault turn and checks the client reply and the saved turn.
func runFaultTurn(t *testing.T, tc faultTurn, request []byte, stream bool) {
	dataDir := t.TempDir()
	store := session.NewStore(session.Options{DataDir: dataDir})
	x := switchedRoute(t, ChatCompletions{FormChecks: true, LoopChecks: true, Sessions: store}, func(call int, _ *http.Request) (*http.Response, error) {
		return wireResponse(200, tc.replies[call-1]), nil
	})

	w := x.post(request)

	if w.Code != tc.status {
		t.Fatalf("status %d, want %d", w.Code, tc.status)
	}
	if got := readClient(t, w.Body.String(), stream).failure; got != tc.failure {
		t.Fatalf("client failure %q, want %q", got, tc.failure)
	}
	turns := savedTurns(t, dataDir)
	if len(turns) != 1 || turns[0].Summary["outcome"] != tc.outcome {
		t.Fatalf("saved turns %+v, want one %s turn", turns, tc.outcome)
	}
	if turns[0].Level != tc.level {
		t.Fatalf("saved level %d, want %d", turns[0].Level, tc.level)
	}
	if got := eventSummaries(turns[0].Events); !slices.Equal(got, tc.events) {
		t.Fatalf("saved events\n%q\nwant\n%q", got, tc.events)
	}
}

// Without a working session store the endpoint saves nothing, and the client gets the same reply.
func TestRecordNeedsTheSessionStore(t *testing.T) {
	failedDir := t.TempDir()
	if err := os.WriteFile(filepath.Join(failedDir, "sessions"), nil, 0o600); err != nil {
		t.Fatal(err)
	}
	var replies []string
	for _, tc := range []struct {
		name    string
		options session.Options
		dataDir string
	}{
		{"on", session.Options{}, t.TempDir()},
		{"off", session.Options{Disabled: true}, t.TempDir()},
		{"failed", session.Options{}, failedDir},
	} {
		tc.options.DataDir = tc.dataDir
		x := switchedRoute(t, ChatCompletions{Sessions: session.NewStore(tc.options)}, func(int, *http.Request) (*http.Response, error) {
			return wireResponse(200, engineWire(t, finalAnswer, "stop", openai.Usage{}, false)), nil
		})

		replies = append(replies, x.post(recordRequest(t, false, "Read main.go.", 0)).Body.String())

		records, err := filepath.Glob(filepath.Join(tc.dataDir, "sessions", "*", "record"))
		if err != nil || len(records) != map[string]int{"on": 1, "off": 0, "failed": 0}[tc.name] {
			t.Fatalf("store %s: record files %v, %v", tc.name, records, err)
		}
	}
	if replies[1] != replies[0] || replies[2] != replies[0] {
		t.Fatalf("the replies differ: %q", replies)
	}
}

// The debug switch saves the engine request bodies in the file "requests". No file holds a key.
func TestRecordDebugSwitch(t *testing.T) {
	const marker = "marker-5d1e"
	var replies []string
	for _, saveRequests := range []bool{false, true} {
		dataDir := t.TempDir()
		replies = append(replies, sendToolCallAndAnswer(t, dataDir, saveRequests, marker))

		checkDebugFiles(t, dataDir, saveRequests, marker)
		turn := savedTurns(t, dataDir)[0]
		if saveRequests != (turn.Debug["request_file"] == "requests") || !saveRequests && turn.Debug != nil {
			t.Errorf("save=%t: debug %v", saveRequests, turn.Debug)
		}
	}
	if replies[0] != replies[1] {
		t.Fatalf("the switch changed the reply: %q", replies)
	}
}

// sendToolCallAndAnswer sends a request with the user text and its tool result, with the keys of the debug test.
func sendToolCallAndAnswer(t *testing.T, dataDir string, saveRequests bool, userText string) string {
	mux := http.NewServeMux()
	ChatCompletions{
		ClientKey: func() string { return "test-client-key" }, EngineURL: "http://engine.invalid", EngineKey: "test-engine-key",
		Sessions: session.NewStore(session.Options{DataDir: dataDir}), SaveEngineRequests: saveRequests,
		Logger: slog.New(slog.NewJSONHandler(io.Discard, nil)),
		Transport: transportFunc(func(r *http.Request) (*http.Response, error) {
			body, _ := io.ReadAll(r.Body)
			if bytes.Contains(body, []byte(`"role":"tool"`)) {
				return wireResponse(200, engineWire(t, finalAnswer, "stop", openai.Usage{}, false)), nil
			}
			return wireResponse(200, engineWire(t, readCall, "tool_calls", openai.Usage{}, false)), nil
		}),
	}.Register(mux)
	var reply strings.Builder
	for toolResults := range 2 {
		req := httptest.NewRequest(http.MethodPost, chatPath, bytes.NewReader(recordRequest(t, false, userText, toolResults)))
		req.Header.Set("Authorization", "Bearer test-client-key")
		w := httptest.NewRecorder()
		mux.ServeHTTP(w, req)
		reply.WriteString(w.Body.String())
	}
	return reply.String()
}

// checkDebugFiles checks that no file of the data folder holds a key,
// and that only the conversation logs and the switched-on requests file hold the user text.
func checkDebugFiles(t *testing.T, dataDir string, saveRequests bool, userText string) {
	t.Helper()
	files := sessionFiles(t, dataDir)
	for name, content := range files {
		if strings.Contains(content, "test-client-key") || strings.Contains(content, "test-engine-key") || strings.Contains(content, "Authorization") {
			t.Errorf("save=%t: %s holds a key", saveRequests, name)
		}
		// The conversation logs of the session store keep the user text in both positions.
		allowed := name == "messages" || name == "events" || (saveRequests && name == "requests")
		if strings.Contains(content, userText) && !allowed {
			t.Errorf("save=%t: %s holds the user text", saveRequests, name)
		}
	}
	requests, saved := files["requests"]
	if saved != saveRequests || saveRequests && !strings.Contains(requests, userText) {
		t.Errorf("save=%t: requests file %t", saveRequests, saved)
	}
}

// sessionFiles reads each file of the one session under dataDir by its name.
func sessionFiles(t *testing.T, dataDir string) map[string]string {
	t.Helper()
	files := map[string]string{}
	err := filepath.WalkDir(dataDir, func(path string, entry fs.DirEntry, err error) error {
		if err != nil || entry.IsDir() {
			return err
		}
		content, err := os.ReadFile(path)
		files[entry.Name()] = string(content)
		return err
	})
	if err != nil {
		t.Fatal(err)
	}
	return files
}

// A queued stream reads the finish reason of its reply as the direct stream does: its tool call keeps the turn open.
func TestRecordReadsTheFinishOfAQueuedStream(t *testing.T) {
	dataDir := t.TempDir()
	engine := &fakeEngine{replies: []engineReply{
		{http.StatusOK, "text/event-stream", engineWire(t, readCall, "tool_calls", openai.Usage{}, true)},
		{http.StatusOK, "text/event-stream", engineWire(t, readCall, "tool_calls", openai.Usage{}, true)},
		{http.StatusOK, "text/event-stream", engineWire(t, finalAnswer, "stop", openai.Usage{}, true)},
	}}
	firstArrived, releaseFirst, healthAsked := make(chan struct{}), make(chan struct{}), make(chan struct{})
	transport := transportFunc(func(r *http.Request) (*http.Response, error) {
		if r.URL.Path == "/health" {
			close(healthAsked)
			return engine.RoundTrip(r)
		}
		if len(engine.bodies()) == 0 {
			// The first request holds the session until the second request waits for it.
			close(firstArrived)
			<-releaseFirst
		}
		return engine.RoundTrip(r)
	})
	store := session.NewStore(session.Options{DataDir: dataDir})
	server := compactionServer(t, ChatCompletions{Sessions: store, Transport: transport})

	firstDone := make(chan error, 1)
	go func() {
		resp, err := server.Client().Do(sessionPost(t, server, recordRequest(t, true, "Read main.go.", 0)))
		if err == nil {
			_, err = io.Copy(io.Discard, resp.Body)
			_ = resp.Body.Close()
		}
		firstDone <- err
	}()
	<-firstArrived
	go func() {
		<-healthAsked
		close(releaseFirst)
	}()
	// Only the queued path asks the engine for its health, so the second request waits in the queue.
	sendChat(t, server, recordRequest(t, true, "Read main.go.", 1))
	if err := <-firstDone; err != nil {
		t.Fatal(err)
	}
	sendChat(t, server, recordRequest(t, true, "Read main.go.", 2))

	turns := savedTurns(t, dataDir)
	if len(turns) != 1 || turns[0].Summary["outcome"] != "not_verified" {
		t.Fatalf("saved turns %+v, want one not_verified turn", turns)
	}
	requests := 0
	for _, event := range turns[0].Events {
		if event.Payload["record_type"] == "request" {
			requests++
		}
	}
	if requests != 3 {
		t.Fatalf("the turn has %d requests, want 3", requests)
	}
}
