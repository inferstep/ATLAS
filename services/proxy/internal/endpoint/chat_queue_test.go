// These tests use testing/synctest, which requires Go 1.25 or later.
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
	"strings"
	"sync/atomic"
	"syscall"
	"testing"
	"testing/iotest"
	"testing/synctest"
	"time"

	"github.com/itigges22/atlas-proxy/internal/session"
)

const agentFields = `"model":"test-model", "tools":[{"type":"function","function":{"name":"read"}}],
	"messages":[{"role":"system","content":"help"},{"role":"user","content":"hello"}]`
const queuedStream = "{" + agentFields + `, "stream":true, "stream_options":{"include_usage":true}}`

type queuedChat struct {
	mux         *http.ServeMux
	owner       chan struct{}
	ownerDone   <-chan struct{}
	healthCalls atomic.Int32
	chatCalls   atomic.Int32
	countCalls  atomic.Int32
	log         bytes.Buffer
}

func engineResponse(status int, body string) *http.Response {
	return &http.Response{StatusCode: status, Header: http.Header{"Content-Type": {"application/json"}}, Body: io.NopCloser(strings.NewReader(body))}
}

func waitForReply(r *http.Request, release <-chan struct{}, body string) (*http.Response, error) {
	select {
	case <-release:
		return engineResponse(200, body), nil
	case <-r.Context().Done():
		return nil, r.Context().Err()
	}
}

// Hold the first chat call inside the registered handler. Both agents use the fingerprint.
func holdFirstChat(t *testing.T, masking bool, health, next transportFunc) *queuedChat {
	t.Helper()
	q := &queuedChat{mux: http.NewServeMux(), owner: make(chan struct{})}
	h := ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: "http://engine.invalid", EngineKey: "engine",
		Sessions: session.NewStore(session.Options{DataDir: t.TempDir()}),
		Logger:   slog.New(slog.NewJSONHandler(&q.log, nil)),
		Masking:  masking, ContextTokens: 32768,
		Transport: transportFunc(func(r *http.Request) (*http.Response, error) {
			if r.Header.Get("Authorization") != "Bearer engine" {
				t.Error("missing engine key")
			}
			switch {
			case r.Method == http.MethodGet && r.URL.Path == "/health":
				q.healthCalls.Add(1)
				return health(r)
			case r.Method == http.MethodPost && r.URL.Path == chatPath:
				if q.chatCalls.Add(1) > 1 {
					return next(r)
				}
				return waitForReply(r, q.owner, `{"choices":[]}`)
			case r.Method == http.MethodPost && (r.URL.Path == "/apply-template" || r.URL.Path == "/tokenize"):
				q.countCalls.Add(1)
				count := httptest.NewRecorder()
				countTokensByByte(count, r)
				return count.Result(), nil
			default:
				t.Errorf("unexpected engine request %s %s", r.Method, r.URL)
				return nil, errors.New("unexpected engine request")
			}
		}),
	}
	h.Register(q.mux)
	_, q.ownerDone = q.start(t.Context(), "{"+agentFields+"}", "client")
	synctest.Wait()
	q.checkCalls(t, 0, 1)
	return q
}

func (q *queuedChat) checkCalls(t *testing.T, health, chat int32) {
	t.Helper()
	if q.healthCalls.Load() != health || q.chatCalls.Load() != chat {
		t.Fatalf("health and chat calls = (%d, %d), want (%d, %d)", q.healthCalls.Load(), q.chatCalls.Load(), health, chat)
	}
}

func replyWith(status int, body string) transportFunc {
	return func(*http.Request) (*http.Response, error) { return engineResponse(status, body), nil }
}

type flushedResponse struct {
	*httptest.ResponseRecorder
	frames  chan string
	headers http.Header
	offset  int
}

func (w *flushedResponse) checkSilent(t *testing.T) {
	t.Helper()
	if w.Code != 0 || w.Body.Len() != 0 {
		t.Fatalf("expected silence, got status %d and body %q", w.Code, w.Body.String())
	}
}

func (w *flushedResponse) streamHeaders(t *testing.T) string {
	t.Helper()
	if w.Code != 200 || len(w.frames) != 1 || <-w.frames != "" {
		t.Fatalf("expected one header flush, got status %d and body %q", w.Code, w.Body.String())
	}
	id := w.headers.Get("X-Request-ID")
	if w.headers.Get("Content-Type") != "text/event-stream" || id == "" {
		t.Fatalf("flushed headers = %v", w.headers)
	}
	return id
}

