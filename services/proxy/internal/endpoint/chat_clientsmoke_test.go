package endpoint

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/clientsmoke"
)

// The client smoke test depends on this exchange through the registered handler.
func TestClientSmokeEngineChecksTheToolResultBeforeItAnswers(t *testing.T) {
	engine := httptest.NewServer(clientsmoke.Script{Tool: "read", Arguments: `{"path":"color.txt"}`, Want: "smoke-1f2e"})
	t.Cleanup(engine.Close)
	server := newChatServer(t, ChatCompletions{ClientKey: func() string { return "client" }, EngineURL: engine.URL})
	task := `{"model":"toy","stream":true,"tools":[{"type":"function","function":{"name":"read"}}],"messages":[{"role":"user","content":"Read color.txt."}`
	call := `,{"role":"assistant","tool_calls":[{"id":"call_smoke","type":"function","function":{"name":"read","arguments":"{}"}}]}`

	_, first := postChat(t, server, "Bearer client", []byte(task+"]}"))
	if !strings.Contains(first, `"name":"read","arguments":"{\"path\":\"color.txt\"}"`) ||
		!strings.Contains(first, `"finish_reason":"tool_calls"`) {
		t.Fatalf("first reply = %s", first)
	}
	_, found := postChat(t, server, "Bearer client", []byte(task+call+`,{"role":"tool","tool_call_id":"call_smoke","content":"1: smoke-1f2e"}]}`))
	if !strings.Contains(found, "The value is smoke-1f2e.") {
		t.Fatalf("reply to the right tool result = %s", found)
	}
	_, missing := postChat(t, server, "Bearer client", []byte(task+call+`,{"role":"tool","tool_call_id":"call_smoke","content":"1: violet"}]}`))
	if !strings.Contains(missing, clientsmoke.Missing) {
		t.Fatalf("reply to a wrong tool result = %s", missing)
	}
}

// The chat handler probes GET /health of the engine when a session is busy.
func TestClientSmokeEngineAnswersTheHealthProbe(t *testing.T) {
	engine := httptest.NewServer(clientsmoke.Script{})
	t.Cleanup(engine.Close)

	reply, err := http.Get(engine.URL + "/health")
	if err != nil {
		t.Fatal(err)
	}
	defer reply.Body.Close()
	if reply.StatusCode != http.StatusOK {
		t.Fatalf("GET /health = %d, want 200", reply.StatusCode)
	}
}
