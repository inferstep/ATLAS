// Tests for the typed event Broker + envelope shape.

package events

import (
	"bufio"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/itigges22/atlas-proxy/internal/wire"
)

func TestNewEventIDFormat(t *testing.T) {
	id := wire.NewEventID()
	if !strings.HasPrefix(id, "evt_") {
		t.Fatalf("event id missing 'evt_' prefix: %q", id)
	}
	if len(id) != len("evt_")+8 {
		t.Fatalf("event id wrong length: %q (len=%d)", id, len(id))
	}
}

func TestNewEventIDsAreUnique(t *testing.T) {
	seen := map[string]struct{}{}
	for i := 0; i < 1000; i++ {
		id := wire.NewEventID()
		if _, dup := seen[id]; dup {
			t.Fatalf("duplicate event id at iteration %d: %q", i, id)
		}
		seen[id] = struct{}{}
	}
}

func TestNewEnvelopeFieldsAreSet(t *testing.T) {
	ev := wire.NewEnvelope(wire.EvtStageStart, "phase2", map[string]interface{}{"detail": "x"})
	if ev.Type != wire.EvtStageStart {
		t.Fatalf("type = %q, want %q", ev.Type, wire.EvtStageStart)
	}
	if ev.Stage != "phase2" {
		t.Fatalf("stage = %q, want phase2", ev.Stage)
	}
	if ev.Payload["detail"] != "x" {
		t.Fatalf("payload not set: %+v", ev.Payload)
	}
	if ev.EventID == "" {
		t.Fatal("event id empty")
	}
	if ev.Timestamp <= 0 {
		t.Fatalf("timestamp = %v, want > 0", ev.Timestamp)
	}
}

func TestEnvelopeJSONShapeMatchesPythonSchema(t *testing.T) {
	// The Python consumer (atlas/events.py) requires these fields
	// in this exact spelling. Schema mismatch here breaks the consumer
	// silently — pin the field names.
	ev := wire.NewEnvelope(wire.EvtStageEnd, "phase2", map[string]interface{}{
		"success": true,
	})
	ev.DurationMS = 4523

	raw, err := json.Marshal(ev)
	if err != nil {
		t.Fatalf("marshal: %v", err)
	}
	var roundtrip map[string]interface{}
	if err := json.Unmarshal(raw, &roundtrip); err != nil {
		t.Fatalf("unmarshal: %v", err)
	}
	for _, key := range []string{"event_id", "timestamp", "type", "stage",
		"payload", "duration_ms"} {
		if _, ok := roundtrip[key]; !ok {
			t.Errorf("missing required field %q in JSON: %s", key, raw)
		}
	}
	if roundtrip["type"] != "stage_end" {
		t.Errorf("type field misspelled: %v", roundtrip["type"])
	}
}

func TestEnvelopeOmitsEmptyOptionalFields(t *testing.T) {
	// When duration_ms isn't set, it should be omitted from the JSON
	// (mirrors Python `to_dict()` behavior).
	ev := wire.NewEnvelope(wire.EvtStageStart, "phase2", nil)
	raw, _ := json.Marshal(ev)
	var rt map[string]interface{}
	_ = json.Unmarshal(raw, &rt)
	if _, has := rt["duration_ms"]; has {
		t.Errorf("duration_ms should be omitted when zero, got %v", rt["duration_ms"])
	}
}

// ---------------------------------------------------------------------------
// Broker
// ---------------------------------------------------------------------------

func TestBrokerFanOutToMultipleSubscribers(t *testing.T) {
	b := NewBroker()
	subs := []chan wire.Envelope{b.Subscribe(), b.Subscribe(), b.Subscribe()}
	defer func() {
		for _, ch := range subs {
			b.Unsubscribe(ch)
		}
	}()

	b.Emit(wire.NewEnvelope(wire.EvtMetric, "lens", nil))

	for i, ch := range subs {
		select {
		case ev := <-ch:
			if ev.Type != wire.EvtMetric || ev.Stage != "lens" {
				t.Errorf("subscriber %d: got %q/%q, want %q/lens", i, ev.Type, ev.Stage, wire.EvtMetric)
			}
		case <-time.After(time.Second):
			t.Errorf("subscriber %d didn't receive event", i)
		}
	}
}

// No call here fails the test: a panic or a hang is the failure.
func TestBrokerUnsubscribeStopsDelivery(t *testing.T) {
	b := NewBroker()
	ch := b.Subscribe()
	b.Unsubscribe(ch)

	// After unsubscribe, the channel is closed. Emitting must not
	// panic by trying to send on a closed channel.
	b.Emit(wire.NewEnvelope(wire.EvtMetric, "x", nil))

	// And the channel must drain to closed (not block).
	for range ch {
		// Each value is dropped: only the close ends the loop.
	}
}

