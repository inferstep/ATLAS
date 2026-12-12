package endpoint

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

// clientRequestRows gives the rows with the message "client request" in a JSON log.
func clientRequestRows(t *testing.T, log string) []map[string]any {
	t.Helper()
	var rows []map[string]any
	for line := range strings.Lines(log) {
		var row map[string]any
		if err := json.Unmarshal([]byte(line), &row); err != nil {
			t.Fatal(err)
		}
		if row["msg"] == "client request" {
			rows = append(rows, row)
		}
	}
	return rows
}

func TestStreamedReplyGetsOneRequestLine(t *testing.T) {
	const frames = "data: " + `{"choices":[{"delta":{"content":"private reply"}}]}` + "\n\ndata: [DONE]\n\n"
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "text/event-stream")
		io.WriteString(w, frames)
	}))
	t.Cleanup(engine.Close)
	var log bytes.Buffer
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL,
		Logger: slog.New(slog.NewJSONHandler(&log, nil)),
	})

	resp, body := postChat(t, server, "Bearer client", []byte(`{"stream":true,"messages":[{"role":"user","content":"private task"}]}`))

	if resp.StatusCode != 200 || body != frames {
		t.Fatalf("reply = %s %q", resp.Status, body)
	}
	rows := clientRequestRows(t, log.String())
	if len(rows) != 1 {
		t.Fatalf("%d request lines, want 1: %v", len(rows), rows)
	}
	row := rows[0]
	if row["method"] != "POST" || row["path"] != chatPath || row["status"] != 200.0 || row["request_id"] != resp.Header.Get("X-Request-ID") {
		t.Errorf("request line = %v", row)
	}
	if _, ok := row["duration_ms"].(float64); !ok {
		t.Errorf("request line has no duration: %v", row)
	}
	for _, private := range []string{"private", "Bearer"} {
		if strings.Contains(log.String(), private) {
			t.Errorf("the log holds %q: %s", private, log.String())
		}
	}
}

func TestRepairedReplyGetsOneRequestLine(t *testing.T) {
	x := scriptedRoute(t, true, nil, func(call int, _ *http.Request) (*http.Response, error) {
		message, finish := repairMessage(cutArgs), "length"
		if call == 2 {
			message, finish = repairMessage(fixedArgs), "tool_calls"
		}
		return wireResponse(200, engineWire(t, message, finish, openai.Usage{CompletionTokens: 5}, false)), nil
	})

	reply := x.post(repairRequest(t, false))

	if reply.Code != 200 || len(x.generations) != 2 {
		t.Fatalf("status %d after %d engine requests, want 200 after 2", reply.Code, len(x.generations))
	}
	rows := clientRequestRows(t, x.log.String())
	if len(rows) != 1 || rows[0]["status"] != 200.0 || rows[0]["request_id"] != reply.Header().Get("X-Request-ID") {
		t.Errorf("request lines = %v, want one with status 200 and the request ID", rows)
	}
}

func TestRefusedKeyGetsARequestLineWithoutTheKey(t *testing.T) {
	var log bytes.Buffer
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: "http://engine.invalid",
		Logger: slog.New(slog.NewJSONHandler(&log, nil)),
	})

	resp, _ := postChat(t, server, "Bearer wrong-key", []byte(`{}`))

	if resp.StatusCode != 401 {
		t.Fatalf("status = %d, want 401", resp.StatusCode)
	}
	rows := clientRequestRows(t, log.String())
	if len(rows) != 1 || rows[0]["status"] != 401.0 || rows[0]["path"] != chatPath {
		t.Fatalf("request lines = %v, want one with status 401", rows)
	}
	if _, ok := rows[0]["request_id"]; ok || strings.Contains(log.String(), "wrong-key") {
		t.Errorf("a refused request shows a request ID or its key: %s", log.String())
	}
}

func TestOnlyTheChatAndTheModelsRouteGetRequestLines(t *testing.T) {
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/props" {
			io.WriteString(w, `{"default_generation_settings":{"n_ctx":16384}}`)
			return
		}
		io.WriteString(w, `{"data":[{"id":"engine-model"}]}`)
	}))
	t.Cleanup(engine.Close)
	var log bytes.Buffer
	mux := http.NewServeMux()
	ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL,
		Logger: slog.New(slog.NewJSONHandler(&log, nil)),
	}.Register(mux)

	for _, path := range []string{"/health", "/ready", "/version", "/events", "/v1/models?private=query"} {
		request := httptest.NewRequest(http.MethodGet, path, nil)
		if path != "/events" { // Without the key, /events answers at once with 401.
			request.Header.Set("Authorization", "Bearer client")
		}
		mux.ServeHTTP(httptest.NewRecorder(), request)
	}

	rows := clientRequestRows(t, log.String())
	if len(rows) != 1 || rows[0]["method"] != "GET" || rows[0]["path"] != "/v1/models" || rows[0]["status"] != 200.0 {
		t.Errorf("request lines = %v, want only GET /v1/models with status 200", rows)
	}
}

