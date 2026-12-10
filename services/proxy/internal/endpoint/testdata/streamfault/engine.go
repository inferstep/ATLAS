// Package streamfault supplies the same two engine failures to tests and real clients.
package streamfault

import (
	"io"
	"net/http"
)

const Partial = "data: " + `{"id":"chatcmpl-fixture","object":"chat.completion.chunk","created":1,"model":"test-model","choices":[{"index":0,"delta":{"role":"assistant","content":"Visible partial."},"finish_reason":null}]}` + "\n\n"
const EngineError = "data: " + `{"error":{"message":"Fixture engine stopped.","type":"server_error","param":null,"code":null}}` + "\n\n"

func Engine(fault string) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		_, _ = io.Copy(io.Discard, r.Body)
		w.Header().Set("Content-Type", "text/event-stream")
		_, _ = io.WriteString(w, Partial)
		if err := http.NewResponseController(w).Flush(); err != nil {
			return
		}
		if fault == "error" {
			_, _ = io.WriteString(w, EngineError)
			return
		}
		_, _ = io.WriteString(w, `data: {"choices":[`)
	}
}
