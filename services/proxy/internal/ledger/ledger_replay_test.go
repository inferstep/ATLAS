package ledger

import (
	"bytes"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"maps"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
)

// ledgerReplay makes the ledger of each stored request and counts what does not agree with the messages.
type ledgerReplay struct {
	statements *json.Encoder // Private: one JSON line for each ledger entry.

	runs, titles, requests, ledgers, panics int
	userMessages, wrongUserMessages         int
	comparedCopies, wrongCopies             int
	markedCopies, changedMarkedCopies       int // Copies of a file with the mark CanBeOld.
	entries                                 map[string]int
}

// TestLedgerReplay is the replay of docs/reports/4.0/ledger.md on private records.
// ATLAS_LEDGER_REPLAY_RUNS names the folders of the runs, and each folder has a runs.jsonl.
// The test writes the private ledger entries to the new file ATLAS_LEDGER_REPLAY_STATEMENTS. It prints only counts.
func TestLedgerReplay(t *testing.T) {
	folders := os.Getenv("ATLAS_LEDGER_REPLAY_RUNS")
	if folders == "" {
		t.Skip("ATLAS_LEDGER_REPLAY_RUNS names no folder")
	}
	file, err := os.OpenFile(os.Getenv("ATLAS_LEDGER_REPLAY_STATEMENTS"), os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err != nil {
		t.Fatal(err)
	}
	replay := ledgerReplay{statements: json.NewEncoder(file), entries: map[string]int{}}

	for _, folder := range filepath.SplitList(folders) {
		for _, line := range readLines(t, filepath.Join(folder, "runs.jsonl")) {
			var run struct {
				RequestsFile string `json:"requests_file"`
			}
			if err := json.Unmarshal(line, &run); err != nil || run.RequestsFile == "" {
				t.Fatalf("a row of the runs names no requests file: %v", err)
			}
			replay.runs++
			name := filepath.Base(folder) + "/" + strings.TrimSuffix(filepath.Base(run.RequestsFile), ".jsonl")
			replay.readRun(t, name, readLines(t, filepath.Join(folder, run.RequestsFile)))
		}
	}
	if err := file.Close(); err != nil {
		t.Fatal(err)
	}

	t.Logf("runs %d, title requests left out %d, requests read %d, ledgers made %d, panics %d",
		replay.runs, replay.titles, replay.requests, replay.ledgers, replay.panics)
	t.Logf("user messages %d, missing or changed %d", replay.userMessages, replay.wrongUserMessages)
	t.Logf("file copies with a later complete read %d, different %d", replay.comparedCopies, replay.wrongCopies)
	t.Logf("file copies with the mark that they can be old %d, different %d", replay.markedCopies, replay.changedMarkedCopies)
	t.Logf("ledger entries %v", replay.entries)
	if replay.ledgers == 0 || replay.panics+replay.wrongUserMessages+replay.wrongCopies != 0 {
		t.Error("the replay stops the ledger")
	}
}

func readLines(t *testing.T, path string) [][]byte {
	t.Helper()
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	return bytes.Split(bytes.TrimSpace(data), []byte("\n"))
}

// readRun reads the client requests of one run. The records with the kind engine_call are requests of the endpoint itself.
func (r *ledgerReplay) readRun(t *testing.T, run string, lines [][]byte) {
	number := 0
	for _, line := range lines {
		var record struct {
			Kind string
			Body json.RawMessage
		}
		if err := json.Unmarshal(line, &record); err != nil {
			t.Fatal(err)
		}
		if record.Kind == "engine_call" || len(record.Body) == 0 {
			continue
		}
		number++
		var request openai.Request
		if err := json.Unmarshal(record.Body, &request); err != nil {
			t.Fatal(err)
		}
		if len(request.Messages) > 0 && plainText(request.Messages[0]) == profiles.TitlePrompt {
			r.titles++
			continue
		}
		r.readRequest(t, run, number, request.Messages)
	}
}

func (r *ledgerReplay) readRequest(t *testing.T, run string, number int, messages []openai.Message) {
	r.requests++
	defer func() {
		if recover() != nil {
			r.panics++
		}
	}()
	ledger := read(messages)
	r.ledgers++
	r.checkUserMessages(messages, ledger)
	r.checkCopies(messages)

	write := func(kind string, index int, entry any) {
		r.entries[kind]++
		order := sha256.Sum256(fmt.Appendf(nil, "446:%s:%d:%s:%d", run, number, kind, index))
		if err := r.statements.Encode(map[string]any{"order": fmt.Sprintf("%x", order), "run": run, "request": number,
			"kind": kind, "entry": entry}); err != nil {
			t.Error(err)
		}
	}
	for i, entry := range ledger.UserMessages {
		write("user message", i, entry)
	}
	for i, entry := range ledger.Files {
		write("file", i, entry)
	}
	for i, entry := range ledger.Commands {
		write("command", i, entry)
	}
	for i, entry := range ledger.Failures {
		write("open failure", i, entry)
	}
	for i, entry := range ledger.Obligations {
		write(string(entry.Kind), i, entry)
	}
	for i, path := range slices.Sorted(maps.Keys(ledger.Copies)) {
		write("file copy", i, map[string]any{"Path": path, "Text": ledger.Copies[path], "CanBeOld": canBeOld(ledger, path)})
	}
}

// checkUserMessages compares the ledger with a plain rule: a user row that starts with no text of the client is typed.
// In a request that ends with a summary prompt, the entry markers of a conversation row are also texts of the client.
func (r *ledgerReplay) checkUserMessages(messages []openai.Message, ledger Ledger) {
	rules := profiles.Compaction
	clientTexts := slices.Concat(rules.ClientRows, rules.SummaryPrompts, []string{rules.Checkpoint})
	startsWithAny := func(message openai.Message, starts []string) bool {
		return slices.ContainsFunc(starts, func(start string) bool { return strings.HasPrefix(plainText(message), start) })
	}
	if startsWithAny(messages[len(messages)-1], rules.SummaryPrompts) {
		clientTexts = slices.Concat(clientTexts, rules.EntryMarkers)
	}
	var typed []string
	for _, message := range messages {
		if message.Role == "user" && !startsWithAny(message, clientTexts) {
			typed = append(typed, plainText(message))
		}
	}
	r.userMessages += len(typed)
	for i := range max(len(typed), len(ledger.UserMessages)) {
		if i >= len(typed) || i >= len(ledger.UserMessages) || ledger.UserMessages[i].Text != typed[i] {
			r.wrongUserMessages++
		}
	}
}

var (
	completeRead = regexp.MustCompile(`^Read file .+, lines 1-\d+\n`)
	partOfRead   = regexp.MustCompile(`line truncated to 2000 chars\)(\n|$)|\n\[Output truncated\. [^\n]*$`)
	lineNumber   = regexp.MustCompile(`(?m)^\d+: `)
)

// checkCopies looks at each new result of the request that shows a complete file. The ledger of the messages before
// that result can have a copy of the file. A copy of a file with no mark must be equal.
func (r *ledgerReplay) checkCopies(messages []openai.Message) {
	calls := map[string]openai.FunctionCall{} // By tool call identifier.
	newest := 0                               // The first row after the last reply.
	for i, message := range messages {
		for _, toolCall := range message.ToolCalls {
			calls[toolCall.ID] = toolCall.Function
		}
		if message.Role == "assistant" {
			newest = i + 1
		}
	}
	for i := newest; i < len(messages); i++ {
		path, shown, complete := completeFile(messages[i], calls[messages[i].ToolCallID])
		before := read(messages[:i])
		copied, known := before.Copies[path]
		if !complete || !known {
			continue
		}
		// A read does not show the last newline of a file. A copy from a write has it, a copy from a read does not.
		different := shown != copied && shown != strings.TrimSuffix(copied, "\n")
		compared, wrong := &r.comparedCopies, &r.wrongCopies
		if canBeOld(before, path) {
			compared, wrong = &r.markedCopies, &r.changedMarkedCopies
		}
		*compared++
		if different {
			*wrong++
		}
	}
}

// completeFile gives the path and the text of a file when the message is the result of a read that shows all of it.
func completeFile(message openai.Message, call openai.FunctionCall) (path, shown string, complete bool) {
	text := plainText(message)
	if message.Role != "tool" || profiles.Tools.Class(call.Name) != toolmap.Read ||
		!completeRead.MatchString(text) || partOfRead.MatchString(text) {
		return "", "", false
	}
	args, err := profiles.Tools.CallArguments(call.Name, call.Arguments)
	_, rows, _ := strings.Cut(text, "\n")
	return filepath.Clean(args.Path), lineNumber.ReplaceAllString(rows, ""), err == nil && args.Offset == nil && args.Limit == nil
}

func canBeOld(ledger Ledger, path string) bool {
	return slices.ContainsFunc(ledger.Files, func(file File) bool { return file.Path == path && file.CanBeOld })
}

// plainText gives the content of a message that is one string, or "".
func plainText(message openai.Message) string {
	var text string
	_ = json.Unmarshal(message.Content, &text)
	return text
}
