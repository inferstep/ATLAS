package endpoint

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/iotest"

	"github.com/itigges22/atlas-proxy/internal/endpoint/streamfault"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

func wireJSON(t *testing.T, value any) []byte {
	t.Helper()
	b, err := json.Marshal(value)
	if err != nil {
		t.Fatal(err)
	}
	return b
}

type clientReply struct {
	message openai.AssistantReply
	finish  string
	usage   *openai.Usage
	failure string
}

// Read as a client, independently of the endpoint's candidate reader. Keep partial calls even on error.
func readClient(t *testing.T, wire string, stream bool) clientReply {
	t.Helper()
	var got clientReply
	if !stream {
		return readComplete(t, wire)
	}
	done := false
	for line := range strings.SplitSeq(wire, "\n") {
		payload, ok := strings.CutPrefix(strings.TrimSpace(line), "data: ")
		if !ok {
			continue
		}
		if done || got.failure != "" {
			t.Fatal("received data after terminal frame")
		}
		if payload == "[DONE]" {
			done = true
			continue
		}
		got.readFrame(t, payload)
	}
	if !done && got.failure == "" {
		t.Fatal("stream did not terminate")
	}
	return got
}

func (got *clientReply) readFrame(t *testing.T, payload string) {
	t.Helper()
	var frame struct {
		openai.Chunk
		Error *openai.ErrorDetail
	}
	if json.Unmarshal([]byte(payload), &frame) != nil {
		t.Fatal("invalid stream data")
	}
	if frame.Error != nil {
		got.failure = frame.Error.Message
		return
	}
	if frame.Usage != nil {
		got.usage = frame.Usage
	}
	for _, choice := range frame.Choices {
		got.addDelta(t, choice)
	}
}

func readComplete(t *testing.T, wire string) clientReply {
	t.Helper()
	var got clientReply
	var reply struct {
		openai.Completion
		Error *openai.ErrorDetail
	}
	if json.Unmarshal([]byte(wire), &reply) != nil {
		t.Fatal("invalid complete response")
	}
	if reply.Error != nil {
		got.failure = reply.Error.Message
	}
	if len(reply.Choices) > 0 {
		got.message = reply.Choices[0].Message
		got.finish = reply.Choices[0].FinishReason
		got.usage = &reply.Usage
	}
	return got
}

func (got *clientReply) addDelta(t *testing.T, choice openai.ChunkChoice) {
	d := choice.Delta
	got.message.ReasoningContent += d.ReasoningContent
	if d.Role != "" {
		got.message.Role = d.Role
	}
	if d.Content != nil {
		if got.message.Content == nil {
			got.message.Content = new(string)
		}
		*got.message.Content += *d.Content
	}
	for _, part := range d.ToolCalls {
		if part.Index < 0 || part.Index > len(got.message.ToolCalls) {
			t.Fatal("unexpected call index")
		}
		if part.Index == len(got.message.ToolCalls) {
			got.message.ToolCalls = append(got.message.ToolCalls, openai.ToolCall{})
		}
		call := &got.message.ToolCalls[part.Index]
		call.ID += part.ID
		call.Type += part.Type
		if part.Function != nil {
			call.Function.Name += part.Function.Name
			call.Function.Arguments += part.Function.Arguments
		}
	}
	if choice.FinishReason != nil {
		got.finish = *choice.FinishReason
	}
}

