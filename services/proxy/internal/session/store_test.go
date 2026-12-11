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
	// A later write on the same store clears the failure. The failed turn keeps its own status.
	turn.Close()
	again := beginAgent(t, store, key, messages)
	again.Record(Event{Kind: TurnFinished})
	if again.Status != "" || store.Status() != "" {
		t.Fatalf("after recovery: turn status %q, store status %q", again.Status, store.Status())
	}
	if turn.Status != StoreOff {
		t.Fatalf("failed turn status changed to %q", turn.Status)
	}
	events := readRecords[Event](t, filepath.Join(store.root, key.String(), "events"))
	if len(events) != 1 || events[0].Kind != TurnFinished {
		t.Fatalf("recovered events = %v", events)
	}
	if bytes.Contains(logs.Bytes(), []byte("secret code")) {
		t.Fatal("the store wrote request content to the log")
	}
}

func TestSavedWritesFromAnotherTurnClearTheStoreFailure(t *testing.T) {
	store := NewStore(Options{DataDir: t.TempDir()})
	eventMessages := []openai.Message{textMessage("user", "event request")}
	replyMessages := []openai.Message{textMessage("user", "reply request")}
	savedMessages := []openai.Message{textMessage("user", "saved request")}
	eventKey := Identify("", nil, eventMessages)
	replyKey := Identify("", nil, replyMessages)
	savedKey := Identify("", nil, savedMessages)
	eventTurn := beginAgent(t, store, eventKey, eventMessages)
	replyTurn := beginAgent(t, store, replyKey, replyMessages)
	savedTurn := beginAgent(t, store, savedKey, savedMessages)
	answer := textMessage("assistant", "answer")

	if err := os.Remove(filepath.Join(store.root, eventKey.String(), "events")); err != nil {
		t.Fatal(err)
	}
	eventTurn.Record(Event{Kind: TurnFinished})
	if store.Status() != StoreOff {
		t.Fatalf("store status after a failed event write = %q", store.Status())
	}
	savedTurn.Record(Event{Kind: TurnFinished})
	if store.Status() != "" {
		t.Fatalf("store status after a saved event = %q", store.Status())
	}

	if err := os.Remove(filepath.Join(store.root, replyKey.String(), "messages")); err != nil {
		t.Fatal(err)
	}
	if replyTurn.RecordReply(answer) == nil {
		t.Fatal("a reply write into a removed file did not fail")
	}
	if store.Status() != StoreOff {
		t.Fatalf("store status after a failed reply write = %q", store.Status())
	}
	if err := savedTurn.RecordReply(answer); err != nil {
		t.Fatal(err)
	}
	if store.Status() != "" || savedTurn.Status != "" {
		t.Fatalf("after a saved reply: store status %q, turn status %q", store.Status(), savedTurn.Status)
	}
	if eventTurn.Status != StoreOff || replyTurn.Status != StoreOff {
		t.Fatalf("failed turns changed status: %q and %q", eventTurn.Status, replyTurn.Status)
	}
}

// makeDir creates path with exactly mode, whatever the umask of the account is.
func makeDir(t *testing.T, path string, mode fs.FileMode) {
	t.Helper()
	if err := os.Mkdir(path, mode); err != nil {
		t.Fatal(err)
	}
	if err := os.Chmod(path, mode); err != nil {
		t.Fatal(err)
	}
}

func TestUnsafeFolderAtStartupLeavesStorageOn(t *testing.T) {
	var logs bytes.Buffer
	writer := log.Writer()
	log.SetOutput(&logs)
	t.Cleanup(func() { log.SetOutput(writer) })
	dataDir := t.TempDir()
	root := filepath.Join(dataDir, "sessions")
	makeDir(t, root, 0o700)
	unsafeName := Key{1}.String()
	makeDir(t, filepath.Join(root, unsafeName), 0o755)
	expired := filepath.Join(root, Key{2}.String())
	makeDir(t, expired, 0o700)
	old := time.Now().Add(-15 * 24 * time.Hour)
	if err := os.Chtimes(expired, old, old); err != nil {
		t.Fatal(err)
	}

	store := NewStore(Options{DataDir: dataDir})
	if status := store.Status(); status != "" {
		t.Fatalf("an unsafe folder set status %q at startup", status)
	}
	if _, err := os.Stat(expired); !errors.Is(err, fs.ErrNotExist) {
		t.Fatalf("startup cleanup kept an expired folder after the unsafe one: %v", err)
	}
	if _, err := os.Stat(filepath.Join(root, unsafeName)); err != nil {
		t.Fatalf("startup cleanup changed the unsafe folder: %v", err)
	}
	if logs.Len() == 0 {
		t.Fatal("the incomplete cleanup was not reported")
	}
	if bytes.Contains(logs.Bytes(), []byte(unsafeName)) || bytes.Contains(logs.Bytes(), []byte(root)) {
		t.Fatalf("the cleanup warning names a session folder or path: %q", logs.String())
	}
	messages := []openai.Message{textMessage("user", "later prompt")}
	key := Identify("", nil, messages)
	turn := beginAgent(t, store, key, messages)
	turn.Record(Event{Kind: TurnFinished})
	turn.Close()
	if turn.Status != "" || store.Status() != "" {
		t.Fatalf("later write: turn status %q, store status %q", turn.Status, store.Status())
	}
	events := readRecords[Event](t, filepath.Join(root, key.String(), "events"))
	if len(events) != 1 || events[0].Kind != TurnFinished {
		t.Fatalf("saved events = %v", events)
	}
}

func TestUnsafeRootReportsStoreOffAndKeepsItsContents(t *testing.T) {
	dataDir := t.TempDir()
	root := filepath.Join(dataDir, "sessions")
	makeDir(t, root, 0o755)
	expired := filepath.Join(root, Key{1}.String())
	makeDir(t, expired, 0o700)
	old := time.Now().Add(-15 * 24 * time.Hour)
	if err := os.Chtimes(expired, old, old); err != nil {
		t.Fatal(err)
	}

	store := NewStore(Options{DataDir: dataDir})
	if status := store.Status(); status != StoreOff {
		t.Fatalf("unsafe root status = %q, want %q", status, StoreOff)
	}
	if _, err := os.Stat(expired); err != nil {
		t.Fatalf("unsafe root lost an expired folder: %v", err)
	}
}

// A request that waits for its session saves its own turn while a Turn holds the session.
// The Turn then saves its own turn, and the record holds both lines whole.
func TestSaveWaitingRequestWhileATurnHoldsTheSession(t *testing.T) {
	store := NewStore(Options{DataDir: t.TempDir()})
	messages := []openai.Message{textMessage("user", "read main.go")}
	key := Identify("", nil, messages)
	turn := beginAgent(t, store, key, messages)

	store.SaveWaitingRequest(key, SavedRequest{ID: "waiting", TaskID: "task-1", Outcome: "engine_unavailable"}, TurnFailed)
	turn.SaveRequest(SavedRequest{ID: "holder", TaskID: "task-1", Outcome: "complete"}, TurnNotVerified)

	lines := readRecords[turnRecord](t, filepath.Join(store.root, key.String(), recordFile))
	if len(lines) != 2 || lines[0].TurnID != "waiting" || lines[0].Summary.Outcome != TurnFailed ||
		lines[1].TurnID != "holder" || lines[1].Summary.Outcome != TurnNotVerified {
		t.Fatalf("record lines %+v, want the waiting request, then the holder", lines)
	}
}
