package session

import (
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"slices"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

func readCall(id, arguments string) openai.ToolCall {
	return openai.ToolCall{ID: id, Function: openai.FunctionCall{Name: "read", Arguments: arguments}}
}

func toolResult(id, text string) openai.Message {
	result := textMessage("tool", text)
	result.ToolCallID = id
	return result
}

// Each line represents one fact supplied by the caller's transcript reader.
func lineFacts(_ openai.FunctionCall, result openai.Message) []string {
	var content string
	if err := json.Unmarshal(result.Content, &content); err != nil {
		return nil
	}
	return strings.Split(content, "\n")
}

func TestEditedBranchSelectsOnlyItsFacts(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), ResultFacts: lineFacts}
	shared := []openai.Message{textMessage("user", "work"),
		{Role: "assistant", ToolCalls: []openai.ToolCall{readCall("1", `{"path":"shared"}`)}}, toolResult("1", "shared fact")}
	branches := []string{"left", "right"}
	var requests []openai.Request
	for _, side := range branches {
		messages := append(slices.Clone(shared), textMessage("user", side),
			openai.Message{Role: "assistant", ToolCalls: []openai.ToolCall{readCall("2", `{"path":"file"}`)}}, toolResult("2", side+" fact"))
		request := openai.Request{Messages: messages}
		turn := reopenRequest(t, opts, request)
		turn.Close()
		requests = append(requests, request)
	}
	for i, request := range requests {
		stored := reopenRequest(t, opts, request)
		want := []Fact{{1, 0, "shared fact", FromRequest}, {4, 0, branches[i] + " fact", FromRequest}}
		if !reflect.DeepEqual(stored.Facts, want) {
			t.Fatalf("%s facts = %+v", branches[i], stored.Facts)
		}
		stored.Close()

		// Remove the branch's result to require a lookup on that same branch.
		request.Messages = append(slices.Clone(request.Messages[:5]), textMessage("user", "continue"))
		trimmed := reopenRequest(t, opts, request)
		want[1].Source = FromStore
		if !reflect.DeepEqual(trimmed.Facts, want) {
			t.Fatalf("%s recovered %+v", branches[i], trimmed.Facts)
		}
		trimmed.Close()
	}
}

func TestShortenedAndOmittedResultsRecoverOnlyMissingFacts(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), ResultFacts: lineFacts}
	request := openai.Request{Messages: []openai.Message{textMessage("user", "work"),
		{Role: "assistant", ToolCalls: []openai.ToolCall{
			readCall("old-A", `{"path":"a","n":1}`), readCall("old-B", `{"path":"b"}`),
		}}, toolResult("old-B", "B hidden\nB visible"), toolResult("old-A", "A hidden"), textMessage("user", "continue"),
	}}
	first := reopenRequest(t, opts, request)
	first.Record(Event{Kind: Repair, Repair: "original path"})
	first.Close()

	request.Messages = []openai.Message{request.Messages[0], {Role: "assistant", ToolCalls: []openai.ToolCall{
		readCall("new-A", `{ "n": 1, "path": "a" }`), readCall("new-B", `{"path":"b"}`),
	}}, toolResult("new-B", "B visible"), request.Messages[4]}
	original, err := json.Marshal(request.Messages)
	if err != nil {
		t.Fatal(err)
	}
	want := []Fact{{1, 1, "B visible", FromRequest}, {1, 1, "B hidden", "from the store"}, {1, 0, "A hidden", "from the store"}}
	for range 2 {
		trimmed := reopenRequest(t, opts, request)
		serialized, err := json.Marshal(trimmed.Messages)
		if err != nil || string(serialized) != string(original) {
			t.Fatalf("incoming messages changed: %s, %v", serialized, err)
		}
		if !reflect.DeepEqual(trimmed.Facts, want) || trimmed.RepairCount != 1 {
			t.Fatalf("trimmed facts = %+v, repairs on original path = %d", trimmed.Facts, trimmed.RepairCount)
		}
		trimmed.Close()
	}
	key := Identify("", nil, request.Messages)
	rows := readRecords[messageRecord](t, filepath.Join(opts.DataDir, "sessions", key.String(), "messages"))
	if len(rows) != 5 {
		t.Fatalf("shortened transcript added a branch: got %d rows", len(rows))
	}
}

