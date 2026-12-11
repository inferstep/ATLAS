package openai

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

func TestForwardPreservesEngineFramesAroundIdle(t *testing.T) {
	body, engine := io.Pipe()
	defer engine.Close()
	clock := &manualClock{scheduled: make(chan time.Duration, 1)}
	s := Stream{clock: &streamClock{clock.now, clock.after}}
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		_ = s.Forward(r.Context(), w, body)
	})
	reader := bufio.NewReader(resp.Body)
	take(t, clock.scheduled)
	first := ": keep this comment\r\nx-extension: yes\r\ndata:  " +
		`{"x-engine":[1,2],"Error":{},"choices":[{"delta":{"tool_calls":[{"index":0,"id":"f","function":{"name":"read","arguments":"{"}}]}}]}` + "\r\n\r\n"
	clock.advance(5 * time.Second)
	comment := ": engine heartbeat\n\n"
	_, _ = io.WriteString(engine, comment)
	commentBytes := make([]byte, len(comment))
	if _, err := io.ReadFull(reader, commentBytes); err != nil || string(commentBytes) != comment {
		t.Fatalf("engine comment = %q, err = %v", commentBytes, err)
	}
	_, _ = io.WriteString(engine, first[:40])
	clock.advance(10 * time.Second)
	checkJSON(t, readChunk(t, reader).Choices, `[{"index":0,"delta":{"reasoning_content":"\nATLAS: waiting for engine, 15 s\n"},"finish_reason":null}]`)
	_, _ = io.WriteString(engine, first[40:])
	got := make([]byte, len(first))
	if _, err := io.ReadFull(reader, got); err != nil || string(got) != first {
		t.Fatalf("first engine event = %q, err = %v", got, err)
	}
	// The client has received the first event. The engine still holds the rest.
	tail := "data: " + `{"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"}"}}]}}]}` + "\n\n" +
		"data: " + `{"extra":77, "choices":[], "usage":{"prompt_tokens":9,"completion_tokens":4,"total_tokens":13}}` + "\r\n\r\n" +
		"data:[DONE]\r\n\r\n"
	_, _ = io.WriteString(engine, tail+"data: [DONE]\n\n")
	rest, err := io.ReadAll(reader)
	if err != nil || string(rest) != tail {
		t.Errorf("remaining engine bytes = %q, want %q, err = %v", rest, tail, err)
	}
}

func TestForwardFlushesCarriageReturnDelimitedEvent(t *testing.T) {
	body, engine := io.Pipe()
	defer engine.Close()
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		_ = (Stream{}).Forward(r.Context(), w, body)
	})
	first := "data: {}\r\r"
	_, _ = io.WriteString(engine, first)
	got := make([]byte, len(first))
	if _, err := io.ReadFull(resp.Body, got); err != nil || string(got) != first {
		t.Fatalf("before the next event: got %q, err = %v", got, err)
	}
	_, _ = io.WriteString(engine, "data: [DONE]\r\r")
	rest, err := io.ReadAll(resp.Body)
	if string(rest) != "data: [DONE]\r\r" || err != nil {
		t.Errorf("terminal event = %q, err = %v", rest, err)
	}
}

func TestForwardEndsOnEngineError(t *testing.T) {
	frame := "data: " + `{"error":{"message":"engine lost","type":"server_error","extra":true}}` + "\n\n"
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		body := io.NopCloser(strings.NewReader(frame + "data: [DONE]\n\n"))
		_ = (Stream{}).Forward(r.Context(), w, body)
	})
	got, err := io.ReadAll(resp.Body)
	if err != nil || string(got) != frame {
		t.Errorf("engine error stream = %q, want %q, err = %v", got, frame, err)
	}
}

func TestForwardReportsTruncatedInput(t *testing.T) {
	result := make(chan error, 1)
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		body := io.NopCloser(strings.NewReader("data: incomplete"))
		result <- (Stream{}).Forward(r.Context(), w, body)
	})
	reader := bufio.NewReader(resp.Body)
	checkJSON(t, json.RawMessage(readData(t, reader)), `{"error":{"message":"The engine stopped before the reply was complete.","type":"server_error","param":null,"code":null}}`)
	if rest, err := io.ReadAll(reader); len(rest) != 0 || err != nil {
		t.Errorf("after error: %q, err = %v", rest, err)
	}
	if err := take(t, result); !errors.Is(err, io.ErrUnexpectedEOF) {
		t.Errorf("Forward error = %v, want %v", err, io.ErrUnexpectedEOF)
	}
}

