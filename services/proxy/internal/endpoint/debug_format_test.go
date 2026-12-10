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
	"github.com/santhosh-tekuri/jsonschema/v6"
)

const debugSchema = "../events/debug_format.schema.json"

func TestDebugFormatStageEvent(t *testing.T) {
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = w.Write([]byte(`{"choices":[]}`))
	}))
	defer engine.Close()
	server := newChatServer(t, ChatCompletions{ClientKey: func() string { return "test-client-key" }, EngineURL: engine.URL})
	sub := events.Default.Subscribe()
	defer events.Default.Unsubscribe(sub)

	resp, _ := postChat(t, server, "Bearer test-client-key", []byte(`{"messages":[{"role":"user","content":"private request text"}]}`))
	if resp.StatusCode != http.StatusOK {
		t.Fatal(resp.Status)
	}
	select {
	case event := <-sub:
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
		payload := value.(map[string]any)["payload"].(map[string]any)
		span := payload["span"].(map[string]any)
		if event.Stage != "engine" || span["parent_id"] != resp.Header.Get("X-Request-ID") {
			t.Fatalf("unexpected engine stage or parent: %+v", event)
		}
	case <-time.After(time.Second):
		t.Fatal("the endpoint did not publish the completed engine stage")
	}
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
