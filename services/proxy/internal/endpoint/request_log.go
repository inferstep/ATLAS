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
		reply := &statusWriter{ResponseWriter: w}
		started := time.Now()
		defer func() {
			attrs := []any{"method", r.Method, "path", path}
			switch {
			case reply.status != 0:
				attrs = append(attrs, "status", reply.status)
			case r.Context().Err() != nil: // The client left before the reply started, so it got no status.
				attrs = append(attrs, "outcome", "client_gone")
			default: // net/http sends 200 when a handler writes nothing.
				attrs = append(attrs, "status", http.StatusOK)
			}
			attrs = append(attrs, "duration_ms", time.Since(started).Milliseconds())
			if id := w.Header().Get("X-Request-ID"); id != "" {
				attrs = append(attrs, "request_id", id)
			}
			h.Logger.Info("client request", attrs...)
		}()
		next(reply, r)
	}
}

// statusWriter keeps the status of the reply. The status is 0 until the reply starts.
type statusWriter struct {
	http.ResponseWriter
	status int
}

func (w *statusWriter) WriteHeader(status int) {
	w.status = status
	w.ResponseWriter.WriteHeader(status)
}

func (w *statusWriter) Write(data []byte) (int, error) {
	w.startReply()
	return w.ResponseWriter.Write(data)
}

// FlushError lets http.ResponseController flush a streamed reply through this writer.
func (w *statusWriter) FlushError() error {
	w.startReply()
	return http.NewResponseController(w.ResponseWriter).Flush()
}

// startReply keeps the 200 that net/http sends when a write or a flush comes before WriteHeader.
func (w *statusWriter) startReply() {
	if w.status == 0 {
		w.status = http.StatusOK
	}
}
