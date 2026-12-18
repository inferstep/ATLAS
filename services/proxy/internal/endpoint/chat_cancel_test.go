package endpoint

import (
	"bytes"
	"context"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/itigges22/atlas-proxy/internal/session"
)

// The transport still reads the real engine connection. Hold its reader on the way out.
type heldReader struct {
	io.ReadCloser
	reading chan struct{}
	closed  chan struct{}
	release chan struct{}
	closes  atomic.Int32
	calls   atomic.Int32
}

func (held *heldReader) RoundTrip(req *http.Request) (*http.Response, error) {
	held.calls.Add(1)
	resp, err := http.DefaultTransport.RoundTrip(req)
	if err == nil && resp.Header.Get("Content-Type") == "text/event-stream" {
		held.ReadCloser = resp.Body
		resp.Body = held
	}
	return resp, err
}

func (b *heldReader) Read(p []byte) (int, error) {
	close(b.reading)
	n, err := b.ReadCloser.Read(p)
	<-b.release
	return n, err
}

func (b *heldReader) Close() error {
	err := b.ReadCloser.Close()
	if b.closes.Add(1) == 1 {
		close(b.closed)
	}
	return err
}

// The store selects on Done only after finding another owner for the key.
type observedWait struct {
	context.Context
	signal func()
}

func (c observedWait) Done() <-chan struct{} {
	c.signal()
	return c.Context.Done()
}

func await[T any](t *testing.T, ch <-chan T) T {
	t.Helper()
	select {
	case v := <-ch:
		return v
	case <-time.After(5 * time.Second):
		t.Fatal("timed out waiting for the request")
		var zero T
		return zero
	}
}

func sessionRequest(t *testing.T, server *httptest.Server, identity, body string) *http.Request {
	t.Helper()
	req, err := http.NewRequest(http.MethodPost, server.URL+chatPath, strings.NewReader(body))
	if err != nil {
		t.Fatal(err)
	}
	req.Header.Set("Test-Session", identity)
	req.Header.Set("Authorization", "Bearer client")
	return req
}

func TestDisconnectHoldsSessionThroughReaderCleanup(t *testing.T) {
	var log bytes.Buffer
	engineCanceled := make(chan struct{})
	var calls atomic.Int32
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		io.Copy(io.Discard, r.Body)
		if calls.Add(1) == 1 {
			w.Header().Set("Content-Type", "text/event-stream")
			if err := http.NewResponseController(w).Flush(); err != nil {
				return
			}
			<-r.Context().Done()
			close(engineCanceled)
			return
		}
		io.WriteString(w, `{"choices":[]}`)
	}))
	t.Cleanup(engine.Close)
	held := &heldReader{reading: make(chan struct{}), closed: make(chan struct{}), release: make(chan struct{})}
	release := sync.OnceFunc(func() { close(held.release) })
	mux := http.NewServeMux()
	h := ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL,
		Sessions: session.NewStore(session.Options{DataDir: t.TempDir()}), SessionHeader: "Test-Session",
		Logger:    slog.New(slog.NewJSONHandler(&log, nil)),
		Transport: held,
	}
	h.Register(mux)
	waiting := make(chan struct{})
	signal := sync.OnceFunc(func() { close(waiting) })
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Test-Wait") == "yes" {
			r = r.WithContext(observedWait{r.Context(), signal})
		}
		mux.ServeHTTP(w, r)
	}))
	t.Cleanup(server.Close)
	server.Client().Timeout = 5 * time.Second
	defer release()
	const agent = `"tools":[{"type":"function","function":{"name":"read"}}],"messages":[{"role":"user","content":"hello"}]`

	resp, err := server.Client().Do(sessionRequest(t, server, "same", `{"stream":true,`+agent+"}"))
	if err != nil {
		t.Fatal(err)
	}
	id := resp.Header.Get("X-Request-ID")
	defer resp.Body.Close()
	await(t, held.reading)
	resp.Body.Close()
	await(t, engineCanceled)
	await(t, held.closed)

	retry := sessionRequest(t, server, "same", "{"+agent+"}")
	retry.Header.Set("Test-Wait", "yes")
	type result struct {
		resp *http.Response
		err  error
	}
	next := make(chan result, 1)
	go func() {
		resp, err := server.Client().Do(retry)
		next <- result{resp, err}
	}()
	await(t, waiting)
	if n := held.calls.Load(); n != 1 {
		t.Fatalf("waiting retry entered the transport: %d calls", n)
	}
	for _, req := range []*http.Request{sessionRequest(t, server, "other", "{"+agent+"}"), sessionRequest(t, server, "same", `{"messages":[]}`)} {
		resp, err := server.Client().Do(req)
		checkCompleteBody(t, resp, err)
	}
	if n := calls.Load(); n != 3 {
		t.Fatalf("during cleanup got %d engine calls, want 3", n)
	}
	release()
	got := await(t, next)
	checkCompleteBody(t, got.resp, got.err)
	if held.closes.Load() != 1 || calls.Load() != 4 {
		t.Errorf("body closes %d, engine calls %d", held.closes.Load(), calls.Load())
	}
	server.Close() // Close waits for each handler. The first handler writes its last log line after it frees the session.
	if row := engineRecord(t, &log, id); row.Outcome != "client_gone" {
		t.Errorf("disconnect outcome = %q", row.Outcome)
	}
}

func checkCompleteBody(t *testing.T, resp *http.Response, err error) {
	t.Helper()
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	body, err := io.ReadAll(resp.Body)
	if err != nil || resp.StatusCode != 200 || string(body) != `{"choices":[]}` {
		t.Fatalf("complete response = %s %q, err %v", resp.Status, body, err)
	}
}
