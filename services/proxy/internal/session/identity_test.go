package session

import (
	"encoding/json"
	"net/http"
	"path/filepath"
	"reflect"
	"slices"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

func textMessage(role, text string) openai.Message {
	encoded, _ := json.Marshal(text)
	return openai.Message{Role: role, Content: encoded}
}

func TestContentHashIgnoresTransportDetails(t *testing.T) {
	a := openai.Message{
		Role: "assistant", Content: json.RawMessage(`[{"type":"text","text":"Read"},{"type":"text","text":" it  ","cache_control":{"type":"ephemeral"}}]`),
		ToolCalls: []openai.ToolCall{{ID: "old", Function: openai.FunctionCall{
			Name: "read", Arguments: `{"nested":[{"y":2,"x":1}], "id":9007199254740993}`}}},
		ReasoningContent: "private", ToolCallID: "old",
	}
	b := textMessage("assistant", "Read it\n")
	b.ToolCalls = []openai.ToolCall{{ID: "new", Function: openai.FunctionCall{
		Name: "read", Arguments: `{"id":9007199254740993,"nested":[{"x":1,"y":2}]}`}}}
	before, err := json.Marshal(a)
	if err != nil {
		t.Fatal(err)
	}
	if contentHash(a) != contentHash(b) {
		t.Fatal("equivalent messages have different hashes")
	}
	after, err := json.Marshal(a)
	if err != nil || string(after) != string(before) {
		t.Fatalf("hash changed its input: %s, error %v", after, err)
	}
}

func TestContentHashDistinguishesMeaningfulChanges(t *testing.T) {
	base := textMessage("assistant", "run it")
	base.ToolCalls = []openai.ToolCall{
		{Function: openai.FunctionCall{Name: "read", Arguments: `{"n":9007199254740993}`}},
		{Function: openai.FunctionCall{Name: "list", Arguments: "{}"}},
	}
	for _, tc := range []struct {
		name string
		edit func(*openai.Message)
	}{
		{"role", func(m *openai.Message) { m.Role = "user" }},
		{"text", func(m *openai.Message) { m.Content = json.RawMessage(`" run it"`) }},
		{"name", func(m *openai.Message) { m.ToolCalls[0].Function.Name = "list" }},
		{"argument", func(m *openai.Message) { m.ToolCalls[0].Function.Arguments = `{"n":9007199254740992}` }},
		{"malformed arguments", func(m *openai.Message) { m.ToolCalls[0].Function.Arguments += " extra" }},
		{"call order", func(m *openai.Message) { slices.Reverse(m.ToolCalls) }},
	} {
		t.Run(tc.name, func(t *testing.T) {
			changed := base
			changed.ToolCalls = slices.Clone(base.ToolCalls)
			tc.edit(&changed)
			if contentHash(changed) == contentHash(base) {
				t.Fatalf("%s did not change the hash", tc.name)
			}
		})
	}
}

const openCodeHeader = "x-opencode-session-id"

func TestParentChildParentSelectsOnlyTheProfileHeader(t *testing.T) {
	store := NewStore(Options{DataDir: t.TempDir()})
	headers := make(http.Header)
	headers.Set("x-opencode-session", "shared")
	headers.Set("x-session-affinity", "parent")
	headers.Set("x-opencode-parent-session-id", "parent")
	for i, id := range []string{"parent", "child", "parent"} {
		messages := []openai.Message{textMessage("user", "shared task"), textMessage("assistant", id)}
		headers.Set(openCodeHeader, id)
		key := Identify(openCodeHeader, headers, messages)
		turn := beginAgent(t, store, key, messages)
		if i < 2 {
			if len(turn.Events) != 0 {
				t.Fatalf("%s imported events: %v", id, turn.Events)
			}
			turn.Record(Event{Kind: Repair, Repair: id})
		} else if len(turn.Events) != 1 || turn.Events[0].Repair != "parent" {
			t.Fatalf("parent recovered %v", turn.Events)
		}
		turn.Close()
		rows := readRecords[messageRecord](t, filepath.Join(store.root, key.String(), "messages"))
		if len(rows) != 2 || rows[1].ContentHash != contentHash(messages[1]) {
			t.Fatalf("%s selected the wrong message path: %v", id, rows)
		}
	}
}

func TestUnmatchedFingerprintStartsANewSession(t *testing.T) {
	store := NewStore(Options{DataDir: t.TempDir()})
	messages := []openai.Message{textMessage("system", "policy"), textMessage("user", "task one")}
	headers := make(http.Header)
	headers.Set("x-session-affinity", "shared")
	headers.Set("x-opencode-parent-session-id", "parent")
	headers.Set("x-opencode-session", "shared")
	key := Identify(openCodeHeader, headers, messages)
	first := beginAgent(t, store, key, messages)
	first.Record(Event{Kind: TurnStarted, Task: 1})
	first.Close()

	extension := append(slices.Clone(messages), textMessage("user", "task two"))
	if got := Identify("", nil, extension); got != key {
		t.Fatalf("the fallback key changed on extension: %s, want %s", got, key)
	}
	for i, changed := range []openai.Message{textMessage("system", "other"), textMessage("user", "different task")} {
		start := slices.Clone(messages)
		start[i] = changed
		newKey := Identify(openCodeHeader, headers, start)
		turn := beginAgent(t, store, newKey, start)
		if key == newKey || len(turn.Events) != 0 || !reflect.DeepEqual(turn.Messages, start) {
			t.Fatalf("new fingerprint selected the old session: key %s, events %v", newKey, turn.Events)
		}
		turn.Close()
	}
}
