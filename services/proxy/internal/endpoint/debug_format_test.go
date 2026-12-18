package endpoint

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/itigges22/atlas-proxy/internal/events"
	"github.com/itigges22/atlas-proxy/internal/wire"
	"github.com/santhosh-tekuri/jsonschema/v6"
)

const debugSchema = "../events/debug_format.schema.json"

// The endpoint publishes one engine stage_end for each request. The terminal
// reads these events: when ATLAS_STAGE_EVENTS_OUT names a file, this test
// writes the events there, one JSON line each, for the terminal's contract
// test (clients/tui/internal/app/events_contract_test.go).
func TestDebugFormatStageEvent(t *testing.T) {
	sub := events.Default.Subscribe()
	defer events.Default.Unsubscribe(sub)
	var serialized []byte
	for _, tc := range []struct {
		engineStatus int
		wantOutcome  string
	}{
		{http.StatusOK, "complete"},
		{http.StatusBadRequest, "engine_rejected"},
	} {
		event, requestID := engineStageEvent(t, sub, tc.engineStatus)
		raw, payload := checkedSavedEvent(t, event)
		span := payload["span"].(map[string]any)
		if event.Type != wire.EvtStageEnd || event.Stage != "engine" || span["parent_id"] != requestID {
			t.Fatalf("unexpected engine stage or parent: %+v", event)
		}
		if payload["outcome"] != tc.wantOutcome {
			t.Fatalf("outcome %v, want %s", payload["outcome"], tc.wantOutcome)
		}
		serialized = append(append(serialized, raw...), '\n')
	}
	if out := os.Getenv("ATLAS_STAGE_EVENTS_OUT"); out != "" {
		if err := os.WriteFile(out, serialized, 0o600); err != nil {
			t.Fatal(err)
		}
	}
}

// engineStageEvent sends one chat request through the real handler to a test
// engine that answers with engineStatus. It returns the event that the
// handler published on sub and the request ID that the client received.
func engineStageEvent(t *testing.T, sub chan wire.Envelope, engineStatus int) (wire.Envelope, string) {
	t.Helper()
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(engineStatus)
		_, _ = w.Write([]byte(`{"choices":[]}`))
	}))
	defer engine.Close()
	server := newChatServer(t, ChatCompletions{ClientKey: func() string { return "test-client-key" }, EngineURL: engine.URL})

	resp, _ := postChat(t, server, "Bearer test-client-key", []byte(`{"messages":[{"role":"user","content":"private request text"}]}`))
	if resp.StatusCode != engineStatus {
		t.Fatalf("the engine answered %d, the client got %s", engineStatus, resp.Status)
	}
	select {
	case event := <-sub:
		return event, resp.Header.Get("X-Request-ID")
	case <-time.After(time.Second):
		t.Fatal("the endpoint did not publish the engine stage")
		return wire.Envelope{}, ""
	}
}

// checkedSavedEvent serializes event, checks that it holds no private request
// data and is a valid saved event of the debug format, and returns the JSON
// and the decoded payload.
func checkedSavedEvent(t *testing.T, event wire.Envelope) ([]byte, map[string]any) {
	t.Helper()
	raw, err := json.Marshal(event)
	if err != nil {
		t.Fatal(err)
	}
	if bytes.Contains(raw, []byte("private request text")) || bytes.Contains(raw, []byte("test-client-key")) {
		t.Fatal("the event contains private request data")
	}
	value, err := jsonschema.UnmarshalJSON(bytes.NewReader(raw))
	if err != nil {
		t.Fatal(err)
	}
	schema := jsonschema.NewCompiler().MustCompile(debugSchema + "#/$defs/savedEvent")
	if err := schema.Validate(value); err != nil {
		t.Fatal(err)
	}
	return raw, value.(map[string]any)["payload"].(map[string]any)
}

// Read the same example that the Python reader uses, with exactly one object on one line.
func savedTurn(t *testing.T) map[string]any {
	t.Helper()
	raw, err := os.ReadFile("../../../../tests/contracts/api/fixtures/debug-turn.jsonl")
	if err != nil {
		t.Fatal(err)
	}
	line, terminated := bytes.CutSuffix(raw, []byte("\n"))
	if !terminated || bytes.ContainsRune(line, '\n') {
		t.Fatal("expected one newline-terminated turn")
	}
	var turn map[string]any
	if err := json.Unmarshal(line, &turn); err != nil {
		t.Fatal(err)
	}
	return turn
}