func TestBrokerSlowConsumerDoesntBlockProducer(t *testing.T) {
	b := NewBroker()
	slow := b.Subscribe() // never reads
	defer b.Unsubscribe(slow)

	// Emit more events than the buffer can hold. Producer must not block.
	done := make(chan struct{})
	go func() {
		for i := 0; i < subscriberBuffer*4; i++ {
			b.Emit(wire.NewEnvelope(wire.EvtMetric, "x", nil))
		}
		close(done)
	}()
	select {
	case <-done:
		// Drain slow consumer to verify it got at least the buffered events.
		count := 0
	loop:
		for {
			select {
			case <-slow:
				count++
			default:
				break loop
			}
		}
		if count == 0 {
			t.Error("slow consumer got nothing — drop logic too aggressive")
		}
	case <-time.After(2 * time.Second):
		t.Fatal("producer blocked on slow consumer")
	}
}

// No call here fails the test: the race detector (go test -race) is the
// check. Without it, only a crash under concurrent load fails it.
func TestBrokerConcurrentSubscribeUnsubscribeIsRaceFree(t *testing.T) {
	b := NewBroker()
	var wg sync.WaitGroup
	for i := 0; i < 50; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			ch := b.Subscribe()
			b.Emit(wire.NewEnvelope(wire.EvtMetric, "x", nil))
			b.Unsubscribe(ch)
		}()
	}
	wg.Wait()
}

// ---------------------------------------------------------------------------
// /events handler — integration test
// ---------------------------------------------------------------------------

// handleEvents is Serve as an http.HandlerFunc.
func handleEvents(w http.ResponseWriter, r *http.Request) { Serve(w, r) }

// handleEvents must flush its headers at once. A client whose timeout is
// shorter than the 15s heartbeat would otherwise see no response.
func TestHandleEventsSendsHeadersImmediately(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(handleEvents))
	defer srv.Close()

	client := &http.Client{Timeout: 2 * time.Second}
	resp, err := client.Get(srv.URL)
	if err != nil {
		t.Fatalf("GET /events failed: %v", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		t.Fatalf("status = %d, want 200", resp.StatusCode)
	}
	if ct := resp.Header.Get("Content-Type"); ct != "text/event-stream" {
		t.Errorf("Content-Type = %q, want text/event-stream", ct)
	}
}

func TestHandleEventsEmitsConnectedSentinelWithinOneSecond(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(handleEvents))
	defer srv.Close()

	resp, err := http.Get(srv.URL)
	if err != nil {
		t.Fatalf("GET: %v", err)
	}
	defer resp.Body.Close()

	// Read the first chunk on a goroutine so we can time-bound it.
	got := make(chan string, 1)
	go func() {
		r := bufio.NewReader(resp.Body)
		line, _ := r.ReadString('\n')
		got <- strings.TrimRight(line, "\r\n")
	}()

	select {
	case line := <-got:
		if !strings.Contains(line, "connected") {
			t.Errorf("first line = %q, want containing 'connected'", line)
		}
	case <-time.After(time.Second):
		t.Fatal("no body byte arrived within 1s — handler is likely buffering its first write")
	}
}

func TestHandleEventsStreamsEmittedEnvelopeToConnectedClient(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(handleEvents))
	defer srv.Close()

	resp, err := http.Get(srv.URL)
	if err != nil {
		t.Fatalf("GET: %v", err)
	}
	defer resp.Body.Close()

	r := bufio.NewReader(resp.Body)
	// Drain the `: connected` sentinel + its blank line.
	_, _ = r.ReadString('\n')
	_, _ = r.ReadString('\n')

	// Now Emit something. The handler is mid-loop on r.Context, so it
	// should receive on its Broker channel and write the data: line.
	go func() {
		// Tiny delay so the handler's select loop is parked.
		time.Sleep(50 * time.Millisecond)
		// An envelope that does not marshal is skipped, and the stream goes
		// on: the next one is the first data line the client reads.
		Emit(wire.NewEnvelope(wire.EvtMetric, "lens", map[string]interface{}{"value": func() {}}))
		Emit(wire.NewEnvelope(wire.EvtMetric, "lens", map[string]interface{}{
			"name": "gx_score", "value": 0.83,
		}))
	}()

	got := make(chan string, 1)
	go func() {
		got <- firstDataLine(r)
	}()

	select {
	case line := <-got:
		if line == "" {
			t.Fatal("stream closed before data: line arrived")
		}
		var ev wire.Envelope
		if err := json.Unmarshal([]byte(line), &ev); err != nil {
			t.Fatalf("data line not valid envelope JSON: %v\n%s", err, line)
		}
		if ev.Type != wire.EvtMetric || ev.Stage != "lens" {
			t.Errorf("got %+v", ev)
		}
		if ev.Payload["name"] != "gx_score" {
			t.Errorf("payload missing or wrong: %+v", ev.Payload)
		}
	case <-time.After(2 * time.Second):
		t.Fatal("emitted envelope didn't reach connected client within 2s")
	}
}

