package endpoint

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"log"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

func newChatServer(t *testing.T, h ChatCompletions) *httptest.Server {
	t.Helper()
	if h.Sessions == nil {
		h.Sessions = session.NewStore(session.Options{DataDir: t.TempDir()})
	}
	mux := http.NewServeMux()
	h.Register(mux)
	server := httptest.NewServer(mux)
	// A busy computer can need more than 5 seconds.
	server.Client().Timeout = time.Minute
	t.Cleanup(server.Close)
	return server
}

// postChat sends the request from a client that no profile recognizes.
func postChat(t *testing.T, server *httptest.Server, auth string, body []byte) (*http.Response, string) {
	t.Helper()
	return postChatFrom(t, server, auth, "other-client/1.0", body)
}

func postChatFrom(t *testing.T, server *httptest.Server, auth, userAgent string, body []byte) (*http.Response, string) {
	t.Helper()
	req, err := http.NewRequest(http.MethodPost, server.URL+"/v1/chat/completions", bytes.NewReader(body))
	if err != nil {
		t.Fatal(err)
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("User-Agent", userAgent)
	if auth != "" {
		req.Header.Set("Authorization", auth)
	}
	resp, err := server.Client().Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	reply, err := io.ReadAll(resp.Body)
	if err != nil {
		t.Fatal(err)
	}
	return resp, string(reply)
}

func recordedRequestFields(t *testing.T) map[string]json.RawMessage {
	t.Helper()
	recording, err := os.ReadFile("../../../../tests/conformance/opencode/2.5.1-read-result.json")
	if err != nil {
		t.Fatal(err)
	}
	var fields map[string]json.RawMessage
	if err := json.Unmarshal(recording, &fields); err != nil {
		t.Fatal(err)
	}
	fields["new_engine_option"] = json.RawMessage(`{"value":9007199254740993}`)
	return fields
}

func TestRecordedCompleteRequest(t *testing.T) {
	fields := recordedRequestFields(t)
	delete(fields, "stream_options")
	delete(fields, "max_completion_tokens")

	for _, mode := range []string{"omitted", "false"} {
		if mode == "false" {
			fields["stream"] = json.RawMessage("false")
		} else {
			delete(fields, "stream")
		}
		body, err := json.MarshalIndent(fields, "", "  ")
		if err != nil {
			t.Fatal(err)
		}
		t.Run(mode, func(t *testing.T) { checkCompleteExchange(t, body) })
	}
}

func checkCompleteExchange(t *testing.T, body []byte) {
	t.Helper()
	const reply = `{
		"choices": [{
			"message": {"role":"assistant","content":null,"tool_calls":[
				{"id":"call_2","type":"function","function":{"name":"read","arguments":"{}"}}
			]},
			"finish_reason": "tool_calls"
		}],
		"usage": {"prompt_tokens":7,"completion_tokens":3,"total_tokens":10},
		"engine_extension": 1.00
	}`
	var calls atomic.Int32
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		calls.Add(1)
		got, err := io.ReadAll(r.Body)
		if err != nil || !bytes.Equal(got, body) {
			t.Errorf("engine received different request bytes (read error %v)", err)
		}
		if r.Method != http.MethodPost || r.URL.Path != "/v1/chat/completions" {
			t.Errorf("engine received %s %s", r.Method, r.URL)
		}
		w.Header().Set("Content-Type", "application/json; charset=utf-8")
		w.WriteHeader(http.StatusCreated)
		io.WriteString(w, reply)
	}))
	t.Cleanup(engine.Close)
	server := newChatServer(t, ChatCompletions{ClientKey: func() string { return "client" }, EngineURL: engine.URL})
	resp, got := postChat(t, server, "Bearer client", body)
	if resp.StatusCode != http.StatusCreated || resp.Header.Get("Content-Type") != "application/json; charset=utf-8" || got != reply {
		t.Errorf("client received %s, %v, %q", resp.Status, resp.Header, got)
	}
	if calls.Load() != 1 {
		t.Errorf("engine received %d requests, want 1", calls.Load())
	}
}