func TestClientThatLeavesBeforeTheChatReplyGetsNoStatus(t *testing.T) {
	ctx, leave := context.WithCancel(t.Context())
	engine := httptest.NewServer(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
		io.Copy(io.Discard, r.Body) // The server notices a closed connection only after it read the body.
		leave()
		<-r.Context().Done()
	}))
	t.Cleanup(engine.Close)
	var log bytes.Buffer
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL,
		Logger: slog.New(slog.NewJSONHandler(&log, nil)),
	})
	request, err := http.NewRequestWithContext(ctx, http.MethodPost, server.URL+chatPath, strings.NewReader(`{"messages":[]}`))
	if err != nil {
		t.Fatal(err)
	}
	request.Header.Set("Authorization", "Bearer client")

	_, err = server.Client().Do(request)
	server.Close() // It waits for the end of the handler.

	if !errors.Is(err, context.Canceled) {
		t.Fatalf("client error = %v, want a canceled request", err)
	}
	rows := clientRequestRows(t, log.String())
	if len(rows) != 1 || rows[0]["outcome"] != "client_gone" || rows[0]["method"] != "POST" || rows[0]["path"] != chatPath {
		t.Fatalf("request lines = %v, want one with the outcome client_gone", rows)
	}
	if status, ok := rows[0]["status"]; ok {
		t.Errorf("the line shows status %v, but the client got no status", status)
	}
	for _, name := range []string{"duration_ms", "request_id"} {
		if _, ok := rows[0][name]; !ok {
			t.Errorf("the line has no %s: %v", name, rows[0])
		}
	}
}

func TestClientThatLeavesBeforeTheModelListGetsNoStatus(t *testing.T) {
	ctx, leave := context.WithCancel(t.Context())
	engine := httptest.NewServer(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
		leave()
		<-r.Context().Done()
	}))
	t.Cleanup(engine.Close)
	var log bytes.Buffer
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL,
		Logger: slog.New(slog.NewJSONHandler(&log, nil)),
	})
	request, err := http.NewRequestWithContext(ctx, http.MethodGet, server.URL+modelsPath, nil)
	if err != nil {
		t.Fatal(err)
	}
	request.Header.Set("Authorization", "Bearer client")

	_, err = server.Client().Do(request)
	server.Close() // It waits for the end of the handler.

	if !errors.Is(err, context.Canceled) {
		t.Fatalf("client error = %v, want a canceled request", err)
	}
	rows := clientRequestRows(t, log.String())
	if len(rows) != 1 || rows[0]["outcome"] != "client_gone" || rows[0]["method"] != "GET" || rows[0]["path"] != modelsPath {
		t.Fatalf("request lines = %v, want one with the outcome client_gone", rows)
	}
	if status, ok := rows[0]["status"]; ok {
		t.Errorf("the line shows status %v, but the client got no status", status)
	}
}

func TestClientThatLeavesAStartedStreamKeepsTheStatus(t *testing.T) {
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		io.Copy(io.Discard, r.Body)
		w.Header().Set("Content-Type", "text/event-stream")
		w.WriteHeader(http.StatusOK)
		http.NewResponseController(w).Flush()
		<-r.Context().Done() // The stream has a header and no text.
	}))
	t.Cleanup(engine.Close)
	var log bytes.Buffer
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL,
		Logger: slog.New(slog.NewJSONHandler(&log, nil)),
	})
	request, err := http.NewRequest(http.MethodPost, server.URL+chatPath, strings.NewReader(`{"stream":true,"messages":[]}`))
	if err != nil {
		t.Fatal(err)
	}
	request.Header.Set("Authorization", "Bearer client")

	resp, err := server.Client().Do(request)
	if err != nil {
		t.Fatal(err)
	}
	resp.Body.Close() // The client leaves.
	server.Close()    // It waits for the end of the handler.

	rows := clientRequestRows(t, log.String())
	if len(rows) != 1 || rows[0]["status"] != 200.0 {
		t.Fatalf("request lines = %v, want one with status 200", rows)
	}
	if outcome, ok := rows[0]["outcome"]; ok {
		t.Errorf("the line shows outcome %v, but the client got a status", outcome)
	}
}
