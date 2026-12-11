package endpoint

import (
	"bytes"
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"sync/atomic"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/streamfault"
	"github.com/itigges22/atlas-proxy/internal/session"
)

func openChat(t *testing.T, server *httptest.Server, body []byte) *http.Response {
	t.Helper()
	req, err := http.NewRequest(http.MethodPost, server.URL+chatPath, bytes.NewReader(body))
	if err != nil {
		t.Fatal(err)
	}
	req.Header.Set("Authorization", "Bearer client")
	resp, err := server.Client().Do(req)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { resp.Body.Close() })
	return resp
}

func TestRecordedStreamFlushesHeadersAndFirstFrame(t *testing.T) {
	fields := recordedRequestFields(t)
	body, err := json.MarshalIndent(fields, "", "  ")
	if err != nil {
		t.Fatal(err)
	}

	const first = "data: " + `{"choices":[{"delta":{"reasoning_content":"thinking"}}],"x-engine":1.00}` + "\r\n\r\n"
	const tail = "data: " + `{"choices":[{"delta":{"content":"checking"}}]}` + "\n\n" +
		"data: " + `{"choices":[{"delta":{"tool_calls":[{"index":0,"id":"a","function":{"name":"read","arguments":"{"}}]}}]}` + "\n\n" +
		"data: " + `{"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"}"}}]}}]}` + "\n\n" +
		"data: " + `{"choices":[{"delta":{},"finish_reason":"tool_calls"}]}` + "\n\n" +
		"data: " + `{"choices":[],"usage":{"prompt_tokens":7,"completion_tokens":3,"total_tokens":10}}` + "\n\n" +
		"data: [DONE]\n\n"
	var calls atomic.Int32
	token, rest := make(chan struct{}), make(chan struct{})
	releaseToken := sync.OnceFunc(func() { close(token) })
	releaseRest := sync.OnceFunc(func() { close(rest) })
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		calls.Add(1)
		got, err := io.ReadAll(r.Body)
		if err != nil || !bytes.Equal(got, body) {
			t.Error("original request did not reach the engine")
		}
		w.Header().Set("Content-Type", "text/event-stream")
		controller := http.NewResponseController(w)
		if err := controller.Flush(); err != nil {
			return
		}
		<-token
		io.WriteString(w, first)
		if err := controller.Flush(); err != nil {
			return
		}
		<-rest
		io.WriteString(w, tail)
	}))
	t.Cleanup(engine.Close)
	server := newChatServer(t, ChatCompletions{ClientKey: func() string { return "client" }, EngineURL: engine.URL})
	defer releaseToken()
	defer releaseRest()
	resp := openChat(t, server, body)
	if resp.StatusCode != 200 || resp.Header.Get("Content-Type") != "text/event-stream" {
		t.Fatalf("before first token: %s, %v", resp.Status, resp.Header)
	}
	releaseToken()
	got := make([]byte, len(first))
	if _, err := io.ReadFull(resp.Body, got); err != nil || string(got) != first {
		t.Fatalf("first frame = %q, err %v", got, err)
	}
	releaseRest()
	remainder, err := io.ReadAll(resp.Body)
	if err != nil || string(remainder) != tail || calls.Load() != 1 {
		t.Fatalf("tail = %q, calls %d, err %v", remainder, calls.Load(), err)
	}
}

type stageRecord struct {
	ID         string `json:"request_id"`
	Stage      string `json:"stage"`
	DurationMS int64  `json:"duration_ms"`
	Outcome    string `json:"outcome"`
	Error      string `json:"error"`
}

func engineRecord(t *testing.T, log *bytes.Buffer, id string) stageRecord {
	t.Helper()
	return requestStage(t, log, id, "engine")
}

