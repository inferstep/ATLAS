//go:build go1.25

package endpoint

import (
	"bytes"
	"context"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"reflect"
	"strings"
	"testing"
	"testing/synctest"
	"time"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

func startFormStream(ctx context.Context, handler http.Handler, body []byte) (*httptest.ResponseRecorder, <-chan struct{}) {
	w := httptest.NewRecorder()
	req := httptest.NewRequestWithContext(ctx, "POST", chatPath, bytes.NewReader(body))
	req.Header.Set("Authorization", "Bearer client")
	done := make(chan struct{})
	go func() { defer close(done); handler.ServeHTTP(w, req) }()
	return w, done
}

func TestQueuedFormStreamInheritsInterruptedRepair(t *testing.T) {
	synctest.Test(t, checkInterruptedRepair)
}

func checkInterruptedRepair(t *testing.T) {
	reader, writer := io.Pipe()
	defer writer.Close()
	held := &heldReader{ReadCloser: reader, reading: make(chan struct{}), closed: make(chan struct{}), release: make(chan struct{})}
	var interrupted context.Context
	x := scriptedRoute(t, true, session.NewStore(session.Options{DataDir: t.TempDir()}), func(call int, req *http.Request) (*http.Response, error) {
		if call == 2 {
			interrupted = req.Context()
			return &http.Response{StatusCode: 200, Body: held}, nil
		}
		return wireResponse(200, engineWire(t, repairMessage(cutArgs), "length", openai.Usage{CompletionTokens: 1}, true)), nil
	})
	ctx, cancel := context.WithCancel(t.Context())
	defer cancel()
	body := repairRequest(t, true)
	first, done := startFormStream(ctx, x.handler, body)
	<-held.reading
	second, retried := startFormStream(t.Context(), x.handler, body)
	synctest.Wait()
	time.Sleep(15 * time.Second)
	synctest.Wait()
	if !strings.Contains(first.Body.String(), "repairing (candidate 2), 15 s") || !strings.Contains(second.Body.String(), "waiting for session, 15 s") {
		t.Fatal("missing idle progress during repair or queue")
	}
	if len(x.generations) != 2 || x.probes != 2 {
		t.Fatal("queued stream generated before release")
	}
	cancel()
	<-held.closed
	synctest.Wait()
	if interrupted.Err() == nil || len(x.generations) != 2 {
		t.Fatal("disconnect failed to cancel or released ownership before cleanup")
	}
	if strings.Contains(first.Body.String(), "private-file") || strings.Contains(first.Body.String(), `"tool_calls":[`) {
		t.Fatal("interrupted call reached client")
	}
	close(held.release)
	<-done
	<-retried
	got := readClient(t, second.Body.String(), true)
	if len(x.generations) != 4 || x.probes != 2 || !strings.Contains(got.failure, "length failed") || got.finish != "" || len(got.message.ToolCalls) > 0 {
		t.Fatal("queued retry did not stop after one remaining repair")
	}
}

func TestFormStreamShowsOnlyLiveThinkingBeforeSelection(t *testing.T) {
	for _, thinking := range []bool{false, true} {
		t.Run(fmt.Sprint(thinking), func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) {
				reader, writer := io.Pipe()
				x := scriptedRoute(t, true, nil, func(int, *http.Request) (*http.Response, error) {
					return &http.Response{StatusCode: 200, Body: reader}, nil
				})
				body := bytes.Replace(repairRequest(t, true), []byte(`"stream":true`), []byte(fmt.Sprintf(`"chat_template_kwargs":{"enable_thinking":%t},"stream":true`, thinking)), 1)
				w, done := startFormStream(t.Context(), x.handler, body)
				delta := `{"choices":[{"delta":{"reasoning_content":"live thought","content":"visible answer","tool_calls":[{"index":0,"id":"c","type":"function","function":{"name":"act","arguments":"{\"path\":\"file\"}"}}]}}]}`
				fmt.Fprintf(writer, "data: %s\n\n", delta)
				synctest.Wait()
				wire := w.Body.String()
				if strings.Contains(wire, "live thought") != thinking || strings.Contains(wire, "visible answer") || strings.Contains(wire, `"tool_calls":[`) {
					t.Fatal("unselected content or unexpected live thinking")
				}
				io.WriteString(writer, "data: "+`{"choices":[{"finish_reason":"tool_calls","delta":{}}]}`+"\n\ndata: [DONE]\n\n")
				writer.Close()
				<-done
				got := readClient(t, w.Body.String(), true)
				if got.message.Content == nil || *got.message.Content != "visible answer" || len(got.message.ToolCalls) != 1 || got.finish != "tool_calls" {
					t.Fatal("selected reply changed")
				}
			})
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

func TestQueuedFormStreamSelectsAValidReply(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		store := session.NewStore(session.Options{Disabled: true})
		body := repairRequest(t, true)
		request, err := openai.DecodeRequest(body)
		if err != nil {
			t.Fatal(err)
		}
		key := session.Identify("", nil, request.Messages)
		owner, err := store.BeginRequest(t.Context(), session.AgentTurn, key, *request)
		if err != nil {
			t.Fatal(err)
		}
		message := repairMessage(fixedArgs)
		x := scriptedRoute(t, true, store, func(int, *http.Request) (*http.Response, error) {
			return wireResponse(200, engineWire(t, message, "tool_calls", openai.Usage{CompletionTokens: 4}, true)), nil
		})
		w, done := startFormStream(t.Context(), x.handler, body)
		synctest.Wait()
		if len(x.generations) != 0 || !strings.Contains(w.Body.String(), "waiting for session") {
			t.Fatal("queued stream did not wait")
		}
		owner.Close()
		<-done
		got := readClient(t, w.Body.String(), true)
		if x.probes != 1 || len(x.generations) != 1 || !reflect.DeepEqual(got.message.ToolCalls, message.ToolCalls) || got.usage.CompletionTokens != 4 {
			t.Fatal("queued selection changed calls or usage")
		}
	})
}
