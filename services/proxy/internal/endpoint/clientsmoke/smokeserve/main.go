// Run the registered chat handler on loopback with the scripted engine of the client smoke test.
// scripts/client_smoke.py starts it and reads the base URL from its first line of output.
package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"os/signal"
	"path/filepath"
	"sync"
	"syscall"

	"github.com/itigges22/atlas-proxy/internal/endpoint"
	"github.com/itigges22/atlas-proxy/internal/endpoint/clientsmoke"
	"github.com/itigges22/atlas-proxy/internal/session"
)

func main() {
	key := os.Getenv("CLIENT_SMOKE_KEY") //nolint:forbidigo // The smoke test passes its key in the environment. The key is not a proxy setting.
	if len(os.Args) != 5 || key == "" {
		fmt.Fprintln(os.Stderr, "usage: CLIENT_SMOKE_KEY=<key> serve TOOL ARGUMENTS WANT RECORD_DIR")
		os.Exit(2)
	}
	record := recorder{dir: os.Args[4]}
	script := clientsmoke.Script{Tool: os.Args[1], Arguments: os.Args[2], Want: os.Args[3]}
	engine := httptest.NewServer(record.bodies(script))
	defer engine.Close()
	mux := http.NewServeMux()
	h := endpoint.ChatCompletions{
		ClientKey: func() string { return key }, EngineURL: engine.URL,
		Sessions: session.NewStore(session.Options{Disabled: true}),
	}
	h.Register(mux)
	server := httptest.NewServer(record.statuses(mux))
	defer server.Close()
	fmt.Println(server.URL + "/v1")
	stop := make(chan os.Signal, 1)
	signal.Notify(stop, os.Interrupt, syscall.SIGTERM)
	<-stop
}

// The recorder keeps each POST body that reaches the engine, and the status of each endpoint reply.
type recorder struct {
	dir     string
	mu      sync.Mutex
	engined int
}

func (rec *recorder) bodies(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			next.ServeHTTP(w, r)
			return
		}
		body, _ := io.ReadAll(r.Body) // The script reports an unreadable body itself.
		rec.mu.Lock()
		rec.engined++
		name := filepath.Join(rec.dir, fmt.Sprintf("%02d.json", rec.engined))
		rec.mu.Unlock()
		if err := os.WriteFile(name, body, 0o600); err != nil {
			fmt.Fprintln(os.Stderr, err)
		}
		r.Body = io.NopCloser(bytes.NewReader(body))
		next.ServeHTTP(w, r)
	})
}

func (rec *recorder) statuses(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		seen := &statusWriter{ResponseWriter: w, status: http.StatusOK}
		next.ServeHTTP(seen, r)
		line, _ := json.Marshal(map[string]any{"method": r.Method, "path": r.URL.Path, "status": seen.status})
		rec.mu.Lock()
		defer rec.mu.Unlock()
		file, err := os.OpenFile(filepath.Join(rec.dir, "statuses.jsonl"), os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o600)
		if err == nil {
			_, err = fmt.Fprintf(file, "%s\n", line)
			err = errors.Join(err, file.Close())
		}
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
		}
	})
}

type statusWriter struct {
	http.ResponseWriter
	status      int
	wroteHeader bool
}

func (w *statusWriter) WriteHeader(status int) {
	if !w.wroteHeader {
		w.status, w.wroteHeader = status, true
	}
	w.ResponseWriter.WriteHeader(status)
}

// Unwrap lets the stream writer flush through this wrapper.
func (w *statusWriter) Unwrap() http.ResponseWriter { return w.ResponseWriter }