func (w *flushedResponse) Flush() {
	w.ResponseRecorder.Flush()
	if w.headers == nil {
		w.headers = w.Header().Clone()
	}
	w.frames <- string(w.Body.Bytes()[w.offset:])
	w.offset = w.Body.Len()
}

func (q *queuedChat) start(ctx context.Context, body, key string) (*flushedResponse, <-chan struct{}) {
	req := httptest.NewRequestWithContext(ctx, http.MethodPost, chatPath, strings.NewReader(body))
	req.Header.Set("Authorization", "Bearer "+key)
	w := &flushedResponse{ResponseRecorder: httptest.NewRecorder(), frames: make(chan string, 16)}
	w.Code = 0 // Distinguish uncommitted headers from an explicit 200.
	done := make(chan struct{})
	go func() {
		defer close(done)
		defer close(w.frames)
		q.mux.ServeHTTP(w, req)
	}()
	return w, done
}

func TestQueuedStreamProgress(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		ready, reply := make(chan struct{}), make(chan struct{})
		const tail = "data: " + `{"choices":[{"delta":{"content":"yes"}}],"engine":1.00}` + "\r\n\r\n" +
			"data: " + `{"choices":[{"delta":{},"finish_reason":"stop"}]}` + "\n\n" +
			"data: " + `{"choices":[],"usage":{"prompt_tokens":7,"completion_tokens":3,"total_tokens":10}}` + "\n\n" +
			"data: [DONE]\n\n"
		q := holdFirstChat(t, false, func(r *http.Request) (*http.Response, error) {
			return waitForReply(r, ready, "{}")
		}, func(r *http.Request) (*http.Response, error) {
			if body, err := io.ReadAll(r.Body); err != nil || string(body) != queuedStream {
				t.Errorf("engine received %q, error %v", body, err)
			}
			return waitForReply(r, reply, tail)
		})
		w, done := q.start(t.Context(), queuedStream, "client")
		synctest.Wait()
		w.checkSilent(t)
		close(ready)
		synctest.Wait()
		id := w.streamHeaders(t)
		time.Sleep(15*time.Second - time.Nanosecond)
		synctest.Wait()
		if len(w.frames) != 0 {
			t.Fatalf("early update: %q", <-w.frames)
		}
		time.Sleep(time.Nanosecond)
		synctest.Wait()
		checkProgressFrame(t, w.frames, id, "waiting for session, 15 s")
		time.Sleep(15 * time.Second)
		synctest.Wait()
		checkProgressFrame(t, w.frames, id, "waiting for session, 30 s")
		q.checkCalls(t, 1, 1)

		close(q.owner)
		<-q.ownerDone
		synctest.Wait()
		checkProgressFrame(t, w.frames, id, "waiting for engine")
		time.Sleep(15 * time.Second)
		synctest.Wait()
		checkProgressFrame(t, w.frames, id, "waiting for engine, 15 s")
		close(reply)
		<-done
		var received strings.Builder
		for frame := range w.frames {
			received.WriteString(frame)
		}
		q.checkCalls(t, 1, 2)
		if received.String() != tail {
			t.Fatalf("engine frames = %q", received.String())
		}
		wait := requestStage(t, &q.log, id, "session_wait")
		engine := engineRecord(t, &q.log, id)
		if wait.DurationMS != 30_000 || wait.Outcome != "acquired" || engine.DurationMS != 15_000 || engine.Outcome != "complete" {
			t.Errorf("session wait = %+v, engine = %+v", wait, engine)
		}
	})
}