func TestShorterFinalResultStartsNewPath(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), ResultFacts: lineFacts}
	user := textMessage("user", "work")
	longRequest := openai.Request{Messages: []openai.Message{user,
		{Role: "assistant", ToolCalls: []openai.ToolCall{readCall("old", `{}`)}}, toolResult("old", "FAIL a\nFAIL b")}}
	key := Identify("", nil, longRequest.Messages)
	dir := filepath.Join(opts.DataDir, "sessions", key.String())
	long := reopenRequest(t, opts, longRequest)
	long.Record(Event{Kind: Repair, Repair: "repair on the longer path"})
	long.Close()

	shortRequest := openai.Request{Messages: []openai.Message{user,
		{Role: "assistant", ToolCalls: []openai.ToolCall{readCall("new", `{}`)}}, toolResult("new", "FAIL a")}}
	original, err := json.Marshal(shortRequest.Messages)
	if err != nil {
		t.Fatal(err)
	}
	wantShort := []Fact{{1, 0, "FAIL a", FromRequest}}
	short := reopenRequest(t, opts, shortRequest)
	checkResultTurn(t, short, wantShort, "", 0, nil)
	serialized, err := json.Marshal(short.Messages)
	if err != nil || string(serialized) != string(original) {
		t.Fatalf("incoming messages changed: %s, %v", serialized, err)
	}
	short.Close()

	messageFile := filepath.Join(dir, "messages")
	rows := readRecords[messageRecord](t, messageFile)
	if len(rows) != 4 || rows[1].Message.Role != "assistant" ||
		rows[2].Parent != rows[1].Hash || rows[3].Parent != rows[1].Hash ||
		rows[2].Hash != long.head || rows[3].Hash != short.head {
		t.Fatalf("stored results are not siblings: %+v", rows)
	}

	shortRequest.Messages[1].ToolCalls[0].ID = "retry-short"
	shortRequest.Messages[2].ToolCallID = "retry-short"
	retry := reopenRequest(t, opts, shortRequest)
	checkResultTurn(t, retry, wantShort, UnansweredRetry, 0, nil)
	if retry.head != short.head {
		t.Fatalf("short retry head = %s, want %s", retry.head, short.head)
	}
	retry.Close()
	if got := readRecords[messageRecord](t, messageFile); !reflect.DeepEqual(got, rows) {
		t.Fatalf("short retry changed saved messages: %+v", got)
	}

	longRequest.Messages[1].ToolCalls[0].ID = "retry-long"
	longRequest.Messages[2].ToolCallID = "retry-long"
	longRetry := reopenRequest(t, opts, longRequest)
	wantLong := []Fact{{1, 0, "FAIL a", FromRequest}, {1, 0, "FAIL b", FromRequest}}
	checkResultTurn(t, longRetry, wantLong, UnansweredRetry, 1, long.Events)
	if longRetry.head != long.head {
		t.Fatalf("long retry head = %s, want %s", longRetry.head, long.head)
	}
	longRetry.Close()

	shortRequest.Messages = append(shortRequest.Messages, textMessage("user", "continue"))
	continued := reopenRequest(t, opts, shortRequest)
	checkResultTurn(t, continued, wantShort, "", 0, nil)
	continued.Close()
}

func checkResultTurn(t *testing.T, turn *Turn, facts []Fact, retry RetryKind, repairs int, events []Event) {
	t.Helper()
	if !reflect.DeepEqual(turn.Facts, facts) || turn.Retry != retry || turn.RepairCount != repairs || !reflect.DeepEqual(turn.Events, events) {
		t.Fatalf("facts %+v, retry %q, repair count %d, events %+v", turn.Facts, turn.Retry, turn.RepairCount, turn.Events)
	}
}

func TestDifferentOrAmbiguousResultsSupplyNoStoredFacts(t *testing.T) {
	for _, tc := range []struct {
		name, tool, args, resultID, text string
		sibling                          bool
	}{
		{"different arguments", "read", `{"n":2}`, "new", "common", false},
		{"different tool", "write", `{"n":1}`, "new", "common", false},
		{"conflicting result", "read", `{"n":1}`, "new", "changed", false},
		{"fragment inside a word", "read", `{"n":1}`, "new", "irst", false},
		{"unknown result ID", "read", `{"n":1}`, "wrong", "common", false},
		{"ambiguous prefix", "read", `{"n":1}`, "new", "common", true},
		{"ambiguous omission", "read", `{"n":1}`, "", "", true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			opts := Options{DataDir: t.TempDir(), ResultFacts: lineFacts}
			request := openai.Request{Messages: []openai.Message{textMessage("user", "work"),
				{Role: "assistant", ToolCalls: []openai.ToolCall{readCall("old", `{"n":1}`)}}, toolResult("old", "common\nfirst")}}
			original := reopenRequest(t, opts, request)
			original.Record(Event{Kind: Repair})
			original.Close()
			if tc.sibling {
				request.Messages[2] = toolResult("old", "common\nsecond")
				sibling := reopenRequest(t, opts, request)
				sibling.Record(Event{Kind: Repair})
				sibling.Close()
			}
			call := readCall("new", tc.args)
			call.Function.Name = tc.tool
			request.Messages = []openai.Message{request.Messages[0], {Role: "assistant", ToolCalls: []openai.ToolCall{call}}}
			if tc.resultID != "" {
				request.Messages = append(request.Messages, toolResult(tc.resultID, tc.text))
			}
			request.Messages = append(request.Messages, textMessage("user", "new branch"))
			for range 2 {
				changed := reopenRequest(t, opts, request)
				checkNoSiblingEvidence(t, changed)
				changed.Close()
			}
		})
	}
}

