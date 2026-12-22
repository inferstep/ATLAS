package endpoint

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/candidates"
	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/internal/verifier"
	"github.com/itigges22/atlas-proxy/internal/wire"
)

// repairReplay sends the stored requests of a client through the route with the evidence chain on.
// The engine gives the stored reply, and a stand-in for the V3 service keeps each request and repairs nothing.
type repairReplay struct {
	route   *formExchange
	service *standInService
	reply   string    // The stored reply to the present request.
	starts  io.Writer // One JSON line for each repair start.
	finals  io.Writer // One JSON line for each final reply, for the counts of the completion note.

	requests, stops            int
	finalReplies, notes        int
	notesWithNoChange, missed  int // Final replies whose note does not agree with the plain rule for a change.
	changesByStage, startsBy   map[string]int
	runsWithStart, tasksWithIt map[string]bool
}

// replayRecord is one stored request of a client with the reply that the client got.
type replayRecord struct {
	Kind    string
	Status  int
	Headers map[string]string
	Body    json.RawMessage
	Reply   string
}

// TestEvidenceChainReplay is the harm replay of the repair and of the completion note (docs/reports/4.0/evidence-chain.md)
// on private records.
// ATLAS_REPAIR_REPLAY_RUNS names the folders of the runs, and each folder has a runs.jsonl.
// The test writes the private repair starts to the file ATLAS_REPAIR_REPLAY_STARTS and the private final replies
// to the file ATLAS_REPAIR_REPLAY_FINALS. It prints only counts.
func TestEvidenceChainReplay(t *testing.T) {
	folders := os.Getenv("ATLAS_REPAIR_REPLAY_RUNS")
	if folders == "" {
		t.Skip("ATLAS_REPAIR_REPLAY_RUNS names no folder")
	}
	replay := &repairReplay{starts: privateFile(t, "ATLAS_REPAIR_REPLAY_STARTS"), finals: privateFile(t, "ATLAS_REPAIR_REPLAY_FINALS"), changesByStage: map[string]int{}, startsBy: map[string]int{},
		runsWithStart: map[string]bool{}, tasksWithIt: map[string]bool{}}
	replay.service = newStandInService(t, func(_ int, w http.ResponseWriter) {
		sendResult(w, wire.V3GenerateResponse{PhaseSolved: "no_replacement"})
	})
	replay.route = switchedRoute(t, ChatCompletions{FormChecks: true, EvidenceChain: true, V3URL: replay.service.url,
		V3Limits:          wire.V3Limits{ModelCalls: 40, Candidates: 6, Repairs: 2},
		TitleSystemPrompt: profiles.TitlePrompt, CompactionPrompts: profiles.Compaction.SummaryPrompts,
		Sessions: session.NewStore(session.Options{Disabled: true, Compaction: profiles.Compaction})},
		func(int, *http.Request) (*http.Response, error) {
			return wireResponse(http.StatusOK, replay.reply), nil
		})

	runs := 0
	for _, folder := range filepath.SplitList(folders) {
		for _, line := range readLines(t, filepath.Join(folder, "runs.jsonl")) {
			var run struct {
				Task         string `json:"task"`
				RequestsFile string `json:"requests_file"`
			}
			if err := json.Unmarshal(line, &run); err != nil || run.Task == "" || run.RequestsFile == "" {
				t.Fatalf("a row of %s names no task or no requests file: %v", folder, err)
			}
			name := filepath.Base(folder) + "/" + strings.TrimSuffix(filepath.Base(run.RequestsFile), ".jsonl")
			replay.sendRun(t, name, run.Task, readLines(t, filepath.Join(folder, run.RequestsFile)))
			runs++
		}
	}

	t.Logf("runs %d, requests with a reply %d, code changes after a failed check by stage %v, repair starts by stage %v, "+
		"runs with a start %d, tasks with a start %d, stops %d", runs, replay.requests, replay.changesByStage, replay.startsBy,
		len(replay.runsWithStart), len(replay.tasksWithIt), replay.stops)
	t.Logf("final replies %d, with a note %d, notes in a turn with no change %d, changed turns with no note %d",
		replay.finalReplies, replay.notes, replay.notesWithNoChange, replay.missed)
	if len(replay.runsWithStart) == 0 || replay.stops != 0 {
		t.Error("the replay stops the repair")
	}
	if replay.notes == 0 || replay.notesWithNoChange != 0 || replay.missed != 0 {
		t.Error("the replay stops the completion note")
	}
}