// Build both wire formats from the same message. Stream the second halves in a separate frame.
func engineWire(t *testing.T, message openai.AssistantReply, finish string, usage openai.Usage, stream bool) string {
	t.Helper()
	if !stream {
		return string(wireJSON(t, openai.NewCompletion("sample", "model", 1, message, finish, usage)))
	}
	var out strings.Builder
	frame := func(c openai.Chunk) { fmt.Fprintf(&out, "data: %s\n\n", wireJSON(t, c)) }
	delta := openai.Delta{Role: "assistant", Content: message.Content, ReasoningContent: message.ReasoningContent}
	var tails []openai.ToolCallDelta
	for i, call := range message.ToolCalls {
		args := call.Function.Arguments
		// Split only at an ASCII boundary, including in recordings with non-ASCII text.
		mid := len(args) / 2
		for mid > 0 && args[mid]&0xc0 == 0x80 {
			mid--
		}
		delta.ToolCalls = append(delta.ToolCalls, openai.ToolCallDelta{
			Index: i, ID: call.ID, Type: call.Type,
			Function: &openai.FunctionDelta{Name: call.Function.Name, Arguments: args[:mid]},
		})
		tails = append(tails, openai.ToolCallDelta{Index: i, Function: &openai.FunctionDelta{Arguments: args[mid:]}})
	}
	frame(openai.Chunk{Choices: []openai.ChunkChoice{{Delta: delta}}})
	frame(openai.Chunk{Choices: []openai.ChunkChoice{{Delta: openai.Delta{ToolCalls: tails}, FinishReason: &finish}}})
	frame(openai.Chunk{Usage: &usage})
	out.WriteString("data: [DONE]\n\n")
	return out.String()
}

type formExchange struct {
	generations [][]byte
	probes      int
	log         bytes.Buffer
	handler     *http.ServeMux
}

func scriptedRoute(t *testing.T, on bool, store *session.Store, engine func(int, *http.Request) (*http.Response, error)) *formExchange {
	t.Helper()
	return switchedRoute(t, ChatCompletions{FormChecks: on, Sessions: store}, engine)
}

// switchedRoute registers the route with the switches of h and a scripted engine.
func switchedRoute(t *testing.T, h ChatCompletions, engine func(int, *http.Request) (*http.Response, error)) *formExchange {
	t.Helper()
	if h.Sessions == nil {
		h.Sessions = session.NewStore(session.Options{Disabled: true})
	}
	x := &formExchange{handler: http.NewServeMux()}
	h.ClientKey = func() string { return "client" }
	h.EngineURL = "http://engine.invalid"
	h.Logger = slog.New(slog.NewJSONHandler(&x.log, nil))
	h.Transport = transportFunc(func(req *http.Request) (*http.Response, error) {
		if req.Method == "GET" && req.URL.Path == "/health" {
			x.probes++
			return wireResponse(200, "{}"), nil
		}
		if req.Method != "POST" || req.URL.Path != chatPath {
			t.Error("unexpected engine route")
		}
		body, err := io.ReadAll(req.Body)
		if err != nil {
			return nil, err
		}
		x.generations = append(x.generations, body)
		return engine(len(x.generations), req)
	})
	h.Register(x.handler)
	return x
}

func wireResponse(status int, body string) *http.Response {
	return &http.Response{StatusCode: status, Header: http.Header{"Content-Type": {"application/json"}}, Body: io.NopCloser(strings.NewReader(body))}
}

// recordedUserAgent is the User-Agent header of the client version that made the recorded requests.
const recordedUserAgent = "opencode/latest/2.2.7/cli"

func (x *formExchange) post(body []byte) *httptest.ResponseRecorder {
	return x.postFrom(recordedUserAgent, body)
}

func (x *formExchange) postFrom(userAgent string, body []byte) *httptest.ResponseRecorder {
	req := httptest.NewRequest(http.MethodPost, chatPath, bytes.NewReader(body))
	req.Header.Set("Authorization", "Bearer client")
	req.Header.Set("User-Agent", userAgent)
	w := httptest.NewRecorder()
	x.handler.ServeHTTP(w, req)
	return w
}

