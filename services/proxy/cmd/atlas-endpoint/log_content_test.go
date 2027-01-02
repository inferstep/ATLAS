package main

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync/atomic"
	"syscall"
	"testing"
)

// The marked text is in the prompt, a tool result, the arguments of a tool call and each answer of the engine.
func TestTheLogHoldsNoTextOfTheUserOrTheModel(t *testing.T) {
	const marked = "MARKED-7f3a"
	const request = `{"model":"test-model","stream":%t,"messages":[
		{"role":"user","content":"Read note.txt. MARKED-7f3a"},
		{"role":"assistant","content":null,"tool_calls":[{"id":"call_1","type":"function","function":{"name":"read","arguments":"{\"path\":\"MARKED-7f3a\"}"}}]},
		{"role":"tool","tool_call_id":"call_1","content":"1: MARKED-7f3a"}],
		"tools":[{"type":"function","function":{"name":"read","parameters":{"type":"object","properties":{"path":{"type":"string"}},"required":["path"]}}}]}`
	const textChunk = `data: {"choices":[{"index":0,"delta":{"role":"assistant","content":"The text is MARKED-7f3a."}}]}` + "\n\n"
	const textEnd = `data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}` + "\n\ndata: [DONE]\n\n"
	const complete = `{"choices":[{"index":0,"message":{"role":"assistant","content":"The text is MARKED-7f3a."},"finish_reason":"stop"}]}`
	const callStart = `data: {"choices":[{"index":0,"delta":{"role":"assistant","tool_calls":[{"index":0,"id":"call_2","type":"function",` +
		`"function":{"name":"read","arguments":`
	const callEnd = `}}]}}]}` + "\n\n" + `data: {"choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}` + "\n\ndata: [DONE]\n\n"

	for _, tc := range []struct {
		name   string
		stream bool
		answer func(w http.ResponseWriter, generation int32)
		want   string // A part of the log that shows that the case took place.
	}{
		{"a good stream", true, func(w http.ResponseWriter, _ int32) { io.WriteString(w, textChunk+textEnd) }, "status=200"},
		{"a reply without a stream", false, func(w http.ResponseWriter, _ int32) {
			w.Header().Set("Content-Type", "application/json")
			io.WriteString(w, complete)
		}, "status=200"},
		{"an engine error", true, func(w http.ResponseWriter, _ int32) {
			w.WriteHeader(http.StatusInternalServerError)
			io.WriteString(w, `{"error":{"code":500,"message":"cannot read MARKED-7f3a"}}`)
		}, "outcome=engine_rejected"},
		{"a cut stream", true, func(w http.ResponseWriter, _ int32) {
			io.WriteString(w, textChunk)
			w.(http.Flusher).Flush()
			panic(http.ErrAbortHandler)
		}, "engine reply failed"},
		{"a repaired call", true, func(w http.ResponseWriter, generation int32) {
			arguments := `"{\"path\":\"MARKED-7f3a\"}"`
			if generation == 1 {
				arguments = `"{\"path\":\"MARKED-7f3a\""` // The last brace is missing.
			}
			io.WriteString(w, callStart+arguments+callEnd)
		}, "repairs=1 outcome=complete"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			ordinary, _ := newFakeEngine(t)
			var generations atomic.Int32
			engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				if r.URL.Path != "/v1/chat/completions" {
					ordinary.Config.Handler.ServeHTTP(w, r)
					return
				}
				w.Header().Set("Content-Type", "text/event-stream")
				tc.answer(w, generations.Add(1))
			}))
			defer engine.Close()
			endpoint := startEndpoint(t, engine.URL)

			send(t, http.MethodPost, endpoint.url+"/v1/chat/completions", firstKey, json.RawMessage(fmt.Sprintf(request, tc.stream)))
			// The log is complete only after the command stops.
			_ = endpoint.cmd.Process.Signal(syscall.SIGTERM)
			_ = endpoint.cmd.Wait()

			log := endpoint.output()
			if !strings.Contains(log, "client request") || !strings.Contains(log, tc.want) {
				t.Errorf("the log has no request line or no %q:\n%s", tc.want, log)
			}
			if strings.Contains(log, marked) {
				t.Errorf("the log holds the marked text:\n%s", log)
			}
		})
	}
}