func requestStage(t *testing.T, log *bytes.Buffer, id, stage string) stageRecord {
	t.Helper()
	var records []stageRecord
	decoder := json.NewDecoder(bytes.NewReader(log.Bytes()))
	for decoder.More() {
		var row stageRecord
		if err := decoder.Decode(&row); err != nil {
			t.Fatal(err)
		}
		if row.Stage == stage && row.ID == id {
			records = append(records, row)
		}
	}
	if len(records) != 1 {
		t.Fatalf("%s records for %q = %v", stage, id, records)
	}
	return records[0]
}

func TestStreamFailureAfterPartialReply(t *testing.T) {
	const truncated = "data: " + `{"error":{"message":"The engine stopped before the reply was complete.","type":"server_error","param":null,"code":null}}` + "\n\n"
	for _, tc := range []struct{ fault, last, logged string }{
		{"error", streamfault.EngineError, "engine sent an error event"},
		{"cut", truncated, "unexpected EOF"},
	} {
		t.Run(tc.fault, func(t *testing.T) {
			var log bytes.Buffer
			engine := httptest.NewServer(streamfault.Engine(tc.fault))
			t.Cleanup(engine.Close)
			server := newChatServer(t, ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL,
				Logger: slog.New(slog.NewJSONHandler(&log, nil)),
			})
			resp, body := postChat(t, server, "Bearer client", []byte(`{"stream":true}`))
			if resp.StatusCode != 200 || resp.Header.Get("Content-Type") != "text/event-stream" {
				t.Fatalf("%s, %v", resp.Status, resp.Header)
			}
			if want := streamfault.Partial + tc.last; body != want {
				t.Fatalf("stream before end of file = %q, want %q", body, want)
			}
			if strings.Contains(body, tc.logged) {
				t.Errorf("client received the diagnostic %q", tc.logged)
			}
			if row := engineRecord(t, &log, resp.Header.Get("X-Request-ID")); row.Outcome != "engine_error" || row.Error != tc.logged {
				t.Errorf("engine record = %+v, want engine_error with error %q", row, tc.logged)
			}
		})
	}
}

type streamFailureCase struct {
	name         string
	health       int
	engineStatus int
	body         string
	code         int
}

func TestFormStreamErrorsBeforeAndAfterHeaders(t *testing.T) {
	for _, tc := range []streamFailureCase{
		{"unavailable", 503, 0, "", 502},
		{"legacy preflight", 404, 422, `{"error":{"message":"invalid engine option"}}`, 422},
		{"generation rejected", 200, 422, `{"error":{"message":"bad"}}`, 200},
		{"broken engine frame", 200, 200, "data: {broken}\n\n", 200},
	} {
		t.Run(tc.name, func(t *testing.T) {
			checkStreamFailure(t, tc)
		})
	}
}

func checkStreamFailure(t *testing.T, tc streamFailureCase) {
	t.Helper()
	var probes, calls int
	h := ChatCompletions{FormChecks: true, ClientKey: func() string { return "client" }, Logger: slog.New(slog.NewTextHandler(io.Discard, nil)), Sessions: session.NewStore(session.Options{Disabled: true})}
	h.Transport = transportFunc(func(req *http.Request) (*http.Response, error) {
		if req.Method == "GET" {
			probes++
			return wireResponse(tc.health, ""), nil
		}
		calls++
		if tc.engineStatus == 0 {
			return nil, errors.New("unexpected generation")
		}
		return wireResponse(tc.engineStatus, tc.body), nil
	})
	mux := http.NewServeMux()
	h.Register(mux)
	w, done := startFormStream(t.Context(), mux, repairRequest(t, true))
	<-done
	wantCalls := 1
	if tc.engineStatus == 0 {
		wantCalls = 0
	}
	if w.Code != tc.code || probes != 1 || calls != wantCalls {
		t.Fatalf("status %d, probes %d, calls %d", w.Code, probes, calls)
	}
	got := readClient(t, w.Body.String(), tc.code == 200)
	if got.failure == "" || got.finish != "" || len(got.message.ToolCalls) > 0 || strings.Count(w.Body.String(), `"error":`) != 1 || strings.Contains(w.Body.String(), "[DONE]") {
		t.Fatal("expected one error and no successful finish")
	}
}
