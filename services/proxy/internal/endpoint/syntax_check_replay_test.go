package endpoint

import (
	"encoding/json"
	"os"
	"path"
	"regexp"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
)

// syntaxReplay is the replay with the parse check on.
type syntaxReplay struct {
	route                                    *storedRoute
	requests, moreModelCalls, changedReplies int
	writes, codeWrites, parsed, failed       int
	proofs                                   map[string]int // The failed bodies by what the client showed later.
}

// TestSyntaxCheckReplay is the harm replay of the parse check (docs/reports/4.0/apply-gate.md) on private records.
// ATLAS_SYNTAX_REPLAY_FIT and ATLAS_SYNTAX_REPLAY_FRESH name the folders of the runs, and each folder has a runs.jsonl.
// ATLAS_SYNTAX_REPLAY_V3 is the address of a V3 service on Python 3.13, and ATLAS_SYNTAX_REPLAY_KEY is its token.
// A run counts one time, and a run of the first group does not count in the second one. The test prints only counts.
func TestSyntaxCheckReplay(t *testing.T) {
	if os.Getenv("ATLAS_SYNTAX_REPLAY_FIT") == "" {
		t.Skip("ATLAS_SYNTAX_REPLAY_FIT names no folder")
	}
	service := os.Getenv("ATLAS_SYNTAX_REPLAY_V3")
	if service == "" {
		t.Fatal("ATLAS_SYNTAX_REPLAY_V3 gives no address of a V3 service")
	}
	seen := map[string]bool{}
	for _, group := range []string{"ATLAS_SYNTAX_REPLAY_FIT", "ATLAS_SYNTAX_REPLAY_FRESH"} {
		runs := newRuns(t, os.Getenv(group), seen)
		t.Run(group, func(t *testing.T) {
			t.Parallel()
			replay := &syntaxReplay{proofs: map[string]int{}, route: newStoredRoute(t, ChatCompletions{
				FormChecks: true, SyntaxCheck: true, V3URL: service, V3Key: os.Getenv("ATLAS_SYNTAX_REPLAY_KEY")})}
			for _, run := range runs {
				replay.sendRun(t, readLines(t, run.requestsFile))
			}
			t.Logf("runs %d, requests with a reply %d, whole-file writes %d, of a code file %d, parsed %d, not checked %d, failed %d",
				len(runs), replay.requests, replay.writes, replay.codeWrites, replay.parsed, replay.writes-replay.parsed, replay.failed)
			t.Logf("failed bodies by proof %v, more model calls %d, changed replies %d", replay.proofs, replay.moreModelCalls, replay.changedReplies)
			if replay.changedReplies != 0 {
				t.Error("the client got another reply than the stored one")
			}
		})
	}
}

// sendRun sends the requests of one run, and then looks for the proof of each failed body in the later calls of the run.
func (r *syntaxReplay) sendRun(t *testing.T, lines [][]byte) {
	records, results := clientRequests(t, lines)
	var calls []openai.ToolCall
	var failed []int // Positions in calls.
	for _, record := range records {
		stored, changed := r.route.send(t, record)
		r.requests++
		if changed {
			r.changedReplies++
		}
		log := r.route.log.String()
		if strings.Contains(log, "parse request failed") {
			t.Fatal("the V3 service did not answer a parse request")
		}
		failedInReply := failedCalls(t, log, "body does not parse")
		if len(failedInReply) > 0 {
			r.moreModelCalls += len(r.route.generations) - 1
		}
		r.countWrites(t, stored.message.ToolCalls, log)
		for i := range stored.message.ToolCalls {
			if failedInReply[i+1] {
				failed = append(failed, len(calls)+i)
			}
		}
		calls = append(calls, stored.message.ToolCalls...)
	}
	r.failed += len(failed)
	for _, position := range failed {
		r.proofs[proofOfFailure(calls[position:], results)]++
	}
}

// countWrites adds the writes of a reply and the counts of its first check. The check of its repair writes the same row again.
func (r *syntaxReplay) countWrites(t *testing.T, calls []openai.ToolCall, log string) {
	for _, call := range calls {
		if profiles.Tools.Class(call.Function.Name) == toolmap.Write {
			r.writes++
		}
	}
	for line := range strings.Lines(log) {
		var row struct {
			Msg             string
			Written, Parsed int
		}
		if err := json.Unmarshal([]byte(line), &row); err != nil {
			t.Fatal(err)
		}
		if row.Msg == "syntax check" {
			r.codeWrites += row.Written
			r.parsed += row.Parsed
			return
		}
	}
}

var (
	syntaxErrorResult = regexp.MustCompile(`SyntaxError|IndentationError|TabError`)
	pythonCommand     = regexp.MustCompile(`\b(python[0-9.]*|pytest)\b`)
)

// proofOfFailure looks at the calls after calls[0], a write that failed the check, until the next change of its file.
// A result with a syntax error confirms the failure. A Python command that names the file and shows no syntax error makes it a wrong failure.
func proofOfFailure(calls []openai.ToolCall, results map[string]string) string {
	written, _ := profiles.Tools.CallArguments(calls[0].Function.Name, calls[0].Function.Arguments)
	file := path.Base(written.Path)
	module := regexp.MustCompile(`\b` + regexp.QuoteMeta(strings.TrimSuffix(file, ".py")) + `\b`)
	for _, call := range calls[1:] {
		args, err := profiles.Tools.CallArguments(call.Function.Name, call.Function.Arguments)
		if err != nil {
			continue
		}
		class, result := profiles.Tools.Class(call.Function.Name), results[call.ID]
		switch {
		case (class == toolmap.Write || class == toolmap.Edit) && path.Base(args.Path) == file:
			return "not confirmed: changed before a use"
		case class != toolmap.Shell || result == "":
		case syntaxErrorResult.MatchString(result) && strings.Contains(result, file):
			return "confirmed"
		case pythonCommand.MatchString(args.Command) && module.MatchString(args.Command):
			return "wrong failure"
		}
	}
	return "not confirmed: no later use"
}

func TestProofOfFailure(t *testing.T) {
	broken := write("call_0", "/work/total.py", brokenTotal)
	run := call("call_1", "shell", `{"command":"python3 total.py"}`)
	for _, tc := range []struct {
		name   string
		later  []openai.ToolCall
		result string // The result of the call call_1.
		want   string
	}{
		{"the command shows the syntax error", []openai.ToolCall{run}, `File "/work/total.py", line 4 SyntaxError: expected ':'`, "confirmed"},
		{"the command runs the file", []openai.ToolCall{run}, "15", "wrong failure"},
		{"another file has the syntax error", []openai.ToolCall{run}, `File "/work/sum.py", line 4 SyntaxError: expected ':'`, "wrong failure"},
		{"a write comes first", []openai.ToolCall{write("call_2", "total.py", modelTotal), run}, "15", "not confirmed: changed before a use"},
		{"the command only reads the file", []openai.ToolCall{call("call_1", "shell", `{"command":"cat total.py"}`)}, "15", "not confirmed: no later use"},
		{"the run ends", nil, "", "not confirmed: no later use"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			got := proofOfFailure(append([]openai.ToolCall{broken}, tc.later...), map[string]string{"call_1": tc.result})

			if got != tc.want {
				t.Errorf("got %q, want %q", got, tc.want)
			}
		})
	}
}