func TestForwardDisconnectCancelsSilentEngine(t *testing.T) {
	exited := make(chan struct{})
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		http.NewResponseController(w).Flush()
		<-r.Context().Done()
		close(exited)
	}))
	defer engine.Close()
	defer engine.CloseClientConnections()
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		// Only closing the response body can propagate cancellation in this test.
		req, _ := http.NewRequestWithContext(context.Background(), http.MethodGet, engine.URL, nil)
		upstream, err := engine.Client().Do(req)
		if err != nil {
			t.Error(err)
			return
		}
		_ = (Stream{}).Forward(r.Context(), w, upstream.Body)
	})
	resp.Body.Close()
	take(t, exited)
}

type observedEngineBody struct {
	read     func([]byte) (int, error)
	closed   chan struct{}
	closes   atomic.Int32
	closeErr error
}

func (b *observedEngineBody) Read(p []byte) (int, error) {
	return b.read(p)
}

func (b *observedEngineBody) Close() error {
	if b.closes.Add(1) == 1 {
		close(b.closed)
	}
	return b.closeErr
}

func TestForwardWaitsForBlockedReadAfterClose(t *testing.T) {
	for _, tc := range []struct {
		name      string
		failWrite int32
		stop      func(context.CancelFunc, *manualClock)
		wantErr   error
	}{
		{"disconnect", 0, func(cancel context.CancelFunc, _ *manualClock) { cancel() }, context.Canceled},
		{"idle write", 1, func(_ context.CancelFunc, clock *manualClock) { clock.advance(idleInterval) }, errTransport},
	} {
		t.Run(tc.name, func(t *testing.T) {
			ctx, cancel := context.WithCancel(context.Background())
			defer cancel()
			clock := &manualClock{scheduled: make(chan time.Duration, 1)}
			s := Stream{clock: &streamClock{clock.now, clock.after}}
			w := &observedWriter{ResponseWriter: httptest.NewRecorder(), failWrite: tc.failWrite}
			reading := make(chan struct{})
			closed := make(chan struct{})
			cleanup := make(chan struct{})
			release := sync.OnceFunc(func() { close(cleanup) })
			defer release()
			errClose := errors.New("engine body close failed")
			body := &observedEngineBody{
				read: func([]byte) (int, error) {
					close(reading)
					<-closed
					<-cleanup
					return 0, io.ErrClosedPipe
				},
				closed:   closed,
				closeErr: errClose,
			}
			result := make(chan error, 1)
			go func() { result <- s.Forward(ctx, w, body) }()
			take(t, reading)
			take(t, clock.scheduled)
			tc.stop(cancel, clock)
			take(t, closed)
			select {
			case err := <-result:
				t.Fatalf("Forward returned before the engine read ended: %v", err)
			case <-time.After(cleanupCheckWindow):
			}
			release()
			if err := take(t, result); !errors.Is(err, tc.wantErr) || !errors.Is(err, errClose) {
				t.Fatalf("Forward error = %v, want %v and %v", err, tc.wantErr, errClose)
			}
			if got := body.closes.Load(); got != 1 {
				t.Errorf("Close called %d times, want 1", got)
			}
		})
	}
}

func TestForwardClosesBodyOnCompletionAndInitialFlushFailure(t *testing.T) {
	for _, tc := range []struct {
		name      string
		failFlush int32
		wantReads int32
	}{
		{"completion", 0, 1},
		{"initial flush", 1, 0},
	} {
		t.Run(tc.name, func(t *testing.T) {
			w := &observedWriter{ResponseWriter: httptest.NewRecorder(), failFlush: tc.failFlush}
			engine := strings.NewReader("data: [DONE]\n\n")
			var reads atomic.Int32
			errClose := errors.New("engine body close failed")
			body := &observedEngineBody{
				read: func(p []byte) (int, error) {
					reads.Add(1)
					return engine.Read(p)
				},
				closed:   make(chan struct{}),
				closeErr: errClose,
			}
			result := make(chan error, 1)
			go func() { result <- (Stream{}).Forward(context.Background(), w, body) }()
			if err := take(t, result); !errors.Is(err, errClose) || errors.Is(err, errTransport) != (tc.failFlush != 0) {
				t.Errorf("Forward error = %v, want close error and transport error only on flush failure", err)
			}
			if got := body.closes.Load(); got != 1 {
				t.Errorf("Close called %d times, want 1", got)
			}
			if got := reads.Load(); got != tc.wantReads {
				t.Errorf("Read called %d times, want %d", got, tc.wantReads)
			}
		})
	}
}

func TestForwardLargeEngineEvent(t *testing.T) {
	input := "data: " + `{"content":"` + strings.Repeat("t", 128<<10) + `"}` + "\n\ndata: [DONE]\n\n"
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		_ = (Stream{}).Forward(r.Context(), w, io.NopCloser(strings.NewReader(input)))
	})
	got, err := io.ReadAll(resp.Body)
	if err != nil || !bytes.Equal(got, []byte(input)) {
		t.Errorf("large event: received %d of %d bytes, err = %v", len(got), len(input), err)
	}
}
