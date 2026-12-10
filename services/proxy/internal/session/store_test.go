package session

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"reflect"
	"testing"
	"time"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

func beginAgent(t *testing.T, store *Store, key Key, messages []openai.Message) *Turn {
	t.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	turn, err := store.Begin(ctx, AgentTurn, key, messages)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(turn.Close)
	return turn
}

func readRecords[T any](t *testing.T, path string) []T {
	t.Helper()
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	var records []T
	for line := range bytes.Lines(data) {
		var record T
		if err := json.Unmarshal(line, &record); err != nil {
			t.Fatal(err)
		}
		records = append(records, record)
	}
	return records
}

func capture(t *testing.T, name string) *openai.Request {
	t.Helper()
	body, err := os.ReadFile(filepath.Join("../../../../tests/conformance/opencode/2.2.7-two-tasks", name))
	if err != nil {
		t.Fatal(err)
	}
	request, err := openai.DecodeRequest(body)
	if err != nil {
		t.Fatal(err)
	}
	return request
}

func TestExtensionAppendsOnlyNewMessagesAcrossTwoTypedTasks(t *testing.T) {
	options := Options{DataDir: t.TempDir()}
	headers := make(http.Header)
	headers.Set(openCodeHeader, "one-conversation")
	var previous []messageRecord
	for _, name := range []string{"01.json", "02.json", "03.json", "04.json"} {
		request := capture(t, name)
		key := Identify(openCodeHeader, headers, request.Messages)
		store := NewStore(options)
		turn := beginAgent(t, store, key, request.Messages)
		turn.Close()
		rows := readRecords[messageRecord](t, filepath.Join(store.root, key.String(), "messages"))
		if len(rows) != len(request.Messages) || len(rows) <= len(previous) {
			t.Fatalf("%s stored %d messages, want %d after %d", name, len(rows), len(request.Messages), len(previous))
		}
		if len(previous) != 0 && !reflect.DeepEqual(rows[:len(previous)], previous) {
			t.Fatalf("%s rewrote the common prefix", name)
		}
		parent := ""
		for i, row := range rows {
			if row.Parent != parent || row.ContentHash != contentHash(request.Messages[i]) || row.ContentHash != contentHash(row.Message) || row.Hash == "" {
				t.Fatalf("%s message %d has the wrong hash or parent", name, i)
			}
			parent = row.Hash
		}
		previous = rows
	}
}

func TestReopenPreservesTurnBoundariesRepairsTimeAndUsage(t *testing.T) {
	options := Options{DataDir: t.TempDir()}
	messages := []openai.Message{textMessage("user", "first task")}
	key := Identify("", nil, messages)
	at := time.Date(2026, 1, 1, 10, 0, 0, 0, time.UTC)
	events := []Event{
		{Kind: TurnStarted, Task: 1, Turn: 1, Request: 1, At: at},
		{Kind: Repair, Task: 1, Turn: 1, Request: 1, Repair: "missing argument", At: at.Add(time.Second)},
		{Kind: TurnFinished, Task: 1, Turn: 1, Request: 2, Usage: &openai.Usage{PromptTokens: 12, CompletionTokens: 3, TotalTokens: 15}, At: at.Add(5 * time.Second)},
	}
	store := NewStore(options)
	first := beginAgent(t, store, key, messages)
	first.Record(events[0])
	first.Record(events[1])
	first.Close()
	messages = append(messages, textMessage("tool", "result"))
	second := beginAgent(t, store, key, messages)
	second.Record(events[2])
	second.Close()

	reopened := beginAgent(t, NewStore(options), key, messages)
	rows := readRecords[messageRecord](t, filepath.Join(store.root, key.String(), "messages"))
	events[0].Head, events[1].Head, events[2].Head = rows[0].Hash, rows[0].Hash, rows[1].Hash
	if !reflect.DeepEqual(reopened.Events, events) {
		t.Fatalf("reopened events = %+v, want %+v", reopened.Events, events)
	}
}