// The tool call's arguments are an object, not a string. The valid fields come after it.
func TestQueuedStreamWithWrongArgumentType(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		const request = `{"messages":[{"role":"system","content":"help"},{"role":"user","content":"hello"},` +
			`{"role":"assistant","tool_calls":[{"id":"call_1","type":"function","function":{"name":"read","arguments":{"path":"notes.txt"}}}]}],` +
			`"model":"test-model","tools":[{"type":"function","function":{"name":"read"}}],"stream":true}`
		q := holdFirstChat(t, false, replyWith(200, "{}"), func(r *http.Request) (*http.Response, error) {
			if body, err := io.ReadAll(r.Body); err != nil || string(body) != request {
				t.Errorf("engine received %q, error %v", body, err)
			}
			return engineResponse(200, "data: [DONE]\n\n"), nil
		})
		w, done := q.start(t.Context(), request, "client")
		synctest.Wait()
		q.checkCalls(t, 1, 1)
		id := w.streamHeaders(t)
		time.Sleep(15 * time.Second)
		synctest.Wait()
		checkProgressFrame(t, w.frames, id, "waiting for session, 15 s")

		close(q.owner)
		<-q.ownerDone
		<-done
		q.checkCalls(t, 1, 2)
	})
}

func TestQueuedReadinessFailure(t *testing.T) {
	for _, tc := range []struct {
		name   string
		status int
		fault  error
	}{
		{"refused", 0, syscall.ECONNREFUSED},
		{"loading", 503, nil},
		{"redirect", 307, nil},
	} {
		t.Run(tc.name, func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) {
				body := &observedBody{Reader: strings.NewReader("{}")}
				q := holdFirstChat(t, false, func(*http.Request) (*http.Response, error) {
					if tc.fault != nil {
						return nil, tc.fault
					}
					return &http.Response{StatusCode: tc.status, Header: http.Header{"Location": {"/other"}}, Body: body}, nil
				}, replyWith(200, "unexpected generation"))
				w, done := q.start(t.Context(), queuedStream, "client")
				<-done
				checkEndpointError(t, w.Result(), w.Body.String(), 502, "server_error", "The engine is unavailable.")
				q.checkCalls(t, 1, 1)
				if w.Flushed || body.closed != (tc.fault == nil) {
					t.Fatalf("stream flushed = %t, readiness body closed = %t", w.Flushed, body.closed)
				}
				close(q.owner)
				<-q.ownerDone
			})
		})
	}
}

func TestQueuedReadinessDeadline(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		q := holdFirstChat(t, false, func(r *http.Request) (*http.Response, error) {
			<-r.Context().Done()
			return nil, r.Context().Err()
		}, replyWith(200, "unexpected generation"))
		w, done := q.start(t.Context(), queuedStream, "client")
		<-done
		checkEndpointError(t, w.Result(), w.Body.String(), 502, "server_error", "The engine is unavailable.")
		q.checkCalls(t, 1, 1)
		close(q.owner)
		<-q.ownerDone
	})
}

const contextErrorJSON = `{"error":{"type":"exceed_context_size_error","message":"too long","n_ctx":32,"code":400},"engine":1.00}`

func TestQueuedChatFailure(t *testing.T) {
	const unavailable = `{"error":{"message":"engine unavailable","type":"server_error","param":null,"code":null}}`
	const stopped = `{"error":{"message":"The engine stopped before the reply was complete.","type":"server_error","param":null,"code":null}}`
	connectionError := errors.New("synthetic connection reset while reading the engine")
	for _, tc := range []struct {
		name     string
		generate transportFunc
		want     string // The final data frame that the client receives.
		logged   string // The error on the engine record of the request log.
	}{
		{"lost connection", func(*http.Request) (*http.Response, error) { return nil, io.ErrUnexpectedEOF }, unavailable, "engine unavailable"},
		{"engine loading", replyWith(503, "loading"), unavailable, "engine unavailable"},
		{"context rejection", replyWith(400, strings.Replace(contextErrorJSON, "{", "{\n", 1)), contextErrorJSON, "the engine rejected the request"},
		{"body lost", func(*http.Request) (*http.Response, error) {
			return &http.Response{StatusCode: 200, Body: io.NopCloser(iotest.ErrReader(connectionError))}, nil
		}, stopped, connectionError.Error()},
		{"error body lost", func(*http.Request) (*http.Response, error) {
			return &http.Response{StatusCode: 500, Body: io.NopCloser(iotest.ErrReader(connectionError))}, nil
		}, stopped, connectionError.Error()},
	} {
		t.Run(tc.name, func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) {
				q := holdFirstChat(t, false, replyWith(200, "{}"), tc.generate)
				w, done := q.start(t.Context(), queuedStream, "client")
				synctest.Wait()
				id := w.streamHeaders(t)
				close(q.owner)
				<-q.ownerDone
				<-done
				q.checkCalls(t, 1, 2)
				if len(w.frames) != 2 {
					t.Fatalf("expected engine stage and one error, got %q", w.Body.String())
				}
				if stage := <-w.frames; !strings.Contains(stage, id) || !strings.Contains(stage, "waiting for engine") {
					t.Fatalf("engine stage = %q", stage)
				}
				if last := <-w.frames; last != "data: "+tc.want+"\n\n" {
					t.Fatalf("terminal error = %q", last)
				}
				checkEngineError(t, &q.log, id, tc.logged)
			})
		})
	}
}

