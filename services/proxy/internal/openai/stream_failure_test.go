package openai

import (
	"bufio"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"sync"
	"testing"
	"time"
)

const cleanupCheckWindow = 50 * time.Millisecond

func TestPreflightCanReturnBadGateway(t *testing.T) {
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusServiceUnavailable)
	}))
	defer engine.Close()
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		upstream, err := engine.Client().Get(engine.URL)
		if err != nil {
			t.Error(err)
			return
		}
		if upstream.StatusCode != http.StatusOK {
			upstream.Body.Close()
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusBadGateway)
			_ = json.NewEncoder(w).Encode(ErrorResponse{Error: ErrorDetail{Message: upstream.Status, Type: "server_error"}})
			return
		}
		_ = (Stream{}).Forward(r.Context(), w, upstream.Body)
	})
	if resp.StatusCode != http.StatusBadGateway || resp.Header.Get("Content-Type") != "application/json" {
		t.Fatalf("preflight response: %s, headers %v", resp.Status, resp.Header)
	}
	body, err := io.ReadAll(resp.Body)
	if err != nil {
		t.Fatal(err)
	}
	checkJSON(t, json.RawMessage(body), `{"error":{"message":"503 Service Unavailable","type":"server_error","param":null,"code":null}}`)
}

func TestManagedEngineFailureEndsStream(t *testing.T) {
	fail := make(chan struct{})
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		_ = (Stream{}).WriteManaged(r.Context(), w, true, func(ctx context.Context, _ func(Progress) error) (SelectedReply, error) {
			select {
			case <-ctx.Done():
				return SelectedReply{}, ctx.Err()
			case <-fail:
				return SelectedReply{}, errors.New("engine stopped")
			}
		})
	})
	if resp.StatusCode != http.StatusOK {
		t.Fatalf("before failure: status %s", resp.Status)
	}
	close(fail)
	reader := bufio.NewReader(resp.Body)
	checkJSON(t, json.RawMessage(readData(t, reader)), `{"error":{"message":"engine stopped","type":"server_error","param":null,"code":null}}`)
	if rest, err := io.ReadAll(reader); len(rest) != 0 || err != nil {
		t.Errorf("after engine failure: %q, err = %v", rest, err)
	}
}

func TestTransportFailureStopsSilentProducer(t *testing.T) {
	for _, tc := range []struct {
		name      string
		failWrite int32
		failFlush int32
		flushes   int32
	}{
		{"idle write", 1, 0, 1},
		{"idle flush", 0, 2, 2},
	} {
		t.Run(tc.name, func(t *testing.T) {
			clock := &manualClock{scheduled: make(chan time.Duration, 1)}
			s := Stream{clock: &streamClock{clock.now, clock.after}}
			w := &observedWriter{ResponseWriter: httptest.NewRecorder(), failWrite: tc.failWrite, failFlush: tc.failFlush}
			canceled := make(chan struct{})
			cleanup := make(chan struct{})
			release := sync.OnceFunc(func() { close(cleanup) })
			defer release()
			result := make(chan error, 1)
			go func() {
				result <- s.WriteManaged(context.Background(), w, true, func(ctx context.Context, _ func(Progress) error) (SelectedReply, error) {
					<-ctx.Done()
					close(canceled)
					<-cleanup
					return SelectedReply{}, ctx.Err()
				})
			}()
			take(t, clock.scheduled)
			clock.advance(idleInterval)
			take(t, canceled)
			select {
			case err := <-result:
				t.Fatalf("WriteManaged returned before producer cleanup: %v", err)
			case <-time.After(cleanupCheckWindow):
			}
			release()
			if err := take(t, result); !errors.Is(err, errTransport) {
				t.Fatalf("writer error = %v, want %v", err, errTransport)
			}
			clock.advance(time.Minute)
			if w.writes.Load() != 1 || w.flushes.Load() != tc.flushes || len(clock.scheduled) != 0 {
				t.Errorf("after transport failure: writes %d, flushes %d, timers %d", w.writes.Load(), w.flushes.Load(), len(clock.scheduled))
			}
		})
	}
}

func TestManagedDisconnectDuringSilence(t *testing.T) {
	clock := &manualClock{scheduled: make(chan time.Duration, 1)}
	s := Stream{clock: &streamClock{clock.now, clock.after}}
	w := &observedWriter{}
	canceled := make(chan struct{})
	cleanup := make(chan struct{})
	release := sync.OnceFunc(func() { close(cleanup) })
	defer release()
	result := make(chan error, 1)
	resp := openTestStream(t, func(httpWriter http.ResponseWriter, r *http.Request) {
		w.ResponseWriter = httpWriter
		result <- s.WriteManaged(r.Context(), w, true, func(ctx context.Context, _ func(Progress) error) (SelectedReply, error) {
			<-ctx.Done()
			close(canceled)
			<-cleanup
			return SelectedReply{}, ctx.Err()
		})
	})
	take(t, clock.scheduled)
	resp.Body.Close()
	take(t, canceled)
	select {
	case err := <-result:
		t.Fatalf("WriteManaged returned before producer cleanup: %v", err)
	case <-time.After(cleanupCheckWindow):
	}
	release()
	if err := take(t, result); !errors.Is(err, context.Canceled) {
		t.Fatalf("disconnect error = %v", err)
	}
	clock.advance(time.Minute)
	if w.writes.Load() != 0 || w.flushes.Load() != 1 || len(clock.scheduled) != 0 {
		t.Errorf("after disconnect: writes %d, flushes %d, timers %d", w.writes.Load(), w.flushes.Load(), len(clock.scheduled))
	}
}

func TestManagedInitialFlushSkipsProducer(t *testing.T) {
	w := &observedWriter{ResponseWriter: httptest.NewRecorder(), failFlush: 1}
	started := make(chan struct{})
	result := make(chan error, 1)
	go func() {
		result <- (Stream{}).WriteManaged(context.Background(), w, true, func(context.Context, func(Progress) error) (SelectedReply, error) {
			close(started)
			return SelectedReply{}, nil
		})
	}()
	if err := take(t, result); !errors.Is(err, errTransport) {
		t.Fatalf("initial flush error = %v, want %v", err, errTransport)
	}
	select {
	case <-started:
		t.Fatal("initial flush failed but the producer started")
	case <-time.After(cleanupCheckWindow):
	}
}
