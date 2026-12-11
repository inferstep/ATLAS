// These tests use testing/synctest, which requires Go 1.25 or later.
//go:build go1.25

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
	"os"
	"path/filepath"
	"slices"
	"sync/atomic"
	"testing"
	"testing/synctest"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

type heldSession struct {
	handler   *http.ServeMux
	release   chan struct{} // Closing it lets the engine answer the first request with a tool call.
	first     *httptest.ResponseRecorder
	firstDone <-chan struct{}
}

// holdSession serves the endpoint and sends a first request, not streamed, whose engine call waits for release.
// The readiness check of the engine answers with the status health. Each later engine call gets the final answer.
func holdSession(t *testing.T, store *session.Store, formChecks bool, health int) *heldSession {
	t.Helper()
	toolCall := engineWire(t, readCall, "tool_calls", openai.Usage{}, false)
	answer := engineWire(t, finalAnswer, "stop", openai.Usage{}, false)
	held := &heldSession{handler: http.NewServeMux(), release: make(chan struct{})}
	var chatCalls atomic.Int32
	ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: "http://engine.invalid", FormChecks: formChecks, Sessions: store,
		Logger: slog.New(slog.NewJSONHandler(io.Discard, nil)),
		Transport: transportFunc(func(r *http.Request) (*http.Response, error) {
			if r.URL.Path == "/health" {
				return wireResponse(health, "{}"), nil
			}
			if chatCalls.Add(1) == 1 {
				<-held.release
				return wireResponse(http.StatusOK, toolCall), nil
			}
			return wireResponse(http.StatusOK, answer), nil
		}),
	}.Register(held.handler)
	held.first, held.firstDone = startFormStream(t.Context(), held.handler, recordRequest(t, false, "Read main.go.", 0))
	synctest.Wait() // The first request now holds the session.
	return held
}

// openTurnIDs gives the request IDs in the file open-turn of the one session under dataDir.
func openTurnIDs(t *testing.T, dataDir string) []string {
	t.Helper()
	paths, err := filepath.Glob(filepath.Join(dataDir, "sessions", "*", "open-turn"))
	if err != nil || len(paths) != 1 {
		t.Fatalf("open-turn files %v, %v; want one", paths, err)
	}
	raw, err := os.ReadFile(paths[0])
	if err != nil {
		t.Fatal(err)
	}
	var ids []string
	for line := range bytes.Lines(raw) {
		var request session.SavedRequest
		if err := json.Unmarshal(line, &request); err != nil {
			t.Fatal(err)
		}
		ids = append(ids, request.ID)
	}
	return ids
}

// A stream that finds the engine down while another request holds its session gets its reply at once.
// It is saved as a failed turn of its own. The open turn of the other request stays open.
func TestRecordSavesAStreamThatFoundTheEngineDownWhileItWaited(t *testing.T) {
	for _, formChecks := range []bool{false, true} {
		t.Run(fmt.Sprintf("checked=%t", formChecks), func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) {
				dataDir := t.TempDir()
				held := holdSession(t, session.NewStore(session.Options{DataDir: dataDir}), formChecks, http.StatusServiceUnavailable)
				checkFailedWaitingStream(t, held, dataDir, formChecks)
				checkOpenTurnContinues(t, held, dataDir)
			})
		})
	}
}

// checkFailedWaitingStream sends a stream while the first request holds the session, and checks its reply and its turn.
func checkFailedWaitingStream(t *testing.T, held *heldSession, dataDir string, formChecks bool) {
	t.Helper()
	w, done := startFormStream(t.Context(), held.handler, recordRequest(t, true, "Read main.go.", 0))
	<-done
	select {
	case <-held.firstDone:
		t.Fatal("the first request ended before the reply to the second request")
	default:
	}
	checkEndpointError(t, w.Result(), w.Body.String(), 502, "server_error", "The engine is unavailable.")
	close(held.release)
	<-held.firstDone

	turns := savedTurns(t, dataDir)
	want := []string{"stage session_wait engine_unavailable", "request engine_unavailable"}
	if len(turns) != 1 || !slices.Equal(eventSummaries(turns[0].Events), want) {
		t.Fatalf("saved turns %+v, want one turn with the events %q", turns, want)
	}
	level := 0
	if formChecks {
		level = 1
	}
	turn := turns[0]
	if turn.TurnID != w.Header().Get("X-Request-ID") || turn.TaskID != "task-1" || turn.Level != level || turn.Summary["outcome"] != "failed" {
		t.Fatalf("turn %s, task %s, level %d, summary %v", turn.TurnID, turn.TaskID, turn.Level, turn.Summary)
	}
	firstID := held.first.Header().Get("X-Request-ID")
	if ids := openTurnIDs(t, dataDir); !slices.Equal(ids, []string{firstID}) {
		t.Fatalf("open turn %q, want only the first request %s", ids, firstID)
	}
}