func TestLoopbackClientKey(t *testing.T) {
	var logs bytes.Buffer
	savedLog := log.Writer()
	log.SetOutput(&logs)
	t.Cleanup(func() { log.SetOutput(savedLog) })

	const key = "test-client-credential"
	var calls atomic.Int32
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		calls.Add(1)
		if auth := r.Header.Values("Authorization"); len(auth) != 1 || auth[0] != "Bearer engine" {
			t.Error("engine received the wrong credential")
		}
		var wire bytes.Buffer
		if err := r.Write(&wire); err != nil || strings.Contains(wire.String(), key) {
			t.Error("could not verify that the client key stayed out of the engine request")
		}
		w.WriteHeader(http.StatusNoContent)
	}))
	t.Cleanup(engine.Close)
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return key }, EngineURL: engine.URL, EngineKey: "engine",
	})
	for _, auth := range []string{"", "Bearer wrong-credential", "Basic " + key} {
		resp, body := postChat(t, server, auth, []byte("{}"))
		checkEndpointError(t, resp, body, http.StatusUnauthorized, "authentication_error", "The API key is missing or wrong. Run `atlas key` to see the key.")
		if calls.Load() != 0 || strings.Contains(body, key) || strings.Contains(body, "wrong-credential") {
			t.Error("rejected request reached the engine or exposed the credential")
		}
	}
	resp, _ := postChat(t, server, "Bearer "+key, []byte("{}"))
	if resp.StatusCode != http.StatusNoContent || calls.Load() != 1 {
		t.Errorf("correct key returned %s with %d engine calls", resp.Status, calls.Load())
	}
	if strings.Contains(logs.String(), key) || strings.Contains(logs.String(), "wrong-credential") {
		t.Error("log contains a client credential")
	}
}

func TestLevelZeroContextRejection(t *testing.T) {
	const rejection = `{ "error": {"type":"exceed_context_size_error", "message":"prompt exceeds the context window", "n_ctx":32} }`
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.ContentLength <= 256 {
			t.Errorf("expected an oversized request, got %d bytes", r.ContentLength)
		}
		w.Header().Set("Content-Type", "application/problem+json")
		w.WriteHeader(http.StatusBadRequest)
		io.WriteString(w, rejection)
	}))
	t.Cleanup(engine.Close)
	server := newChatServer(t, ChatCompletions{ClientKey: func() string { return "client" }, EngineURL: engine.URL})
	for _, mode := range []string{"false", "true"} {
		bodyIn := `{"messages":[{"role":"user","content":"` + strings.Repeat("long prompt ", 64) + `"}],"stream":` + mode + "}"
		resp, body := postChat(t, server, "Bearer client", []byte(bodyIn))
		if resp.StatusCode != http.StatusBadRequest || resp.Header.Get("Content-Type") != "application/problem+json" || body != rejection {
			t.Errorf("stream=%s: context rejection changed: %s, %v, %q", mode, resp.Status, resp.Header, body)
		}
	}
}

func TestEngineOwnsInvalidRequestError(t *testing.T) {
	const input = `{"messages":`
	const rejection = `{"error":{"type":"invalid_request_error","message":"incomplete JSON"}}`
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		body, err := io.ReadAll(r.Body)
		if err != nil || string(body) != input {
			t.Errorf("engine request = %q, err %v", body, err)
		}
		w.Header().Set("Content-Type", "application/problem+json")
		w.WriteHeader(http.StatusBadRequest)
		io.WriteString(w, rejection)
	}))
	t.Cleanup(engine.Close)
	server := newChatServer(t, ChatCompletions{ClientKey: func() string { return "client" }, EngineURL: engine.URL})
	resp, body := postChat(t, server, "Bearer client", []byte(input))
	if resp.StatusCode != http.StatusBadRequest || body != rejection || resp.Header.Get("Content-Type") != "application/problem+json" {
		t.Errorf("invalid request response = %s, %v, %q", resp.Status, resp.Header, body)
	}
}

