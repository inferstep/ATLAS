package candidates

import (
	"bufio"
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/wire"
)

// TestEarlyRuleReplay makes the V3 request of each stored change and writes it to a private file.
// docs/reports/4.0/early-rule-count.md registers the inputs and the rules of this count.
// The next program is scripts/research/early_rule_count.py. This test reads no grade.
func TestEarlyRuleReplay(t *testing.T) {
	level1, newTasks := os.Getenv("ATLAS_LEVEL1_ROUND"), os.Getenv("ATLAS_NEW_TASKS_COUNT")
	masking, output := os.Getenv("ATLAS_MASKING_RECORDS"), os.Getenv("ATLAS_EARLY_RULE_OUTPUT")
	if level1 == "" || newTasks == "" || masking == "" || output == "" {
		t.Skip("set ATLAS_LEVEL1_ROUND, ATLAS_NEW_TASKS_COUNT, ATLAS_MASKING_RECORDS and ATLAS_EARLY_RULE_OUTPUT to replay the private records")
	}
	file, err := os.OpenFile(output, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err != nil {
		t.Fatal(err)
	}
	lines := json.NewEncoder(file)
	for _, input := range []struct{ name, folder, runsSHA string }{
		{"level1", filepath.Join(level1, "b"), "592268ac052c1b346e3f544d830d660e44cf3be7aca6f2ac8b6611858529aec7"},
		{"masking_on", filepath.Join(masking, "b"), "02474382f7c983aeabb5b63a9da51786f2ffd49a44ed2b7eb833f775f704c79b"},
		{"masking_off", filepath.Join(masking, "c"), "e14f4e0e3534de4d026cf262222b22da68f347de94f5fd6fd244b6ce8e027a02"},
		{"new_tasks", newTasks, "e136ac0fdd5a3089f614e683c888770c686a1923bf86928a0010dda9d4a634e9"},
	} {
		changes, left, err := replayChanges(input.name, input.folder, input.runsSHA)
		if err != nil {
			t.Fatalf("%s: %v", input.name, err)
		}
		t.Logf("%s: %d changes; left out: %+v", input.name, len(changes), left)
		for _, change := range changes {
			if err := lines.Encode(change); err != nil {
				t.Fatal(err)
			}
		}
	}
	if err := file.Close(); err != nil {
		t.Fatal(err)
	}
}

// storedChange is one write or edit call that reached the client.
type storedChange struct {
	Input     string                  `json:"input"`
	Run       int                     `json:"run"`     // the line of the run in runs.jsonl, from 1
	Request   int                     `json:"request"` // the number of the work request in the run
	First     bool                    `json:"first"`   // the first change of the run
	V3Request *wire.V3GenerateRequest `json:"v3_request"`
}

// leftOut counts the work requests of an input that the count does not use.
type leftOut struct {
	NoReply             int // a refused or an unfinished request
	Withheld            int // the relay kept the reply from the client
	WithheldWithAChange int // the part of Withheld whose reply holds a change
	Unreadable          int // the reader of the endpoint refuses the reply
}

// workRecord is one work request with its reply, as scripts/eval/phase0_relay.py writes it.
type workRecord struct {
	Kind    string `json:"kind"`
	Request int    `json:"request"`
	Body    struct {
		Messages []openai.Message `json:"messages"`
	} `json:"body"`
	Status   int             `json:"status"` // 0 when the request got no reply
	Reply    string          `json:"reply"`
	Withheld json.RawMessage `json:"withheld"`
}

// isWithheld tells if the relay kept the reply from the client. A record has no value, false, an empty list
// or an empty text when the client got the reply.
func (r workRecord) isWithheld() bool {
	return !slices.Contains([]string{"", "null", "false", "[]", `""`}, string(r.Withheld))
}

// replayChanges reads one input folder: runs.jsonl and the request files that it names.
func replayChanges(input, folder, runsSHA string) ([]storedChange, leftOut, error) {
	var changes []storedChange
	var left leftOut
	requestFiles, err := readRuns(folder, runsSHA)
	if err != nil {
		return nil, left, err
	}
	for i, requestFile := range requestFiles {
		records, err := readWorkRecords(filepath.Join(folder, requestFile))
		if err != nil {
			return nil, left, fmt.Errorf("run %d: %w", i+1, err)
		}
		first := true
		for _, record := range records {
			request, changed, err := changeOf(record, &left)
			if err != nil {
				return nil, left, fmt.Errorf("run %d, request %d: %w", i+1, record.Request, err)
			}
			if changed {
				changes = append(changes, storedChange{input, i + 1, record.Request, first, request})
				first = false
			}
		}
	}
	return changes, left, nil
}

// readRuns checks runs.jsonl and gives the name of the request file of each run.
func readRuns(folder, runsSHA string) ([]string, error) {
	manifest, err := os.ReadFile(filepath.Join(folder, "runs.jsonl"))
	if err != nil {
		return nil, errors.New("runs.jsonl is missing or unreadable")
	}
	if digest := sha256.Sum256(manifest); hex.EncodeToString(digest[:]) != runsSHA {
		return nil, errors.New("runs.jsonl is not the registered file")
	}
	var requestFiles []string
	for i, line := range bytes.Split(bytes.TrimSpace(manifest), []byte("\n")) {
		var run struct {
			RequestsFile string `json:"requests_file"`
		}
		if err := json.Unmarshal(line, &run); err != nil || !filepath.IsLocal(run.RequestsFile) {
			return nil, fmt.Errorf("run %d: invalid run row", i+1)
		}
		requestFiles = append(requestFiles, run.RequestsFile)
	}
	return requestFiles, nil
}

// readWorkRecords gives the work records of one request file, in their order.
func readWorkRecords(path string) ([]workRecord, error) {
	file, err := os.Open(path)
	if err != nil {
		return nil, errors.New("the request file is missing or unreadable")
	}
	defer file.Close()
	var work []workRecord
	lines := bufio.NewScanner(file)
	lines.Buffer(nil, 64<<20)
	for lines.Scan() {
		var record workRecord
		if err := json.Unmarshal(lines.Bytes(), &record); err != nil {
			return nil, errors.New("invalid request record")
		}
		if record.Kind == "work" {
			work = append(work, record)
		}
	}
	return work, lines.Err()
}

// changeOf tells if the client got a change in the reply of one work record, and gives its V3 request.
// The request is nil when the endpoint asks V3 nothing. A reply that does not count goes to left.
func changeOf(record workRecord, left *leftOut) (*wire.V3GenerateRequest, bool, error) {
	if record.Status == 0 {
		left.NoReply++
		return nil, false, nil
	}
	calls, readable := replyCalls(record.Reply)
	changes := 0
	for _, call := range calls {
		if slices.Contains(clientTools.Change, call.Function.Name) {
			changes++
		}
	}
	if record.isWithheld() {
		left.Withheld++
		left.WithheldWithAChange += min(changes, 1)
		return nil, false, nil
	}
	if !readable {
		left.Unreadable++
		return nil, false, nil
	}
	if changes > 1 {
		return nil, false, errors.New("the reply holds more than one change, and the endpoint has one more rule for that")
	}

	// As improve() in internal/endpoint/candidates.go does. The runs had no score of a reply.
	// With no limits in the request, the V3 service uses its own, which are those of the endpoint.
	var request *wire.V3GenerateRequest
	walk := NewWalk(record.Body.Messages, clientTools)
	for _, call := range calls {
		if made, ok := walk.Request(call, GateResult{Passed: true}, nil); ok {
			request = &made
		}
		walk.Deliver(call)
	}
	return request, changes == 1, nil
}

// replyCalls reads the stored stream of a reply with the reader of the endpoint and gives its tool calls.
// It gives false for a stream that the reader refuses, and for a gap in the tool calls.
func replyCalls(stream string) ([]openai.ToolCall, bool) {
	reply, err := openai.ReadSelected(strings.NewReader(stream),
		func(string) error { return nil }, func(openai.Delta) error { return nil })
	if err != nil {
		return nil, false
	}
	message, missing := reply.Message()
	return message.ToolCalls, missing == 0
}

// The tests below use invented records. The messages are those of the recorded turn of this package.

// storedReply gives the stream of a reply as a record holds it.
func storedReply(t *testing.T, calls ...openai.ToolCall) string {
	t.Helper()
	var deltas []openai.ToolCallDelta
	for i, call := range calls {
		deltas = append(deltas, openai.ToolCallDelta{Index: i, ID: call.ID, Type: call.Type,
			Function: &openai.FunctionDelta{Name: call.Function.Name, Arguments: call.Function.Arguments}})
	}
	chunk, err := json.Marshal(map[string]any{"choices": []any{
		map[string]any{"index": 0, "delta": map[string]any{"tool_calls": deltas}, "finish_reason": "tool_calls"}}})
	if err != nil {
		t.Fatal(err)
	}
	return "data: " + string(chunk) + "\n\ndata: [DONE]\n\n"
}

// changeCall gives a call of a change tool.
func changeCall(t *testing.T, tool string, arguments map[string]string) openai.ToolCall {
	t.Helper()
	text, err := json.Marshal(arguments)
	if err != nil {
		t.Fatal(err)
	}
	return callReply(tool, string(text)).ToolCalls[0]
}

// writeRun writes an input folder with one run and gives the SHA-256 of its runs.jsonl.
func writeRun(t *testing.T, folder string, records []map[string]any) string {
	t.Helper()
	var requests bytes.Buffer
	for _, record := range records {
		if err := json.NewEncoder(&requests).Encode(record); err != nil {
			t.Fatal(err)
		}
	}
	manifest := []byte(`{"requests_file":"requests.jsonl"}` + "\n")
	for name, data := range map[string][]byte{"runs.jsonl": manifest, "requests.jsonl": requests.Bytes()} {
		if err := os.WriteFile(filepath.Join(folder, name), data, 0o600); err != nil {
			t.Fatal(err)
		}
	}
	digest := sha256.Sum256(manifest)
	return hex.EncodeToString(digest[:])
}

func TestReplayChangesOnInventedRun(t *testing.T) {
	messages := recordedMessages(t)
	beforeTheFile := map[string]any{"messages": messages[:4]} // no message shows total.py
	afterAWrite := map[string]any{"messages": messages[:6]}
	afterAFailedCheck := map[string]any{"messages": messages[:16]}
	write := storedReply(t, changeCall(t, "write", map[string]string{"path": "total.py", "content": newTotal}))
	edit := storedReply(t, changeCall(t, "edit", map[string]string{
		"path": "total.py", "oldString": `print(sum(open("numbers.txt")))` + "\n", "newString": newTotal}))
	notes := storedReply(t, changeCall(t, "write", map[string]string{"path": "notes.md", "content": newTotal}))
	command := storedReply(t, callReply("shell", `{"command":"python3 total.py"}`).ToolCalls[0])
	folder := t.TempDir()
	digest := writeRun(t, folder, []map[string]any{
		{"kind": "side", "request": 1, "status": 200, "reply": write, "body": beforeTheFile},
		{"kind": "work", "request": 2, "refused": "call_limit", "body": beforeTheFile},
		{"kind": "work", "request": 3, "status": 200, "reply": write, "withheld": true, "body": beforeTheFile},
		{"kind": "work", "request": 4, "status": 200, "reply": write, "withheld": []string{"token_limit"}, "body": beforeTheFile},
		{"kind": "work", "request": 5, "status": 502, "reply": "no stream", "withheld": true, "body": beforeTheFile},
		{"kind": "work", "request": 6, "status": 200, "reply": "data: cut", "withheld": false, "body": beforeTheFile},
		{"kind": "work", "request": 7, "status": 200, "reply": command, "withheld": false, "body": beforeTheFile},
		{"kind": "work", "request": 8, "status": 200, "reply": write, "withheld": false, "body": beforeTheFile},
		{"kind": "work", "request": 9, "status": 200, "reply": edit, "withheld": []string{}, "body": afterAWrite},
		{"kind": "work", "request": 10, "status": 200, "reply": write, "withheld": false, "body": afterAFailedCheck},
		{"kind": "work", "request": 11, "status": 200, "reply": notes, "withheld": false, "body": beforeTheFile},
		{"kind": "work", "request": 12, "status": 200, "reply": edit, "withheld": false, "body": beforeTheFile},
	})

	changes, left, err := replayChanges("invented", folder, digest)

	if err != nil {
		t.Fatal(err)
	}
	if want := (leftOut{NoReply: 1, Withheld: 3, WithheldWithAChange: 2, Unreadable: 1}); left != want {
		t.Errorf("left out %+v, want %+v", left, want)
	}
	var got []string
	for _, change := range changes {
		form := "no V3 request"
		if change.V3Request != nil && change.V3Request.FirstReply != nil {
			form = "first_reply"
		} else if change.V3Request != nil {
			form = "turn " + change.V3Request.Turn.StartStage
		}
		got = append(got, fmt.Sprintf("run %d, request %d, first %v: %s", change.Run, change.Request, change.First, form))
	}
	want := []string{
		"run 1, request 8, first true: first_reply",       // the first change
		"run 1, request 9, first false: first_reply",      // a later change
		"run 1, request 10, first false: turn refinement", // after two failed checks at the client
		"run 1, request 11, first false: no V3 request",   // a file that is not a code file
		"run 1, request 12, first false: no V3 request",   // an edit of a file with an unknown text
	}
	if !slices.Equal(got, want) {
		t.Fatalf("got %q\nwant %q", got, want)
	}
	if code := changes[1].V3Request.FirstReply.Code; code != newTotal {
		t.Errorf("the request of the edit holds %q, want the text after the edit", code)
	}
}

func TestReplayChangesStopsAtAnotherFile(t *testing.T) {
	folder := t.TempDir()
	writeRun(t, folder, nil)

	_, _, err := replayChanges("invented", folder, strings.Repeat("0", 64))

	if err == nil || err.Error() != "runs.jsonl is not the registered file" {
		t.Fatalf("got error %v", err)
	}
}

func TestReplayChangesStopsAtTwoChangesInOneReply(t *testing.T) {
	write := changeCall(t, "write", map[string]string{"path": "total.py", "content": newTotal})
	folder := t.TempDir()
	digest := writeRun(t, folder, []map[string]any{{"kind": "work", "request": 1, "status": 200,
		"reply": storedReply(t, write, write), "body": map[string]any{"messages": recordedMessages(t)[:4]}}})

	_, _, err := replayChanges("invented", folder, digest)

	if err == nil || !strings.Contains(err.Error(), "more than one change") {
		t.Fatalf("got error %v", err)
	}
}