// checkOpenTurnContinues sends the final answer: it joins the open turn of the first request and ends it.
func checkOpenTurnContinues(t *testing.T, held *heldSession, dataDir string) {
	t.Helper()
	firstID := held.first.Header().Get("X-Request-ID")
	third, thirdDone := startFormStream(t.Context(), held.handler, recordRequest(t, false, "Read main.go.", 1))
	<-thirdDone
	turns := savedTurns(t, dataDir)
	thirdID := third.Header().Get("X-Request-ID")
	wantSpans := []string{firstID + " in " + firstID + "/turn", thirdID + " in " + firstID + "/turn"}
	if len(turns) != 2 || turns[1].TurnID != firstID || turns[1].Summary["outcome"] != "not_verified" ||
		!slices.Equal(requestSpans(turns[1].Events), wantSpans) {
		t.Fatalf("saved turns %+v, want a second turn with the requests %q", turns, wantSpans)
	}
}

// A client that goes away while its request waits for the session gets a stopped turn of its own.
func TestRecordStopsARequestWhoseClientLeftWhileItWaited(t *testing.T) {
	for _, tc := range []struct {
		name               string
		formChecks, stream bool
	}{
		{"plain", false, false},
		{"plain stream", false, true},
		{"checked", true, false},
		{"checked stream", true, true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) {
				dataDir := t.TempDir()
				held := holdSession(t, session.NewStore(session.Options{DataDir: dataDir}), tc.formChecks, http.StatusOK)
				ctx, cancel := context.WithCancel(t.Context())

				w, done := startFormStream(ctx, held.handler, recordRequest(t, tc.stream, "Read main.go.", 0))
				synctest.Wait() // The request now waits for the session.
				cancel()
				<-done
				close(held.release)
				<-held.firstDone

				turns := savedTurns(t, dataDir)
				want := []string{"stage session_wait client_gone", "request client_gone"}
				if len(turns) != 1 || turns[0].TurnID != w.Header().Get("X-Request-ID") || turns[0].Summary["outcome"] != "stopped" ||
					!slices.Equal(eventSummaries(turns[0].Events), want) {
					t.Fatalf("saved turns %+v, want one stopped turn with the events %q", turns, want)
				}
				firstID := held.first.Header().Get("X-Request-ID")
				if ids := openTurnIDs(t, dataDir); !slices.Equal(ids, []string{firstID}) {
					t.Fatalf("open turn %q, want only the first request %s", ids, firstID)
				}
			})
		})
	}
}

// Without a working session store, a stream that found the engine down while it waited saves nothing.
// Its reply is the same as with the store on.
func TestRecordOfAWaitingRequestNeedsTheSessionStore(t *testing.T) {
	failedDir := t.TempDir()
	if err := os.WriteFile(filepath.Join(failedDir, "sessions"), nil, 0o600); err != nil {
		t.Fatal(err)
	}
	var replies []string
	for _, tc := range []struct {
		name    string
		options session.Options
		records int
	}{
		{"on", session.Options{DataDir: t.TempDir()}, 1},
		{"off", session.Options{DataDir: t.TempDir(), Disabled: true}, 0},
		{"failed", session.Options{DataDir: failedDir}, 0},
	} {
		synctest.Test(t, func(t *testing.T) {
			held := holdSession(t, session.NewStore(tc.options), false, http.StatusServiceUnavailable)

			w, done := startFormStream(t.Context(), held.handler, recordRequest(t, true, "Read main.go.", 0))
			<-done
			close(held.release)
			<-held.firstDone

			replies = append(replies, fmt.Sprint(w.Code, " ", w.Body.String()))
			records, err := filepath.Glob(filepath.Join(tc.options.DataDir, "sessions", "*", "record"))
			if err != nil || len(records) != tc.records {
				t.Fatalf("store %s: record files %v, %v; want %d", tc.name, records, err, tc.records)
			}
		})
	}
	if replies[1] != replies[0] || replies[2] != replies[0] {
		t.Fatalf("the replies differ: %q", replies)
	}
}