// privateFile creates the file that the environment variable names. Only the user of the test can read it.
func privateFile(t *testing.T, variable string) io.Writer {
	t.Helper()
	file, err := os.OpenFile(os.Getenv(variable), os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		if err := file.Close(); err != nil {
			t.Errorf("the file of %s is not complete: %v", variable, err)
		}
	})
	return file
}

// sendRun sends the client requests of one run. The records with the kind engine_call are requests of the endpoint itself.
func (r *repairReplay) sendRun(t *testing.T, run, task string, lines [][]byte) {
	number := 0
	for _, line := range lines {
		var record replayRecord
		if err := json.Unmarshal(line, &record); err != nil {
			t.Fatal(err)
		}
		if record.Kind == "engine_call" || len(record.Body) == 0 {
			continue
		}
		number++
		if record.Status == http.StatusOK && record.Reply != "" {
			r.sendRequest(t, run, task, number, record)
		}
	}
}

// sendRequest sends one stored request through the route and counts its code changes and its repair starts.
func (r *repairReplay) sendRequest(t *testing.T, run, task string, number int, record replayRecord) {
	r.requests++
	r.reply, r.service.requests, r.route.generations = record.Reply, nil, nil
	r.route.log.Reset()
	response := r.route.postFrom(record.Headers["User-Agent"], record.Body)
	if response.Code != http.StatusOK || strings.Contains(r.route.log.String(), "profile_drift") {
		t.Fatalf("%s request %d: status %d, or the client does not match the profile", run, number, response.Code)
	}
	var client openai.Request
	if err := json.Unmarshal(record.Body, &client); err != nil {
		t.Fatal(err)
	}
	r.countChanges(t, client.Messages, response.Body.String())
	r.countFinalReply(t, run, number, client, record.Reply, response.Body.String())
	for _, repair := range r.service.requests {
		r.runsWithStart[run], r.tasksWithIt[task] = true, true
		r.countStart(t, run, number, client.Messages, repair)
	}
}

// countChanges counts the writes and edits of a reply in a turn with a failed check, also those that start no repair.
func (r *repairReplay) countChanges(t *testing.T, messages []openai.Message, reply string) {
	position := candidates.ChainPosition(messages, verifier.Tools{Map: profiles.Tools, ClientRows: profiles.Compaction.ClientRows})
	if len(position.Failed) == 0 {
		return
	}
	stage := position.Stage
	if position.Stop {
		stage = "stop"
	}
	r.changesByStage[stage] += changeCalls(readClient(t, reply, true).message.ToolCalls)
}

// countStart counts one repair start, and a stop when one of its failures is no failed check by the plain rule.
func (r *repairReplay) countStart(t *testing.T, run string, number int, messages []openai.Message, repair wire.V3GenerateRequest) {
	stage := "no turn request"
	plain, _ := plainFailedChecks(messages)
	stop := repair.Turn == nil || len(repair.Turn.Failures) == 0
	if repair.Turn != nil {
		stage = repair.Turn.StartStage
		for _, failure := range repair.Turn.Failures {
			stop = stop || !slices.Contains(plain, failure.Error)
		}
	}
	r.startsBy[stage]++
	if stop {
		r.stops++
	}
	row, _ := json.Marshal(map[string]any{"order": sampleOrder(run, number), "run": run, "request": number,
		"stop": stop, "path": repair.FilePath, "turn": repair.Turn})
	if _, err := r.starts.Write(append(row, '\n')); err != nil {
		t.Fatal(err)
	}
}