func TestEngineUnavailable(t *testing.T) {
	for _, fault := range []string{"unreachable", "unavailable"} {
		t.Run(fault, func(t *testing.T) {
			engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
				http.Error(w, "engine is loading", http.StatusServiceUnavailable)
			}))
			t.Cleanup(engine.Close)
			if fault == "unreachable" {
				engine.Close()
			}
			server := newChatServer(t, ChatCompletions{ClientKey: func() string { return "client" }, EngineURL: engine.URL})
			for _, body := range []string{"{}", `{"stream":true}`} {
				resp, body := postChat(t, server, "Bearer client", []byte(body))
				checkEndpointError(t, resp, body, http.StatusBadGateway, "server_error", "The engine is unavailable.")
			}
		})
	}
}

func checkEndpointError(t *testing.T, resp *http.Response, body string, status int, kind, message string) {
	t.Helper()
	var reply openai.ErrorResponse
	if err := json.Unmarshal([]byte(body), &reply); err != nil {
		t.Fatal(err)
	}
	if resp.StatusCode != status || resp.Header.Get("Content-Type") != "application/json" ||
		reply.Error.Type != kind || reply.Error.Message != message {
		t.Errorf("unexpected endpoint error: %s, %v, %s", resp.Status, resp.Header, body)
	}
}

func TestCancelCompleteRequest(t *testing.T) {
	started := make(chan struct{})
	canceled := make(chan struct{})
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		io.Copy(io.Discard, r.Body)
		close(started)
		select {
		case <-r.Context().Done():
			close(canceled)
		case <-time.After(5 * time.Second):
			t.Error("engine kept working after the client left")
		}
	}))
	t.Cleanup(engine.Close)
	server := newChatServer(t, ChatCompletions{ClientKey: func() string { return "client" }, EngineURL: engine.URL})
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, server.URL+"/v1/chat/completions", strings.NewReader("{}"))
	if err != nil {
		t.Fatal(err)
	}
	req.Header.Set("Authorization", "Bearer client")
	go func() {
		resp, err := server.Client().Do(req)
		if err == nil {
			resp.Body.Close()
		}
	}()
	select {
	case <-started:
		cancel()
	case <-time.After(5 * time.Second):
		t.Fatal("request did not reach the engine")
	}
	select {
	case <-canceled:
	case <-time.After(5 * time.Second):
		t.Fatal("engine request did not receive the cancellation")
	}
}

type transportFunc func(*http.Request) (*http.Response, error)

func (f transportFunc) RoundTrip(r *http.Request) (*http.Response, error) { return f(r) }

type observedBody struct {
	io.Reader
	closed bool
}

func (b *observedBody) Close() error {
	b.closed = true
	return nil
}

func TestClosesEngineBody(t *testing.T) {
	for _, status := range []int{http.StatusOK, http.StatusBadRequest, http.StatusServiceUnavailable} {
		body := &observedBody{Reader: strings.NewReader("{}")}
		h := ChatCompletions{
			ClientKey: func() string { return "client" }, EngineURL: "http://engine.invalid",
			Sessions: session.NewStore(session.Options{DataDir: t.TempDir()}),
			Transport: transportFunc(func(*http.Request) (*http.Response, error) {
				return &http.Response{StatusCode: status, Body: body}, nil
			}),
		}
		mux := http.NewServeMux()
		h.Register(mux)
		req := httptest.NewRequest(http.MethodPost, "/v1/chat/completions", strings.NewReader("{}"))
		req.Header.Set("Authorization", "Bearer client")
		mux.ServeHTTP(httptest.NewRecorder(), req)
		if !body.closed {
			t.Errorf("engine response body stayed open after status %d", status)
		}
	}
}
