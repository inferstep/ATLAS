// Tests for the endpoint client. httptest.NewServer stands in for the
// endpoint, so the tests use the real HTTP and SSE code.

package proxyclient

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"slices"
	"strings"
	"sync"
	"testing"
	"time"
)

// The demo's raw side is one direct request to the model, carrying only the
// user's message: no agent endpoint and no orchestration guidance. The body
// is JSON, and the request asks for an event stream.
func TestDemoRawSideUsesOneDirectModelRequest(t *testing.T) {
	var got rawChatRequest
	var gotPath, gotContentType, gotAccept string
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		gotPath = r.URL.Path
		gotContentType = r.Header.Get("Content-Type")
		gotAccept = r.Header.Get("Accept")
		if err := json.NewDecoder(r.Body).Decode(&got); err != nil {
			t.Errorf("decode request: %v", err)
		}
		w.Header().Set("Content-Type", "text/event-stream")
		fmt.Fprint(w, `data: {"choices":[{"delta":{"content":"answer"}}]}`+"\n\n")
		fmt.Fprint(w, "data: [DONE]\n\n")
	}))
	defer srv.Close()

	out := make(chan ChatEvent, 8)
	if err := SendRawChat(context.Background(), srv.URL, "configured-model", "build it", out); err != nil {
		t.Fatalf("SendRawChat: %v", err)
	}
	close(out)
	if gotPath != "/v1/chat/completions" {
		t.Errorf("path = %q, want the raw chat completions endpoint", gotPath)
	}
	if gotContentType != "application/json" {
		t.Errorf("Content-Type = %q, want application/json", gotContentType)
	}
	if gotAccept != "text/event-stream" {
		t.Errorf("Accept = %q, want text/event-stream", gotAccept)
	}
	if !got.Stream || got.Model != "configured-model" {
		t.Errorf("request = %#v, want a stream from the configured model", got)
	}
	if len(got.Messages) != 1 || got.Messages[0]["content"] != "build it" {
		t.Errorf("messages = %#v, want only the user's message", got.Messages)
	}
	var types []string
	for event := range out {
		types = append(types, event.Type)
	}
	if strings.Join(types, ",") != "llm_call_start,llm_first_token,llm_token,llm_call_end,text" {
		t.Errorf("events = %v", types)
	}
}

// The event stream keeps only whole envelopes: comments, other lines (also one
// that holds JSON), frames that are not JSON, [DONE], and frames without a type or an id are passed
// over, and a frame larger than the scanner's default buffer still arrives.
func TestParseSSEKeepsOnlyWholeEnvelopes(t *testing.T) {
	big := strings.Repeat("x", 100*1024)
	stream := strings.Join([]string{
		": connected",
		"event: stage",
		`{"type":"stage_start","event_id":"raw"}`,
		"data: not json",
		`data: {"type":"","event_id":"e0"}`,
		`data: {"type":"stage_start"}`,
		`data:  {"type":"stage_start","event_id":"e1"} `,
		"data: [DONE]",
		`data: {"type":"stage_end","event_id":"e2","stage":"` + big + `"}`,
	}, "\n")
	out := make(chan Envelope, 8)
	if err := parseSSE(context.Background(), strings.NewReader(stream), out); err != nil {
		t.Fatalf("parseSSE: %v", err)
	}
	close(out)
	var ids []string
	for ev := range out {
		ids = append(ids, ev.EventID)
	}
	if !slices.Equal(ids, []string{"e1", "e2"}) {
		t.Errorf("event ids = %q, want [e1 e2]", ids)
	}
}

// The TUI uses three routes of the endpoint, and each request carries the
// client key of the endpoint from ATLAS_API_KEY.
func TestEveryRequestCarriesTheClientKey(t *testing.T) {
	t.Setenv("ATLAS_API_KEY", "client-key")

	var mu sync.Mutex
	seen := map[string]string{}
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		seen[r.URL.Path] = r.Header.Get("Authorization")
		mu.Unlock()
		if r.Header.Get("Authorization") != "Bearer client-key" {
			http.Error(w, "unauthorized", http.StatusUnauthorized)
			return
		}
		switch r.URL.Path {
		case "/v1/chat/completions", "/events":
			w.Header().Set("Content-Type", "text/event-stream")
			fmt.Fprint(w, "data: [DONE]\n\n")
		case "/v1/models":
			w.Header().Set("Content-Type", "application/json")
			fmt.Fprint(w, `{"data":[{"id":"m"}]}`)
		}
	}))
	defer srv.Close()

	if err := SendRawChat(context.Background(), srv.URL, "m", "hi", make(chan ChatEvent, 16)); err != nil {
		t.Errorf("raw chat: %v", err)
	}
	if got := FirstModelID(srv.URL); got != "m" {
		t.Errorf("FirstModelID = %q, want m", got)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancel()
	_ = streamEvents(ctx, srv.URL+"/events", make(chan Envelope, 4), make(chan string, 4))

	mu.Lock()
	defer mu.Unlock()
	if len(seen) != 3 {
		t.Errorf("requests went to %v, want only the three routes", seen)
	}
	for _, path := range []string{"/v1/chat/completions", "/v1/models", "/events"} {
		if got := seen[path]; got != "Bearer client-key" {
			t.Errorf("%s sent %q", path, got)
		}
	}
}

// A stage record from the 4.0 endpoint succeeds only with outcome acquired or
// complete. An older stage_end without record_type reads its boolean success.
func TestStageSucceeded(t *testing.T) {
	for _, tc := range []struct {
		name    string
		payload map[string]interface{}
		want    bool
	}{
		{"session wait acquired", map[string]interface{}{"record_type": "stage", "outcome": "acquired"}, true},
		{"engine complete", map[string]interface{}{"record_type": "stage", "outcome": "complete"}, true},
		{"request complete", map[string]interface{}{"record_type": "request", "outcome": "complete"}, true},
		{"client gone", map[string]interface{}{"record_type": "stage", "outcome": "client_gone"}, false},
		{"engine unavailable", map[string]interface{}{"record_type": "stage", "outcome": "engine_unavailable"}, false},
		{"engine rejected", map[string]interface{}{"record_type": "stage", "outcome": "engine_rejected"}, false},
		{"engine error", map[string]interface{}{"record_type": "stage", "outcome": "engine_error"}, false},
		{"unknown outcome", map[string]interface{}{"record_type": "stage", "outcome": "finished"}, false},
		{"missing outcome", map[string]interface{}{"record_type": "stage"}, false},
		{"outcome not a string", map[string]interface{}{"record_type": "stage", "outcome": true}, false},
		{"record ignores a legacy success flag", map[string]interface{}{"record_type": "stage", "outcome": "engine_error", "success": true}, false},
		{"unknown record type", map[string]interface{}{"record_type": "gate", "outcome": "complete"}, false},
		{"legacy success true", map[string]interface{}{"success": true}, true},
		{"legacy success false", map[string]interface{}{"success": false}, false},
		{"legacy success with an outcome", map[string]interface{}{"success": true, "outcome": "used"}, true},
		{"legacy success missing", map[string]interface{}{}, false},
		{"legacy success not a boolean", map[string]interface{}{"success": "true"}, false},
		{"no payload", nil, false},
	} {
		t.Run(tc.name, func(t *testing.T) {
			ev := Envelope{Type: EvtStageEnd, Payload: tc.payload}
			if got := ev.StageSucceeded(); got != tc.want {
				t.Errorf("StageSucceeded() = %v, want %v", got, tc.want)
			}
		})
	}
}