func checkNoSiblingEvidence(t *testing.T, changed *Turn) {
	t.Helper()
	for _, fact := range changed.Facts {
		if fact.Source != FromRequest {
			t.Errorf("recovered unrelated fact %+v", fact)
		}
	}
	if len(changed.Events) != 0 {
		t.Errorf("inherited events from unrelated results: %+v", changed.Events)
	}
}

func TestLegacyCallLinksSurviveRegeneratedIDs(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), ResultFacts: lineFacts}
	original := []openai.Message{textMessage("user", "work"),
		{Role: "assistant", ToolCalls: []openai.ToolCall{readCall("old", `{}`)}}, toolResult("old", "visible\nhidden"), textMessage("user", "continue")}
	key := Identify("", nil, original)
	dir := filepath.Join(opts.DataDir, "sessions", key.String())
	if err := os.MkdirAll(dir, 0o700); err != nil {
		t.Fatal(err)
	}
	var lines []byte
	parent := ""
	for _, message := range original {
		content := contentHash(message)
		hash := digest([]string{parent, content}).String()
		row, err := json.Marshal(map[string]any{"hash": hash, "parent": parent, "content_hash": content, "message": message})
		if err != nil {
			t.Fatal(err)
		}
		lines = append(lines, append(row, '\n')...)
		parent = hash
	}
	if err := os.WriteFile(filepath.Join(dir, "messages"), lines, 0o600); err != nil {
		t.Fatal(err)
	}
	request := openai.Request{Messages: []openai.Message{original[0],
		{Role: "assistant", ToolCalls: []openai.ToolCall{readCall("new", `{}`)}}, toolResult("new", "visible"), original[3]}}
	for range 2 {
		turn := reopenRequest(t, opts, request)
		if turn.head != parent || !reflect.DeepEqual(turn.Facts, []Fact{{1, 0, "visible", FromRequest}, {1, 0, "hidden", FromStore}}) {
			t.Fatalf("legacy head %s, facts %+v", turn.head, turn.Facts)
		}
		turn.Close()
	}
	saved, err := os.ReadFile(filepath.Join(dir, "messages"))
	if err != nil || string(saved) != string(lines) {
		t.Fatalf("legacy rows changed: %s, %v", saved, err)
	}

	request.Messages = request.Messages[:3]
	final := reopenRequest(t, opts, request)
	if !reflect.DeepEqual(final.Facts, []Fact{{1, 0, "visible", FromRequest}}) || final.Retry != "" {
		t.Fatalf("legacy final result: facts %+v, retry %q", final.Facts, final.Retry)
	}
	final.Close()
	rows := readRecords[messageRecord](t, filepath.Join(dir, "messages"))
	if len(rows) != 5 || rows[4].Parent != rows[1].Hash || rows[4].Hash != final.head {
		t.Fatalf("legacy final result did not add a sibling: %+v", rows)
	}
}

func TestConflictingParallelResultDoesNotRecoverItsSibling(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), ResultFacts: lineFacts}
	request := openai.Request{Messages: []openai.Message{textMessage("user", "work"),
		{Role: "assistant", ToolCalls: []openai.ToolCall{readCall("a", `{"path":"a"}`), readCall("b", `{"path":"b"}`)}},
		toolResult("a", "hidden"), toolResult("b", "original")}}
	first := reopenRequest(t, opts, request)
	first.Record(Event{Kind: Repair})
	first.Close()

	request.Messages = append(request.Messages[:2], toolResult("b", "changed"))
	for range 2 {
		changed := reopenRequest(t, opts, request)
		if !reflect.DeepEqual(changed.Facts, []Fact{{1, 1, "changed", FromRequest}}) || len(changed.Events) != 0 {
			t.Fatalf("conflicting result returned facts %+v and events %+v", changed.Facts, changed.Events)
		}
		changed.Close()
	}
}