func TestInterruptedAppendKeepsEarlierRecordsAndCannotFinishATurn(t *testing.T) {
	options := Options{DataDir: t.TempDir()}
	messages := []openai.Message{textMessage("user", "task")}
	key := Identify("", nil, messages)
	store := NewStore(options)
	turn := beginAgent(t, store, key, messages)
	turn.Record(Event{Kind: TurnStarted, Turn: 1})
	turn.Close()
	dir := filepath.Join(store.root, key.String())
	for name, tail := range map[string]string{"messages": `{"hash":"unfinished"`, "events": `{"kind":"turn_finished"}`} {
		file, err := os.OpenFile(filepath.Join(dir, name), os.O_APPEND|os.O_WRONLY, 0)
		if err != nil {
			t.Fatal(err)
		}
		if _, err := file.WriteString(tail); err != nil {
			t.Fatal(err)
		}
		if err := file.Close(); err != nil {
			t.Fatal(err)
		}
	}
	messages = append(messages, textMessage("assistant", "answer"))
	reopened := beginAgent(t, NewStore(options), key, messages)
	reopened.Record(Event{Kind: Repair, Turn: 1, Repair: "missing argument"})
	events := readRecords[Event](t, filepath.Join(dir, "events"))
	if len(events) != 2 || events[0].Kind != TurnStarted || events[1].Kind != Repair {
		t.Fatalf("recovered events = %+v", events)
	}
	rows := readRecords[messageRecord](t, filepath.Join(dir, "messages"))
	if len(rows) != 2 || rows[1].Parent != rows[0].Hash || rows[0].ContentHash != contentHash(messages[0]) {
		t.Fatalf("recovered message chain = %+v", rows)
	}
}

func TestHeaderCannotSelectAPathAndRecordsArePrivate(t *testing.T) {
	store := NewStore(Options{DataDir: t.TempDir()})
	headers := make(http.Header)
	headers.Set(openCodeHeader, "../../outside")
	key := Identify(openCodeHeader, headers, nil)
	turn := beginAgent(t, store, key, []openai.Message{textMessage("user", "private prompt")})
	turn.Close()
	dir := filepath.Join(store.root, key.String())
	if !filepath.IsLocal(key.String()) || filepath.Dir(dir) != store.root {
		t.Fatalf("header selected a path outside the store: %s", dir)
	}
	for name, mode := range map[string]fs.FileMode{store.root: 0o700, dir: 0o700, filepath.Join(dir, "messages"): 0o600, filepath.Join(dir, "events"): 0o600} {
		info, err := os.Stat(name)
		if err != nil || info.Mode().Perm() != mode {
			t.Fatalf("want mode %o for %s, got %v, error %v", mode, name, info, err)
		}
	}
}

func TestDisabledStoreCreatesNoFiles(t *testing.T) {
	dir := t.TempDir()
	store := NewStore(Options{DataDir: dir, Disabled: true})
	messages := []openai.Message{textMessage("user", "work")}
	turn := beginAgent(t, store, Identify("", nil, messages), messages)
	turn.Record(Event{Kind: TurnFinished})
	turn.Close()
	if turn.Status != StoreOff || !reflect.DeepEqual(turn.Messages, messages) {
		t.Fatalf("disabled turn = %+v", turn)
	}
	if _, err := os.Stat(filepath.Join(dir, "sessions")); !errors.Is(err, fs.ErrNotExist) {
		t.Fatalf("disabled store directory check = %v", err)
	}
}

func TestUnwritableDirectoryStartsFromTheTranscript(t *testing.T) {
	dataDir := t.TempDir()
	if err := os.WriteFile(filepath.Join(dataDir, "sessions"), []byte("existing file"), 0o600); err != nil {
		t.Fatal(err)
	}
	store := NewStore(Options{DataDir: dataDir})
	messages := []openai.Message{textMessage("user", "work")}
	turn := beginAgent(t, store, Identify("", nil, messages), messages)
	if turn.Status != StoreOff || store.Status() != StoreOff || !reflect.DeepEqual(turn.Messages, messages) {
		t.Fatalf("unwritable store: turn status %q, store status %q, messages %v", turn.Status, store.Status(), turn.Messages)
	}
}

func TestWriteFailureKeepsTheTranscriptAndReportsStoreOff(t *testing.T) {
	var logs bytes.Buffer
	writer := log.Writer()
	log.SetOutput(&logs)
	t.Cleanup(func() { log.SetOutput(writer) })
	store := NewStore(Options{DataDir: t.TempDir()})
	messages := []openai.Message{textMessage("user", "secret code")}
	key := Identify("", nil, messages)
	turn := beginAgent(t, store, key, messages)
	if err := os.Remove(filepath.Join(store.root, key.String(), "events")); err != nil {
		t.Fatal(err)
	}
	turn.Record(Event{Kind: TurnFinished})
	if turn.Status != StoreOff || store.Status() != StoreOff || len(turn.Events) != 0 {
		t.Fatalf("failed event status = %q, diagnostics = %q, events = %v", turn.Status, store.Status(), turn.Events)
	}
	if !reflect.DeepEqual(turn.Messages, messages) {
		t.Fatalf("lost transcript on write failure: %v", turn.Messages)
	}
	if bytes.Contains(logs.Bytes(), []byte("secret code")) {
		t.Fatal("the store wrote request content to the log")
	}
}