// The record reader tests use this session of three turns.
func TestDebugFormatSavedSession(t *testing.T) {
	schema := jsonschema.NewCompiler().MustCompile(debugSchema + "#/$defs/turn")
	raw, err := os.ReadFile("../../../../tests/contracts/api/fixtures/debug-session.jsonl")
	if err != nil {
		t.Fatal(err)
	}
	lines := bytes.Split(bytes.TrimSuffix(raw, []byte("\n")), []byte("\n"))
	if len(lines) != 3 {
		t.Fatalf("expected 3 turns, got %d", len(lines))
	}
	for number, line := range lines {
		var turn any
		if err := json.Unmarshal(line, &turn); err != nil {
			t.Fatalf("line %d: %v", number+1, err)
		}
		if err := schema.Validate(turn); err != nil {
			t.Fatalf("line %d: %v", number+1, err)
		}
	}
}

func TestDebugFormatSavedTurnAndVersion(t *testing.T) {
	schema := jsonschema.NewCompiler().MustCompile(debugSchema)
	turn := savedTurn(t)
	if err := schema.Validate(turn); err != nil {
		t.Fatal(err)
	}

	server := newChatServer(t, ChatCompletions{})
	resp, err := server.Client().Get(server.URL + "/version")
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	var version map[string]any
	if err := json.NewDecoder(resp.Body).Decode(&version); err != nil {
		t.Fatal(err)
	}
	if resp.StatusCode != http.StatusOK || version["format_version"] != turn["format_version"] {
		t.Fatalf("GET /version: %s, %v; turn requires %v", resp.Status, version, turn["format_version"])
	}
	turn["debug"] = map[string]any{"request_file": "requests.jsonl"}
	if err := schema.Validate(turn); err != nil {
		t.Fatal(err)
	}
}

func TestDebugFormatRejectsMalformedRecords(t *testing.T) {
	schema := jsonschema.NewCompiler().MustCompile(debugSchema + "#/$defs/turn")
	for _, tc := range []struct {
		name, field string
		change      func(map[string]any)
	}{
		{"missing session", "session_id", func(turn map[string]any) { delete(turn, "session_id") }},
		{"unknown version", "format_version", func(turn map[string]any) { turn["format_version"] = 99 }},
		{"wrong time type", "ended_at", func(turn map[string]any) { turn["span"].(map[string]any)["ended_at"] = "later" }},
		{"inline request", "messages", func(turn map[string]any) { turn["messages"] = []any{} }},
		{"credential in saved event", "Authorization", func(turn map[string]any) {
			event := turn["events"].([]any)[0].(map[string]any)
			event["payload"].(map[string]any)["Authorization"] = "private"
		}},
	} {
		t.Run(tc.name, func(t *testing.T) {
			turn := savedTurn(t)
			tc.change(turn)
			err := schema.Validate(turn)
			if err == nil || !strings.Contains(err.Error(), tc.field) {
				t.Fatalf("expected a format error naming %q, got %v", tc.field, err)
			}
		})
	}
}

// A saved request event may carry first_token_ms and reused_prompt_tokens, each a count. A stage event may not.
func TestDebugFormatRequestMeasures(t *testing.T) {
	schema := jsonschema.NewCompiler().MustCompile(debugSchema + "#/$defs/turn")
	if err := schema.Validate(savedTurn(t)); err != nil {
		t.Fatalf("a turn without the measures: %v", err)
	}
	for _, tc := range []struct {
		recordType string
		value      float64
		valid      bool
	}{
		{"request", 4069, true},
		{"request", -1, false},
		{"stage", 4069, false},
	} {
		for _, field := range []string{"first_token_ms", "reused_prompt_tokens"} {
			turn := savedTurn(t)
			for _, event := range turn["events"].([]any) {
				payload := event.(map[string]any)["payload"].(map[string]any)
				if payload["record_type"] == tc.recordType {
					payload[field] = tc.value
				}
			}
			if err := schema.Validate(turn); (err == nil) != tc.valid {
				t.Errorf("%s event with %s %v: error %v, want valid %t", tc.recordType, field, tc.value, err, tc.valid)
			}
		}
	}
}
