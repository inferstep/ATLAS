package endpoint

import (
	"encoding/json"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/candidates"
	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

// storedRoute sends the stored requests of a client through the route.
// The engine gives the stored reply each time, so each repair fails again and the client must get the stored reply.
type storedRoute struct {
	*formExchange
	reply string // The stored reply to the present request.
}

// applyReplay is the replay with the apply gate on.
type applyReplay struct {
	route                          *storedRoute
	requests, moreModelCalls       int
	edits, checked, failed         int
	refused, applied, noResult     int // By the result that the client gave for the edit.
	wrongFailures, missedRefusals  int
	failedNoResult, changedReplies int
}

// TestApplyGateReplay is the harm replay of the apply gate (docs/reports/4.0/apply-gate.md) on private records.
// ATLAS_APPLY_REPLAY_FIT and ATLAS_APPLY_REPLAY_FRESH name the folders of the runs, and each folder has a runs.jsonl.
// A run counts one time, and a run of the first group does not count in the second one. The test prints only counts.
func TestApplyGateReplay(t *testing.T) {
	if os.Getenv("ATLAS_APPLY_REPLAY_FIT") == "" {
		t.Skip("ATLAS_APPLY_REPLAY_FIT names no folder")
	}
	seen := map[string]bool{}
	for _, group := range []string{"ATLAS_APPLY_REPLAY_FIT", "ATLAS_APPLY_REPLAY_FRESH"} {
		runs := newRuns(t, os.Getenv(group), seen)
		t.Run(group, func(t *testing.T) {
			t.Parallel()
			replay := &applyReplay{route: newStoredRoute(t, ChatCompletions{FormChecks: true, ApplyGate: true})}
			for _, run := range runs {
				records, results := clientRequests(t, readLines(t, run.requestsFile))
				for _, record := range records {
					replay.sendRequest(t, record, results)
				}
			}
			t.Logf("runs %d, requests with a reply %d, edits %d, with a known text %d, failed by the gate %d",
				len(runs), replay.requests, replay.edits, replay.checked, replay.failed)
			t.Logf("client: applied %d, refused %d, no result %d", replay.applied, replay.refused, replay.noResult)
			t.Logf("wrong failures %d, failures with no result %d, missed refusals with a known text %d, more model calls %d, changed replies %d",
				replay.wrongFailures, replay.failedNoResult, replay.missedRefusals, replay.moreModelCalls, replay.changedReplies)
			if replay.changedReplies != 0 {
				t.Error("the client got another reply than the stored one")
			}
		})
	}
}

func newStoredRoute(t *testing.T, h ChatCompletions) *storedRoute {
	t.Helper()
	route := &storedRoute{}
	h.TitleSystemPrompt, h.CompactionPrompts = profiles.TitlePrompt, profiles.Compaction.SummaryPrompts
	h.Sessions = session.NewStore(session.Options{Disabled: true, Compaction: profiles.Compaction})
	route.formExchange = switchedRoute(t, h, func(int, *http.Request) (*http.Response, error) {
		return wireResponse(http.StatusOK, route.reply), nil
	})
	return route
}

// send gives the stored reply to the request, and tells if the client got another one.
// After it, log and generations hold the rows and the model requests of this request only.
func (r *storedRoute) send(t *testing.T, record replayRecord) (stored clientReply, changed bool) {
	t.Helper()
	r.reply, r.generations = record.Reply, nil
	r.log.Reset()
	response := r.postFrom(record.Headers["User-Agent"], record.Body)
	if response.Code != http.StatusOK {
		t.Fatalf("status %d for a stored request", response.Code)
	}
	stream := strings.HasPrefix(record.Reply, "data: ") || strings.HasPrefix(record.Reply, ": ")
	want, got := readClient(t, record.Reply, stream), readClient(t, response.Body.String(), stream)
	return want, !sameReply(got.message, want.message) || got.finish != want.finish
}

// storedRun is a row of a runs.jsonl.
type storedRun struct {
	requestsFile string
	task         string
	grade        string // pass, fail or unverified
}

// newRuns gives the runs in the folders that are not in seen, and adds their request files to seen.
func newRuns(t *testing.T, folders string, seen map[string]bool) (runs []storedRun) {
	t.Helper()
	for _, folder := range filepath.SplitList(folders) {
		for _, line := range readLines(t, filepath.Join(folder, "runs.jsonl")) {
			var run struct {
				Grade, Task  string
				RequestsFile string `json:"requests_file"`
			}
			if err := json.Unmarshal(line, &run); err != nil || run.RequestsFile == "" {
				t.Fatalf("a row of %s names no requests file: %v", folder, err)
			}
			file, err := filepath.EvalSymlinks(filepath.Join(folder, run.RequestsFile))
			if err != nil {
				t.Fatal(err)
			}
			if !seen[file] {
				seen[file] = true
				runs = append(runs, storedRun{requestsFile: file, task: run.Task, grade: run.Grade})
			}
		}
	}
	return runs
}

// clientRequests gives the client requests of one run that have a reply, and the first result that the client gave for each tool call identifier.
// The records with the kind engine_call are requests of the endpoint itself.
func clientRequests(t *testing.T, lines [][]byte) (records []replayRecord, results map[string]string) {
	t.Helper()
	results = map[string]string{}
	for _, line := range lines {
		var record replayRecord
		if err := json.Unmarshal(line, &record); err != nil {
			t.Fatal(err)
		}
		if record.Kind == "engine_call" || len(record.Body) == 0 {
			continue
		}
		if record.Status == http.StatusOK && record.Reply != "" {
			records = append(records, record)
		}
		addResults(t, results, record.Body)
	}
	return records, results
}

func addResults(t *testing.T, results map[string]string, body []byte) {
	t.Helper()
	var client openai.Request
	if err := json.Unmarshal(body, &client); err != nil {
		t.Fatal(err)
	}
	for _, message := range client.Messages {
		if _, known := results[message.ToolCallID]; message.Role == "tool" && !known {
			results[message.ToolCallID] = textOf(message.Content)
		}
	}
}

func (r *applyReplay) sendRequest(t *testing.T, record replayRecord, results map[string]string) {
	r.requests++
	stored, changed := r.route.send(t, record)
	if changed {
		r.changedReplies++
	}
	failed := failedCalls(t, r.route.log.String(), "apply check")
	if len(failed) > 0 {
		r.moreModelCalls += len(r.route.generations) - 1
	}

	var client openai.Request
	if err := json.Unmarshal(record.Body, &client); err != nil {
		t.Fatal(err)
	}
	walk := candidates.NewChainWalk(client.Messages, verifier.Tools{Map: profiles.Tools, ClientRows: profiles.Compaction.ClientRows})
	for i, call := range stored.message.ToolCalls {
		check := walk.CheckEdit(call)
		walk.Deliver(call)
		if profiles.Tools.Class(call.Function.Name) == toolmap.Edit {
			r.countEdit(check.Checked, failed[i+1], results[call.ID])
		}
	}
}

// failedCalls gives the numbers of the calls that a check failed, from the rows of the route log with the given message.
func failedCalls(t *testing.T, log, message string) map[int]bool {
	t.Helper()
	calls := map[int]bool{}
	for line := range strings.Lines(log) {
		var row struct {
			Msg  string
			Call int
		}
		if err := json.Unmarshal([]byte(line), &row); err != nil {
			t.Fatal(err)
		}
		if row.Msg == message {
			calls[row.Call] = true
		}
	}
	return calls
}

var appliedEdit = regexp.MustCompile(`^Edited .+ \(\d+ replacements?\)`)

// countEdit compares the decision of the gate with the result of the client.
func (r *applyReplay) countEdit(checked, failed bool, result string) {
	r.edits++
	if checked {
		r.checked++
	}
	if failed {
		r.failed++
	}
	switch {
	case appliedEdit.MatchString(result):
		r.applied++
		if failed {
			r.wrongFailures++
		}
	case strings.HasPrefix(result, `{"error"`):
		r.refused++
		if checked && !failed {
			r.missedRefusals++
		}
	default:
		r.noResult++
		if failed {
			r.failedNoResult++
		}
	}
}
