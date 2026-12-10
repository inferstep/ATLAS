package openai

import (
	"bufio"
	"context"
	"errors"
	"fmt"
	"net/http"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

// Only advance fires alarms. scheduled lets the test wait for the writer to
// arm its next alarm before moving time again.
type manualClock struct {
	mu        sync.Mutex
	current   time.Time
	deadline  time.Time
	alarm     chan time.Time
	scheduled chan time.Duration
}

func (c *manualClock) now() time.Time {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.current
}

func (c *manualClock) after(d time.Duration) <-chan time.Time {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.deadline = c.current.Add(d)
	c.alarm = make(chan time.Time, 1)
	c.scheduled <- d
	return c.alarm
}

func (c *manualClock) advance(d time.Duration) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.current = c.current.Add(d)
	if c.alarm != nil && !c.current.Before(c.deadline) {
		c.alarm <- c.current
		c.alarm = nil
	}
}

func take[T any](t *testing.T, ch <-chan T) T {
	t.Helper()
	select {
	case value := <-ch:
		return value
	case <-time.After(5 * time.Second):
		t.Fatal("timed out waiting for the stream")
		var zero T
		return zero
	}
}

var errTransport = errors.New("client connection failed")

type observedWriter struct {
	http.ResponseWriter
	writes    atomic.Int32
	flushes   atomic.Int32
	failWrite int32
	failFlush int32
}

func (w *observedWriter) Write(data []byte) (int, error) {
	if w.writes.Add(1) == w.failWrite {
		return 0, errTransport
	}
	return w.ResponseWriter.Write(data)
}

func (w *observedWriter) FlushError() error {
	if w.flushes.Add(1) == w.failFlush {
		return errTransport
	}
	return http.NewResponseController(w.ResponseWriter).Flush()
}

// The writer accepts the next report after it finishes processing the previous one.
func openProgressStream(t *testing.T, s Stream, thinking bool, observed *observedWriter) (*bufio.Reader, func(Progress)) {
	t.Helper()
	reports := make(chan func(Progress) error, 1)
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		observed.ResponseWriter = w
		_ = s.WriteManaged(r.Context(), observed, thinking, func(ctx context.Context, report func(Progress) error) (SelectedReply, error) {
			reports <- report
			<-ctx.Done()
			return SelectedReply{}, ctx.Err()
		})
	})
	report := take(t, reports)
	return bufio.NewReader(resp.Body), func(p Progress) {
		t.Helper()
		if err := report(p); err != nil {
			t.Fatal(err)
		}
	}
}

func TestManagedIdleTracksSilence(t *testing.T) {
	clock := &manualClock{scheduled: make(chan time.Duration, 1)}
	s := Stream{clock: &streamClock{clock.now, clock.after}}
	observed := &observedWriter{}
	reader, report := openProgressStream(t, s, true, observed)
	if delay := take(t, clock.scheduled); delay != 15*time.Second {
		t.Fatalf("initial timer = %v", delay)
	}
	clock.advance(15*time.Second - time.Nanosecond)
	if got := observed.writes.Load(); got != 0 {
		t.Fatalf("%d writes before 15 seconds", got)
	}
	clock.advance(time.Nanosecond)
	checkJSON(t, readChunk(t, reader).Choices, `[{"index":0,"delta":{"reasoning_content":"\nATLAS: waiting for engine, 15 s\n"},"finish_reason":null}]`)
	if delay := take(t, clock.scheduled); delay != 15*time.Second {
		t.Fatalf("second timer = %v", delay)
	}
	clock.advance(15 * time.Second)
	checkJSON(t, readChunk(t, reader).Choices, `[{"index":0,"delta":{"reasoning_content":"\nATLAS: waiting for engine, 30 s\n"},"finish_reason":null}]`)
	take(t, clock.scheduled)

	// Tokens arrive every ten seconds. Old alarms must move to the new deadline.
	clock.advance(10 * time.Second)
	report(Progress{"draft", 2, "a"})
	report(Progress{Stage: "draft", Candidate: 2})
	checkJSON(t, readChunk(t, reader).Choices, `[{"index":0,"delta":{"reasoning_content":"\nATLAS: draft (candidate 2)\n"},"finish_reason":null}]`)
	checkJSON(t, readChunk(t, reader).Choices, `[{"index":0,"delta":{"reasoning_content":"a"},"finish_reason":null}]`)
	for range 3 {
		clock.advance(5 * time.Second)
		if delay := take(t, clock.scheduled); delay != 10*time.Second {
			t.Fatalf("remaining silence interval = %v", delay)
		}
		clock.advance(5 * time.Second)
		report(Progress{"draft", 2, "b"})
		report(Progress{Stage: "draft", Candidate: 2})
		checkJSON(t, readChunk(t, reader).Choices, `[{"index":0,"delta":{"reasoning_content":"b"},"finish_reason":null}]`)
	}
	clock.advance(5 * time.Second)
	take(t, clock.scheduled)
	clock.advance(10 * time.Second)
	checkJSON(t, readChunk(t, reader).Choices, `[{"index":0,"delta":{"reasoning_content":"\nATLAS: draft (candidate 2), 15 s\n"},"finish_reason":null}]`)
}

func TestPrivateProgressKeepsIdleUpdates(t *testing.T) {
	for _, tc := range []struct {
		name      string
		thinking  bool
		reasoning string
	}{
		{"thinking off hides reasoning", false, "private"},
		{"thinking on while drafting", true, ""},
	} {
		t.Run(tc.name, func(t *testing.T) {
			clock := &manualClock{scheduled: make(chan time.Duration, 1)}
			s := Stream{clock: &streamClock{clock.now, clock.after}}
			reader, report := openProgressStream(t, s, tc.thinking, &observedWriter{})
			take(t, clock.scheduled)
			draft := Progress{Stage: "draft", Candidate: 1, Reasoning: tc.reasoning}
			report(Progress{Stage: "draft", Candidate: 1})
			report(draft) // The stage line has now flushed at time zero.
			checkJSON(t, readChunk(t, reader).Choices, `[{"index":0,"delta":{"reasoning_content":"\nATLAS: draft (candidate 1)\n"},"finish_reason":null}]`)

			for seconds := 15; seconds <= 180; seconds += 15 {
				for range 3 {
					clock.advance(5 * time.Second)
					report(draft)
				}
				take(t, clock.scheduled)
				want := fmt.Sprintf(`[{"index":0,"delta":{"reasoning_content":"\nATLAS: draft (candidate 1), %d s\n"},"finish_reason":null}]`, seconds)
				checkJSON(t, readChunk(t, reader).Choices, want)
			}
		})
	}
}
