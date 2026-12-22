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

// applyReplay sends the stored requests of a client through the route with the apply gate on.
// The engine gives the stored reply each time, so each repair fails again and the client must get the stored reply.
type applyReplay struct {
	route *formExchange
	reply string // The stored reply to the present request.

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
		files := newRequestFiles(t, os.Getenv(group), seen)
		t.Run(group, func(t *testing.T) {
			t.Parallel()
			replay := &applyReplay{}
			replay.route = switchedRoute(t, ChatCompletions{FormChecks: true, ApplyGate: true,
				TitleSystemPrompt: profiles.TitlePrompt, CompactionPrompts: profiles.Compaction.SummaryPrompts,
				Sessions: session.NewStore(session.Options{Disabled: true, Compaction: profiles.Compaction})},
				func(int, *http.Request) (*http.Response, error) {
					return wireResponse(http.StatusOK, replay.reply), nil
				})
			for _, file := range files {
				records, results := clientRequests(t, readLines(t, file))
				for _, record := range records {
					replay.sendRequest(t, record, results)
				}
			}
			t.Logf("runs %d, requests with a reply %d, edits %d, with a known text %d, failed by the gate %d",
				len(files), replay.requests, replay.edits, replay.checked, replay.failed)
			t.Logf("client: applied %d, refused %d, no result %d", replay.applied, replay.refused, replay.noResult)
			t.Logf("wrong failures %d, failures with no result %d, missed refusals with a known text %d, more model calls %d, changed replies %d",
				replay.wrongFailures, replay.failedNoResult, replay.missedRefusals, replay.moreModelCalls, replay.changedReplies)
			if replay.changedReplies != 0 {
				t.Error("the client got another reply than the stored one")
			}
		})
	}
}

// newRequestFiles gives the request files of the runs in the folders that are not in seen, and adds them to seen.
func newRequestFiles(t *testing.T, folders string, seen map[string]bool) (files []string) {
	t.Helper()
	for _, folder := range filepath.SplitList(folders) {
		for _, line := range readLines(t, filepath.Join(folder, "runs.jsonl")) {
			var run struct {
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
				files = append(files, file)
			}
		}
	}
	return files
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
	r.reply, r.route.generations = record.Reply, nil
	r.route.log.Reset()
	response := r.route.postFrom(record.Headers["User-Agent"], record.Body)
	if response.Code != http.StatusOK {
		t.Fatalf("status %d for a stored request", response.Code)
	}
	stream := strings.HasPrefix(record.Reply, "data: ") || strings.HasPrefix(record.Reply, ": ")
	stored, sent := readClient(t, record.Reply, stream), readClient(t, response.Body.String(), stream)
	if !sameReply(sent.message, stored.message) || sent.finish != stored.finish {
		r.changedReplies++
	}
	failedCalls := gateFailures(t, r.route.log.String())
	if len(failedCalls) > 0 {
		r.moreModelCalls += len(r.route.generations) - 1
	}

	var client openai.Request
	if err := json.Unmarshal(record.Body, &client); err != nil {
		t.Fatal(err)
	}
	walk := candidates.NewWalk(client.Messages, verifier.Tools{Map: profiles.Tools, ClientRows: profiles.Compaction.ClientRows})
	for i, call := range stored.message.ToolCalls {
		check := walk.CheckEdit(call)
		walk.Deliver(call)
		if profiles.Tools.Class(call.Function.Name) == toolmap.Edit {
			r.countEdit(check.Checked, failedCalls[i+1], results[call.ID])
		}
	}
}

// gateFailures gives the numbers of the calls that the gate failed, from the log of the route.
func gateFailures(t *testing.T, log string) map[int]bool {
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
		if row.Msg == "apply check" {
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