func startFormStream(ctx context.Context, handler http.Handler, body []byte) (*httptest.ResponseRecorder, <-chan struct{}) {
	w := httptest.NewRecorder()
	req := httptest.NewRequestWithContext(ctx, "POST", chatPath, bytes.NewReader(body))
	req.Header.Set("Authorization", "Bearer client")
	req.Header.Set("User-Agent", recordedUserAgent)
	done := make(chan struct{})
	go func() { defer close(done); handler.ServeHTTP(w, req) }()
	return w, done
}

type engineFailureCase struct {
	name     string
	switches ChatCompletions
	stream   bool
	body     func() io.Reader
	client   string // The exact failure message for the client.
	logged   string // A part of the error in the request log. The client must not see it.
}

// An engine failure while a checked candidate is read gives the client a fixed message.
// The request log keeps the original cause.
func TestCheckedReplyEngineFailure(t *testing.T) {
	const stopped = "The engine stopped before the reply was complete."
	const cut = streamfault.Partial + `data: {"choices":[`
	connection := errors.New("synthetic connection reset")
	for _, tc := range []engineFailureCase{
		{"form stream cut", ChatCompletions{FormChecks: true}, true, func() io.Reader { return strings.NewReader(cut) }, stopped, "unexpected EOF"},
		{"loop stream cut", ChatCompletions{LoopChecks: true}, true, func() io.Reader { return strings.NewReader(cut) }, stopped, "unexpected EOF"},
		{"stream connection", ChatCompletions{FormChecks: true}, true, func() io.Reader { return iotest.ErrReader(connection) }, stopped, connection.Error()},
		{"complete connection", ChatCompletions{FormChecks: true}, false, func() io.Reader { return iotest.ErrReader(connection) }, stopped, connection.Error()},
		{"invalid chunk", ChatCompletions{FormChecks: true}, true, func() io.Reader { return strings.NewReader("data: {\n\n") }, "could not read the engine reply", "invalid engine stream chunk"},
		{"unfinished complete reply", ChatCompletions{FormChecks: true}, false, func() io.Reader { return strings.NewReader("{}") }, "could not read the engine reply", "expected one finished engine reply"},
	} {
		t.Run(tc.name, func(t *testing.T) { checkEngineFailure(t, tc) })
	}
}

func checkEngineFailure(t *testing.T, tc engineFailureCase) {
	x := switchedRoute(t, tc.switches, func(int, *http.Request) (*http.Response, error) {
		return &http.Response{StatusCode: 200, Header: http.Header{}, Body: io.NopCloser(tc.body())}, nil
	})
	w := x.post(repairRequest(t, tc.stream))

	got := readClient(t, w.Body.String(), tc.stream)
	if got.failure != tc.client || got.finish != "" {
		t.Fatalf("client failure = %q, finish = %q; want %q and no finish reason", got.failure, got.finish, tc.client)
	}
	if !tc.stream && w.Code != http.StatusBadGateway {
		t.Errorf("status = %d, want 502", w.Code)
	}
	if strings.Contains(w.Body.String(), tc.logged) {
		t.Errorf("client received the diagnostic %q", tc.logged)
	}
	row := engineFailureRow(t, x.log.String())
	errText, _ := row["error"].(string)
	if row["request_id"] != w.Header().Get("X-Request-ID") || row["candidate"] != 1.0 || !strings.Contains(errText, tc.logged) {
		t.Errorf("log row = %v, want this request, candidate 1 and an error with %q", row, tc.logged)
	}
}

// engineFailureRow returns the one "engine reply failed" row of a JSON request log.
func engineFailureRow(t *testing.T, log string) map[string]any {
	t.Helper()
	var rows []map[string]any
	for line := range strings.SplitSeq(strings.TrimSpace(log), "\n") {
		var row map[string]any
		if err := json.Unmarshal([]byte(line), &row); err != nil {
			t.Fatal(err)
		}
		if row["msg"] == "engine reply failed" {
			rows = append(rows, row)
		}
	}
	if len(rows) != 1 {
		t.Fatalf("engine reply failed rows = %v, want one", rows)
	}
	return rows[0]
}
