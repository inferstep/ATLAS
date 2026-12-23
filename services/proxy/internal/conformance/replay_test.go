package conformance_test

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	"github.com/itigges22/atlas-proxy/internal/endpoint"
	"github.com/itigges22/atlas-proxy/internal/session"
)

const chatPath = "/v1/chat/completions"

func fixture(t *testing.T, name string) []byte {
	t.Helper()
	body, err := os.ReadFile(filepath.Join("../../../../tests/conformance", name))
	if err != nil {
		t.Fatal(err)
	}
	if len(bytes.TrimSpace(body)) == 0 {
		t.Fatalf("empty fixture %s", name)
	}
	return body
}

func post(t *testing.T, server *httptest.Server, body []byte) *http.Response {
	t.Helper()
	ctx, cancel := context.WithTimeout(t.Context(), 5*time.Second)
	t.Cleanup(cancel)
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, server.URL+chatPath, bytes.NewReader(body))
	if err != nil {
		t.Fatal(err)
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Authorization", "Bearer fixture")
	resp, err := server.Client().Do(req)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { resp.Body.Close() })
	return resp
}

func checkHeaders(t *testing.T, resp *http.Response, status int, contentType string) {
	t.Helper()
	if resp.StatusCode != status || resp.Header.Get("Content-Type") != contentType {
		t.Fatalf("received %s (%s), want %d (%s)", resp.Status, resp.Header.Get("Content-Type"), status, contentType)
	}
}

func readBody(t *testing.T, body io.Reader) []byte {
	t.Helper()
	b, err := io.ReadAll(body)
	if err != nil {
		t.Fatal(err)
	}
	return b
}

type recordedCase struct{ Request, Reply string }

func TestRecordedRequests(t *testing.T) {
	var recordings map[string][]recordedCase
	if err := json.Unmarshal(fixture(t, "writer/recordings.json"), &recordings); err != nil {
		t.Fatal(err)
	}
	var replies map[string][]string
	if err := json.Unmarshal(fixture(t, "writer/replies.json"), &replies); err != nil {
		t.Fatal(err)
	}
	for _, client := range []string{"OpenCode", "Crush", "Goose", "Zed", "Qwen Code", "Cline"} {
		t.Run(client, func(t *testing.T) {
			if len(recordings[client]) == 0 {
				t.Fatal("missing client recording")
			}
			for _, recording := range recordings[client] {
				t.Run(strings.TrimSuffix(filepath.Base(recording.Request), ".json"), func(t *testing.T) {
					replay(t, recording, replies[recording.Reply])
				})
			}
		})
	}
}

func replay(t *testing.T, recording recordedCase, frames []string) {
	t.Helper()
	body := fixture(t, recording.Request)
	var request struct {
		Messages []json.RawMessage
		Stream   bool
	}
	if err := json.Unmarshal(body, &request); err != nil || !request.Stream || len(request.Messages) == 0 {
		t.Fatalf("expected a recorded streaming chat request in %s", recording.Request)
	}
	if len(frames) < 2 || frames[len(frames)-1] != "data: [DONE]\n\n" {
		t.Fatalf("missing or incomplete expected reply %q", recording.Reply)
	}
	want := []byte(strings.Join(frames, ""))
	var calls atomic.Int32
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		calls.Add(1)
		got, err := io.ReadAll(r.Body)
		if err != nil || r.Method != http.MethodPost || r.URL.Path != chatPath || !bytes.Equal(got, body) {
			t.Errorf("engine received a different request for %s (read error %v)", recording.Request, err)
		}
		w.Header().Set("Content-Type", "text/event-stream")
		_, _ = w.Write(want)
	}))
	defer engine.Close()
	server := registered(t, engine.URL)
	resp := post(t, server, body)
	checkHeaders(t, resp, 200, "text/event-stream")
	if got := readBody(t, resp.Body); !bytes.Equal(got, want) {
		t.Fatalf("forwarded frames differ from %s", recording.Reply)
	}
	if calls.Load() != 1 {
		t.Fatalf("engine calls = %d, want 1", calls.Load())
	}
}

func registered(t *testing.T, engineURL string) *httptest.Server {
	t.Helper()
	mux := http.NewServeMux()
	h := endpoint.ChatCompletions{
		EngineURL: engineURL, ClientKey: func() string { return "fixture" },
		Sessions: session.NewStore(session.Options{DataDir: t.TempDir()}),
	}
	h.Register(mux)
	server := httptest.NewServer(mux)
	t.Cleanup(server.Close)
	return server
}

func TestErrorBeforeStream(t *testing.T) {
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusServiceUnavailable)
	}))
	defer engine.Close()
	resp := post(t, registered(t, engine.URL), fixture(t, "opencode/2.5.1-read-result.json"))
	checkHeaders(t, resp, 502, "application/json")
	checkJSON(t, readBody(t, resp.Body), `{"error":{"message":"The engine is unavailable.","type":"server_error","param":null,"code":null}}`)
}