// checkEngineError fails the test unless the engine record for id has the error want.
func checkEngineError(t *testing.T, log *bytes.Buffer, id, want string) {
	t.Helper()
	if row := engineRecord(t, log, id); row.Error != want {
		t.Errorf("engine record error = %q, want %q", row.Error, want)
	}
}

func TestQueuedUnsupportedHealthRoute(t *testing.T) {
	for _, status := range []int{404, 405} {
		t.Run(http.StatusText(status), func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) {
				const rejection = " " + contextErrorJSON + "\n"
				q := holdFirstChat(t, false, replyWith(status, "{}"), replyWith(400, rejection))
				w, done := q.start(t.Context(), queuedStream, "client")
				time.Sleep(30 * time.Second)
				synctest.Wait()
				w.checkSilent(t)
				q.checkCalls(t, 1, 1)
				close(q.owner)
				<-q.ownerDone
				<-done
				if w.Code != 400 || w.Body.String() != rejection || w.Header().Get("Content-Type") != "application/json" {
					t.Fatalf("fallback changed rejection: %d %q", w.Code, w.Body.String())
				}
				q.checkCalls(t, 1, 2)
			})
		})
	}
}

func TestQueuedCancellation(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		q := holdFirstChat(t, false, replyWith(200, "{}"), replyWith(200, `{"choices":[]}`))
		badKey, rejected := q.start(t.Context(), queuedStream, "wrong")
		<-rejected
		if badKey.Code != 401 {
			t.Fatalf("unauthorized status = %d", badKey.Code)
		}
		q.checkCalls(t, 0, 1)
		ctx, cancel := context.WithCancel(t.Context())
		w, done := q.start(ctx, queuedStream, "client")
		synctest.Wait()
		id := w.streamHeaders(t)
		cancel()
		<-done
		wait := requestStage(t, &q.log, id, "session_wait")
		q.checkCalls(t, 1, 1)
		if wait.Outcome != "client_gone" || w.Body.Len() != 0 {
			t.Fatalf("cancelled waiter: %+v, body %q", wait, w.Body.String())
		}

		retry, finished := q.start(t.Context(), "{"+agentFields+"}", "client")
		synctest.Wait()
		q.checkCalls(t, 1, 1)
		retry.checkSilent(t)
		close(q.owner)
		<-q.ownerDone
		<-finished
		q.checkCalls(t, 1, 2)
		if retry.Body.String() != `{"choices":[]}` {
			t.Fatalf("retry body = %q", retry.Body.String())
		}
	})
}

func TestQueuedDisconnectHoldsSessionThroughReaderCleanup(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		body, engine := io.Pipe()
		defer engine.Close()
		held := &heldReader{ReadCloser: body, reading: make(chan struct{}), closed: make(chan struct{}), release: make(chan struct{})}
		q := holdFirstChat(t, false, replyWith(200, "{}"), func(r *http.Request) (*http.Response, error) {
			if held.closes.Load() == 0 {
				return &http.Response{StatusCode: 200, Body: held}, nil
			}
			return engineResponse(200, `{"choices":[]}`), nil
		})
		ctx, cancel := context.WithCancel(t.Context())
		w, done := q.start(ctx, queuedStream, "client")
		synctest.Wait()
		id := w.streamHeaders(t)
		close(q.owner)
		<-q.ownerDone
		<-held.reading
		cancel()
		<-held.closed
		retry, finished := q.start(t.Context(), "{"+agentFields+"}", "client")
		synctest.Wait()
		retry.checkSilent(t)
		q.checkCalls(t, 1, 2)

		close(held.release)
		<-done
		<-finished
		q.checkCalls(t, 1, 3)
		if held.closes.Load() != 1 || retry.Body.String() != `{"choices":[]}` {
			t.Fatalf("engine body closes = %d, retry = %q", held.closes.Load(), retry.Body.String())
		}
		if row := engineRecord(t, &q.log, id); row.Outcome != "client_gone" {
			t.Errorf("disconnect outcome = %q", row.Outcome)
		}
	})
}

