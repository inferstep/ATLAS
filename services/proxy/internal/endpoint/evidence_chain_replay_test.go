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

	requests, stops            int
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

// TestEvidenceChainReplay is the harm replay of the repair (docs/reports/4.0/evidence-chain.md) on private records.
// ATLAS_REPAIR_REPLAY_RUNS names the folders of the runs, and each folder has a runs.jsonl.
// The test writes the private repair starts to the file ATLAS_REPAIR_REPLAY_STARTS and prints only counts.
func TestEvidenceChainReplay(t *testing.T) {
	folders := os.Getenv("ATLAS_REPAIR_REPLAY_RUNS")
	if folders == "" {
		t.Skip("ATLAS_REPAIR_REPLAY_RUNS names no folder")
	}
	starts, err := os.OpenFile(os.Getenv("ATLAS_REPAIR_REPLAY_STARTS"), os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err != nil {
		t.Fatal(err)
	}
	defer func() {
		if err := starts.Close(); err != nil {
			t.Errorf("the file of the repair starts is not complete: %v", err)
		}
	}()
	replay := &repairReplay{starts: starts, changesByStage: map[string]int{}, startsBy: map[string]int{},
		runsWithStart: map[string]bool{}, tasksWithIt: map[string]bool{}}
	replay.service = newStandInService(t, func(_ int, w http.ResponseWriter) {
		sendResult(w, wire.V3GenerateResponse{PhaseSolved: "no_replacement"})
	})
	replay.route = switchedRoute(t, ChatCompletions{FormChecks: true, EvidenceChain: true, V3URL: replay.service.url,
		V3Limits: wire.V3Limits{ModelCalls: 40, Candidates: 6, Repairs: 2},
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
	if len(replay.runsWithStart) == 0 || replay.stops != 0 {
		t.Error("the replay stops the repair")
	}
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
	stage, plain := "no turn request", plainFailedChecks(messages)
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
	order := sha256.Sum256(fmt.Appendf(nil, "1329:%s:%d", run, number))
	row, _ := json.Marshal(map[string]any{"order": fmt.Sprintf("%x", order), "run": run, "request": number,
		"stop": stop, "path": repair.FilePath, "turn": repair.Turn})
	if _, err := r.starts.Write(append(row, '\n')); err != nil {
		t.Fatal(err)
	}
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
func plainFailedChecks(messages []openai.Message) []string {
	var failed []string
	changed := false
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
	return failed
}