// countFinalReply counts the final reply of a work request and its note. The plain rule says if the turn has a change.
// scripts/eval/phase0_relay.py then removes the note from "sent" and compares the text with that of "stored".
func (r *repairReplay) countFinalReply(t *testing.T, run string, number int, client openai.Request, stored, sent string) {
	stream := strings.HasPrefix(sent, "data: ") || strings.HasPrefix(sent, ": ")
	reply := readClient(t, sent, stream)
	last := textOf(client.Messages[len(client.Messages)-1].Content)
	summary := slices.ContainsFunc(profiles.Compaction.SummaryPrompts, func(start string) bool { return strings.HasPrefix(last, start) })
	if len(client.Tools) == 0 || summary || reply.finish != "stop" || len(reply.message.ToolCalls) > 0 {
		return
	}
	r.finalReplies++
	note := strings.Contains(reply.text(), noteStart)
	_, changed := plainFailedChecks(client.Messages)
	if note {
		r.notes++
	}
	if note && !changed {
		r.notesWithNoChange++
	}
	if changed && !note {
		r.missed++
	}
	row, _ := json.Marshal(map[string]any{"order": sampleOrder(run, number), "run": run, "request": number,
		"note": note, "stored": stored, "sent": sent})
	if _, err := r.finals.Write(append(row, '\n')); err != nil {
		t.Fatal(err)
	}
}

// sampleOrder gives the place of a request in the registered order of the sample.
func sampleOrder(run string, number int) string {
	return fmt.Sprintf("%x", sha256.Sum256(fmt.Appendf(nil, "1329:%s:%d", run, number)))
}

var (
	failedExit = regexp.MustCompile(`Exit code: [1-9][0-9]*\s*$`)
	noTestRan  = regexp.MustCompile(`collected 0 items|no tests ran|Ran 0 tests|ERROR collecting|errors? during collection|not found|No module named|SyntaxError|ImportError`)
	// testSign finds a test command, or a program that ended with a failed assert.
	testSign = regexp.MustCompile(`pytest|unittest|go test|npm test|npm run test|node --test|cargo test|test_\w+\.py|\w+_test\.py|assert|AssertionError`)
	// laterCommand finds a part after the test that gives the shell another exit status.
	laterCommand = regexp.MustCompile(`(?:;|\|\|?|[^&>]&)\s*(?:echo|true|cat|head|tail|grep|ls|rm)\b[^\n]*$`)
)

// plainFailedChecks gives the result texts of the failed checks of the open turn, with a plain rule of its own:
// from the last typed user message, a failed test command after an edit or a write that is no error object.
// It also reports whether the turn has such an edit or write.
func plainFailedChecks(messages []openai.Message) (failed []string, changed bool) {
	calls := map[string]openai.FunctionCall{} // By tool call identifier.
	for _, message := range messages {
		text := textOf(message.Content)
		fromClient := func(start string) bool { return strings.HasPrefix(text, start) }
		if message.Role == "user" && !slices.ContainsFunc(profiles.Compaction.ClientRows, fromClient) {
			failed, changed = nil, false
		}
		for _, call := range message.ToolCalls {
			calls[call.ID] = call.Function
		}
		if message.Role != "tool" {
			continue
		}
		switch call := calls[message.ToolCallID]; call.Name {
		case "edit", "write":
			changed = changed || !strings.HasPrefix(text, `{"error"`)
		case "shell":
			var arguments struct{ Command string }
			_ = json.Unmarshal([]byte(call.Arguments), &arguments)
			if changed && failedExit.MatchString(text) && !noTestRan.MatchString(text) &&
				testSign.MatchString(arguments.Command+"\n"+text) && !laterCommand.MatchString(arguments.Command) {
				failed = append(failed, text)
			}
		}
	}
	return failed, changed
}