func TestQueuedCompleteRequests(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		q := holdFirstChat(t, false, replyWith(503, "unexpected readiness check"), replyWith(200, `{"choices":[]}`))
		omitted, omittedDone := q.start(t.Context(), "{"+agentFields+"}", "client")
		off, offDone := q.start(t.Context(), "{"+agentFields+`,"stream":false}`, "client")
		time.Sleep(30 * time.Second)
		synctest.Wait()
		omitted.checkSilent(t)
		off.checkSilent(t)
		q.checkCalls(t, 0, 1)
		otherKey := strings.Replace(agentFields, "hello", "different", 1)
		for _, body := range []string{"{" + otherKey + "}", `{"messages":[{"role":"system","content":"help"},{"role":"user","content":"hello"}]}`} {
			w, done := q.start(t.Context(), body, "client")
			<-done
			if w.Body.String() != `{"choices":[]}` {
				t.Fatalf("independent request returned %q", w.Body.String())
			}
		}
		close(q.owner)
		<-q.ownerDone
		<-omittedDone
		<-offDone
		q.checkCalls(t, 0, 5)
		if off.Body.String() != `{"choices":[]}` || omitted.Body.String() != off.Body.String() {
			t.Fatal("each complete request must make exactly one chat call")
		}
	})
}

func TestQueuedStreamMasking(t *testing.T) {
	for _, masking := range []bool{false, true} {
		t.Run(fmt.Sprintf("masking=%v", masking), func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) { checkQueuedStreamMasking(t, masking) })
		})
	}
}

// A queued stream keeps its progress and its cancellation. Masking counts tokens only after the session is free.
func checkQueuedStreamMasking(t *testing.T, masking bool) {
	const tail = "data: " + `{"choices":[{"delta":{"content":"yes"}}]}` + "\n\n" + "data: [DONE]\n\n"
	request := func(oldest string) []byte {
		body := agentRequest(readStep("call_1", "big.go", oldest),
			readStep("call_2", "b.go", "b\n"), readStep("call_3", "c.go", "c\n"), readStep("call_4", "d.go", "d\n"))
		body["stream"] = true
		return marshal(t, body)
	}
	original := request(strings.Repeat("old line\n", 2000))
	want, counts := original, int32(0)
	if masking {
		want, counts = request("[result removed: read of big.go, 2000 lines]"), 2
	}
	q := holdFirstChat(t, masking, replyWith(200, "{}"), func(r *http.Request) (*http.Response, error) {
		if body, err := io.ReadAll(r.Body); err != nil || !bytes.Equal(body, want) {
			t.Errorf("engine received %s, error %v", body, err)
		}
		return engineResponse(200, tail), nil
	})
	ctx, cancel := context.WithCancel(t.Context())
	cancelled, cancelledDone := q.start(ctx, string(original), "client")
	w, done := q.start(t.Context(), string(original), "client")
	synctest.Wait()
	cancelledID, id := cancelled.streamHeaders(t), w.streamHeaders(t)
	cancel()
	<-cancelledDone
	time.Sleep(15 * time.Second)
	synctest.Wait()
	checkProgressFrame(t, w.frames, id, "waiting for session, 15 s")
	if q.countCalls.Load() != 0 {
		t.Fatal("masking counted tokens before the session was free")
	}

	close(q.owner)
	<-q.ownerDone
	<-done
	var received strings.Builder
	for frame := range w.frames {
		received.WriteString(frame)
	}
	if !strings.HasSuffix(received.String(), tail) || q.countCalls.Load() != counts {
		t.Errorf("client received %q; %d counting calls, want %d", received.String(), q.countCalls.Load(), counts)
	}
	q.checkCalls(t, 2, 2)
	if wait := requestStage(t, &q.log, cancelledID, "session_wait"); wait.Outcome != "client_gone" {
		t.Errorf("cancelled waiter: %+v", wait)
	}
}
