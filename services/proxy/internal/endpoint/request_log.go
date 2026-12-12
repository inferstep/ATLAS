package endpoint

import (
	"net/http"
	"time"
)

// logged writes one "client request" line when next ends, also when next aborts the connection.
// path is the path of the route, so the line takes no text from the URL of the client.
// `atlas serve` shows these lines. They hold no header, no query and no message text.
func (h ChatCompletions) logged(path string, next http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		reply := &statusWriter{ResponseWriter: w, status: http.StatusOK} // net/http sends 200 when a handler sets no status.
		started := time.Now()
		defer func() {
			attrs := []any{"method", r.Method, "path", path, "status", reply.status,
				"duration_ms", time.Since(started).Milliseconds()}
			if id := w.Header().Get("X-Request-ID"); id != "" {
				attrs = append(attrs, "request_id", id)
			}
			h.Logger.Info("client request", attrs...)
		}()
		next(reply, r)
	}
}

// statusWriter keeps the status of the reply.
type statusWriter struct {
	http.ResponseWriter
	status int
}

func (w *statusWriter) WriteHeader(status int) {
	w.status = status
	w.ResponseWriter.WriteHeader(status)
}

// Unwrap lets http.ResponseController flush a streamed reply through this writer.
func (w *statusWriter) Unwrap() http.ResponseWriter { return w.ResponseWriter }
