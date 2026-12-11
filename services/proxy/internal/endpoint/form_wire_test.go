package endpoint

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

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
func (x *formExchange) post(body []byte) *httptest.ResponseRecorder {
	req := httptest.NewRequest(http.MethodPost, chatPath, bytes.NewReader(body))
	req.Header.Set("Authorization", "Bearer client")
	w := httptest.NewRecorder()
	x.handler.ServeHTTP(w, req)
	return w
}

func startFormStream(ctx context.Context, handler http.Handler, body []byte) (*httptest.ResponseRecorder, <-chan struct{}) {
	w := httptest.NewRecorder()
	req := httptest.NewRequestWithContext(ctx, "POST", chatPath, bytes.NewReader(body))
	req.Header.Set("Authorization", "Bearer client")
	done := make(chan struct{})
	go func() { defer close(done); handler.ServeHTTP(w, req) }()
	return w, done
}