func firstDataLine(r *bufio.Reader) string {
	for {
		line, err := r.ReadString('\n')
		if err != nil {
			return ""
		}
		if strings.HasPrefix(line, "data:") {
			return strings.TrimSpace(strings.TrimPrefix(line, "data:"))
		}
	}
}

// writeFailsAfterFirst stands in for a client that took the connected line
// and is gone after it: every later write fails.
type writeFailsAfterFirst struct {
	header http.Header
	writes int
}

func (w *writeFailsAfterFirst) Header() http.Header { return w.header }
func (w *writeFailsAfterFirst) WriteHeader(int)     {}
func (w *writeFailsAfterFirst) Flush()              {}
func (w *writeFailsAfterFirst) Write(b []byte) (int, error) {
	w.writes++
	if w.writes > 1 {
		return 0, errors.New("client gone")
	}
	return len(b), nil
}

// A write that fails ends the stream, though the request's context is still open.
func TestHandleEventsReturnsWhenAWriteFails(t *testing.T) {
	w := &writeFailsAfterFirst{header: http.Header{}}
	req := httptest.NewRequest(http.MethodGet, "/events", nil)
	done := make(chan struct{})
	go func() {
		handleEvents(w, req)
		close(done)
	}()

	time.Sleep(50 * time.Millisecond)
	Emit(wire.NewEnvelope(wire.EvtMetric, "lens", map[string]interface{}{"name": "unread"}))

	select {
	case <-done:
	case <-time.After(2 * time.Second):
		t.Fatal("handleEvents went on after a write failed")
	}
}

// --- Draining the infrastructure event stream --------------------------------
//
// The TUI keeps /events connected for the life of the session, so a shutdown
// that waits for subscribers to disconnect on their own waits forever.
// handleEvents returns when its channel closes, so draining closes every
// registered channel once, under the lock that owns the registry.

func TestBrokerDrainClosesEverySubscriberOnce(t *testing.T) {
	b := NewBroker()
	var chans []chan wire.Envelope
	for i := 0; i < 4; i++ {
		chans = append(chans, b.Subscribe())
	}
	b.Drain()
	for i, ch := range chans {
		if _, open := <-ch; open {
			t.Errorf("subscriber %d was not closed by drain", i)
		}
	}
	// The handler's deferred unsubscribe must not double-close.
	for _, ch := range chans {
		b.Unsubscribe(ch)
	}
	// A new subscriber is refused once draining has begun.
	if b.Subscribe() != nil {
		t.Error("a subscriber was accepted after draining began")
	}
}

// Concurrent subscribe/unsubscribe/drain must not panic or double-close.
// No call here fails the test: the race detector (go test -race) and a
// panic are the check.
func TestBrokerDrainIsRaceSafe(t *testing.T) {
	b := NewBroker()
	var wg sync.WaitGroup
	for i := 0; i < 16; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			ch := b.Subscribe()
			if ch == nil {
				return // refused after drain: correct
			}
			b.Emit(wire.Envelope{Type: "x"})
			b.Unsubscribe(ch)
		}()
	}
	wg.Add(1)
	go func() { defer wg.Done(); b.Drain() }()
	wg.Wait()
	// Emitting after drain is a no-op, never a send on a closed channel.
	b.Emit(wire.Envelope{Type: "after"})
}

// A live handler returns promptly when the Broker drains, and the event
// schema is untouched.
func TestHandleEventsReturnsOnDrain(t *testing.T) {
	prev := Default
	Default = NewBroker()
	defer func() { Default = prev }()

	srv := httptest.NewServer(http.HandlerFunc(handleEvents))
	defer srv.Close()
	resp, err := http.Get(srv.URL)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	buf := make([]byte, 64)
	if _, err := resp.Body.Read(buf); err != nil { // ": connected"
		t.Fatalf("no opening chunk: %v", err)
	}
	done := make(chan struct{})
	go func() {
		io.ReadAll(resp.Body)
		close(done)
	}()
	Default.Drain()
	select {
	case <-done:
	case <-time.After(5 * time.Second):
		t.Fatal("the handler did not return when the Broker drained")
	}
}
