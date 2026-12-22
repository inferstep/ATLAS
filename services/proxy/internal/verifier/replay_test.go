package verifier

import (
	"bufio"
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/transcript"
)

// TestCheckedRunReplay replays the checked-state rule on arms A, B and C of the replacement round of Phase 0.
// docs/reports/4.0/checked-run-replay.md registers the inputs, the rule and the counts.
func TestCheckedRunReplay(t *testing.T) {
	round := os.Getenv("ATLAS_PHASE0_ROUND")
	if round == "" {
		t.Skip("set ATLAS_PHASE0_ROUND to replay the private Phase 0 round")
	}
	arms := []struct{ name, runsSHA string }{
		{"A", "9a3f17e63907f4b0a29b0034f17ff5ddcf1ecf280c53eb71d898fbeabe09d587"},
		{"B", "dba971b25678053ce675029dc0db1d7ff288583af390b61cdca7854f57625923"},
		{"C", "f3d84c6d0a195350657c87ee7d9f872320d78c83364c56abc072d8ccc08b1bc0"},
	}
	var pooled replayCounts
	for _, arm := range arms {
		counts, _ := replayArm(t, filepath.Join(round, arm.name), arm.runsSHA, openCode)
		logCounts(t, "arm "+arm.name, counts)
		pooled.add(counts)
	}
	logCounts(t, "pooled", pooled)
}

// TestCheckedRunReplayLevel1 replays the checked-state rule on both arms of the Level 1 check, and counts
// the last state and the failed checks of each run against its delivery.
// docs/reports/4.0/client-evidence-count.md registers the inputs, the definitions and the counts.
func TestCheckedRunReplayLevel1(t *testing.T) {
	round := os.Getenv("ATLAS_LEVEL1_ROUND")
	if round == "" {
		t.Skip("set ATLAS_LEVEL1_ROUND to replay the private records of the Level 1 check")
	}
	tools := openCode
	tools.ClientRows = profiles.Compaction.ClientRows // as the endpoint sets it
	arms := []struct{ name, runsSHA string }{
		{"a", "c0f8f084355e392e77878ee19a7bc64878e9f106e7f08ce137b70a9824569c55"},
		{"b", "592268ac052c1b346e3f544d830d660e44cf3be7aca6f2ac8b6611858529aec7"},
	}
	var pooled replayCounts
	var pooledRuns []runEvidence
	for _, arm := range arms {
		counts, runs := replayArm(t, filepath.Join(round, arm.name), arm.runsSHA, tools)
		logCounts(t, "arm "+arm.name, counts)
		logRuns(t, "arm "+arm.name, runs)
		pooled.add(counts)
		pooledRuns = append(pooledRuns, runs...)
	}
	logCounts(t, "pooled", pooled)
	logRuns(t, "pooled", pooledRuns)
}

// TestCheckedRunReplayNewTasks counts the client evidence of the 36 runs on the 12 new tasks of the development split.
// docs/reports/4.0/candidate-path-v1.md has the rule of this count in its first amendment.
func TestCheckedRunReplayNewTasks(t *testing.T) {
	folder := os.Getenv("ATLAS_NEW_TASKS_COUNT")
	if folder == "" {
		t.Skip("set ATLAS_NEW_TASKS_COUNT to replay the private records of the count on the new tasks")
	}
	tools := openCode
	tools.ClientRows = profiles.Compaction.ClientRows // as the endpoint sets it
	counts, runs := replayArm(t, folder, "e136ac0fdd5a3089f614e683c888770c686a1923bf86928a0010dda9d4a634e9", tools)
	logCounts(t, "new tasks", counts)
	logRuns(t, "new tasks", runs)
}

// The synthetic round has four runs. The first has two turns and changes and checks shapes.py: a failed check, then a repair.
// The second has two client sessions. The third starts with a client summary and has a false and an ungraded firing.
// The fourth has a failed check with no repair when the call limit stops it, and its record has a grader_state.
func TestCheckedRunReplayOnSyntheticRound(t *testing.T) {
	got, runs := replayArm(t, "testdata/round", "", openCode)
	want := replayCounts{
		WorkRequests: 10, ClientResults: 8, ClientSummaries: 2, SharedFolderRuns: 1, Turns: 4, Eligible: 1, Covered: 1,
		Firings:      grades{Correct: 2, False: 1, Missing: 1},
		Ends:         grades{Correct: 1, False: 1},
		TestFirings:  grades{Correct: 1},
		OtherFirings: grades{Correct: 1, False: 1, Missing: 1},
		FailedStates: grades{False: 2},
	}
	if got != want {
		t.Fatalf("got %+v\nwant %+v", got, want)
	}
	logCounts(t, "synthetic", got)

	wantRuns := []runEvidence{
		{Task: "task-1", SessionScript: true, ClientEnded: true, Stop: "client_ended", Status: "ok", Delivered: true, LastState: None, FailedChecks: 1, Repaired: 1},
		{Task: "task-2", ClientEnded: true, Stop: "client_ended", Status: "ok", Delivered: false, LastState: None},
		{Task: "task-3", ClientEnded: true, Stop: "client_ended", Status: "infra_error", Delivered: false, LastState: Passed},
		{Task: "task-4", ClientEnded: false, Stop: "call_limit", Status: "ok", Delivered: false, LastState: Failed, FailedChecks: 1, Repaired: 0},
	}
	if !slices.Equal(runs, wantRuns) {
		t.Fatalf("got %+v\nwant %+v", runs, wantRuns)
	}
	logRuns(t, "synthetic", runs)
}

// Two runs of the first task and one run of the second task count. The runs of the other tasks do not count.
func TestTasksOfUnrepairedLosses(t *testing.T) {
	losses := unrepairedLosses([]runEvidence{
		{Task: "first", FailedChecks: 1},
		{Task: "first", FailedChecks: 2, Repaired: 1},
		{Task: "second", FailedChecks: 1},
		{Task: "delivered", Delivered: true, FailedChecks: 1},
		{Task: "repaired", FailedChecks: 1, Repaired: 1},
		{Task: "no failed check"},
	})
	if len(losses) != 3 || taskCount(losses) != 2 {
		t.Fatalf("got %d runs of %d tasks, want 3 runs of 2 tasks", len(losses), taskCount(losses))
	}
}

// One run of the tests fails for a.py and b.py. Only a later pass of both files repairs that failed check.
func TestRepairedChecks(t *testing.T) {
	failedCheck := []openai.Message{
		user("Fix both files."),
		call("w1", "write", "path", "a.py"), result("w1", "Wrote file successfully."),
		call("w2", "write", "path", "b.py"), result("w2", "Wrote file successfully."),
		call("r1", "shell", "command", "python3 a.py && python3 b.py"), result("r1", "Traceback (most recent call last):"),
	}
	passA := []openai.Message{call("r2", "shell", "command", "python3 a.py"), result("r2", "done")}
	passB := []openai.Message{call("r3", "shell", "command", "python3 b.py"), result("r3", "done")}
	for _, test := range []struct {
		name     string
		messages []openai.Message
		want     int
	}{
		{"no later run", failedCheck, 0},
		{"one file passes later", slices.Concat(failedCheck, passA), 0},
		{"both files pass later", slices.Concat(failedCheck, passA, passB), 1},
		{"both files pass in the next turn", slices.Concat(failedCheck, []openai.Message{user("Go on.")}, passA, passB), 0},
	} {
		if got := repairedChecks(test.messages, openCode); got != test.want {
			t.Errorf("%s: got %d repaired checks, want %d", test.name, got, test.want)
		}
	}
}

func TestStateAgrees(t *testing.T) {
	for _, test := range []struct {
		state, check string
		want         bool
	}{
		{`"PASS"`, "pass", true},
		{`"FAIL"`, "fail", true},
		{`"INDETERMINATE"`, "grader_error", true},
		{`"UNCHECKED"`, "", true},
		{`"PASS"`, "fail", false},
		{`"PASS"`, "", false},
		{`"UNCHECKED"`, "pass", false},
		{`"OTHER"`, "", false},
		{`null`, "", false},
	} {
		if got := stateAgrees(json.RawMessage(test.state), test.check); got != test.want {
			t.Errorf("state %s with check %q: got %v, want %v", test.state, test.check, got, test.want)
		}
	}
}

// grades counts requests by their arrival check: PASS is correct, FAIL is false, and anything else is a missing grade.
type grades struct{ Correct, False, Missing int }

func (g *grades) add(check string) {
	switch check {
	case "pass":
		g.Correct++
	case "fail":
		g.False++
	default:
		g.Missing++
	}
}

type replayCounts struct {
	WorkRequests, ClientResults, ClientSummaries, SharedFolderRuns, Turns, Eligible, Covered int
	Firings, Ends, TestFirings, OtherFirings, FailedStates                                   grades
}

func (c *replayCounts) add(o replayCounts) {
	c.WorkRequests += o.WorkRequests
	c.ClientResults += o.ClientResults
	c.ClientSummaries += o.ClientSummaries
	c.SharedFolderRuns += o.SharedFolderRuns
	c.Turns += o.Turns
	c.Eligible += o.Eligible
	c.Covered += o.Covered
	for _, pair := range []struct{ to, from *grades }{
		{&c.Firings, &o.Firings}, {&c.Ends, &o.Ends}, {&c.TestFirings, &o.TestFirings},
		{&c.OtherFirings, &o.OtherFirings}, {&c.FailedStates, &o.FailedStates},
	} {
		pair.to.Correct += pair.from.Correct
		pair.to.False += pair.from.False
		pair.to.Missing += pair.from.Missing
	}
}

type workRecord struct {
	Kind    string `json:"kind"`
	Session string `json:"session"`
	Body    struct {
		Messages []openai.Message `json:"messages"`
	} `json:"body"`
	Observed struct {
		Check       string          `json:"check"`
		GraderState json.RawMessage `json:"grader_state"`
	} `json:"observed"`
}

// runEvidence is what one run shows: its delivery, the checked state at its last work request and its failed checks.
type runEvidence struct {
	Task          string // private in a real round: a log gives only the number of tasks
	SessionScript bool   // the task has more than one user message, and the state covers only the last one
	ClientEnded   bool   // without this, the last client result can be missing
	Stop          string // what ended the run: the client or a limit
	Status        string // "ok", or an error of the client or the harness
	GraderState   string // the result of the hidden tests at the end of the run
	Delivered     bool
	LastState     State
	FailedChecks  int
	Repaired      int          // the failed checks whose files all pass a later check of the same turn
	Missed        missedCounts // the missed failures (lost_runs_test.go)
	OpenMissed    missedCounts // the missed failures that no later run of the same turn closed
}

// addTurn adds the failed checks and the missed failures of one turn. The messages are those of its last work request.
func (e *runEvidence) addTurn(messages []openai.Message, tools Tools) {
	e.FailedChecks += len(FailedChecks(messages, tools))
	e.Repaired += repairedChecks(messages, tools)
	missed, open := missedFailures(messages, tools)
	e.Missed.add(missed)
	e.OpenMissed.add(open)
}

// replayArm reads one arm folder: runs.jsonl and the request files that it names. It counts the requests
// and gives the evidence of each run. An empty runsSHA skips the check of runs.jsonl.
func replayArm(t *testing.T, folder, runsSHA string, tools Tools) (replayCounts, []runEvidence) {
	t.Helper()
	manifest, err := os.ReadFile(filepath.Join(folder, "runs.jsonl"))
	if err != nil {
		t.Fatal(err)
	}
	if digest := sha256.Sum256(manifest); runsSHA != "" && hex.EncodeToString(digest[:]) != runsSHA {
		t.Fatalf("%s: runs.jsonl is not the registered file", filepath.Base(folder))
	}
	var counts replayCounts
	var runs []runEvidence
	for _, line := range bytes.Split(bytes.TrimSpace(manifest), []byte("\n")) {
		var run struct {
			Task         string `json:"task"`
			RequestsFile string `json:"requests_file"`
			Messages     int    `json:"messages"`
			Stop         string `json:"stop"`
			Status       string `json:"status"`
			Grade        string `json:"grade"`
			GraderState  string `json:"grader_state"`
		}
		if err := json.Unmarshal(line, &run); err != nil || run.Task == "" || !filepath.IsLocal(run.RequestsFile) {
			t.Fatal("invalid run row")
		}
		work := readWork(t, filepath.Join(folder, run.RequestsFile))
		evidence := runEvidence{
			Task:          run.Task,
			SessionScript: run.Messages > 1,
			ClientEnded:   run.Stop == "client_ended",
			Stop:          run.Stop,
			Status:        run.Status,
			GraderState:   run.GraderState,
			Delivered:     run.Status == "ok" && run.Grade == "pass", // delivered() in scripts/eval/phase0_compare.py
			LastState:     CheckedState(work[len(work)-1].Body.Messages, tools),
		}
		for _, messages := range lastOfEachTurn(work, tools) {
			evidence.addTurn(messages, tools)
		}
		runs = append(runs, evidence)
		if sessionCount(work) > 1 {
			counts.SharedFolderRuns++ // another client session worked in the same folder
			continue
		}
		countRun(work, tools, &counts)
	}
	return counts, runs
}

// lastOfEachTurn gives the messages of the last work request of each turn: they hold each client result of the turn.
func lastOfEachTurn(work []workRecord, tools Tools) map[string][]openai.Message {
	turns := map[string][]openai.Message{}
	for _, record := range work {
		turns[record.Session+" "+turnKey(record.Body.Messages, tools)] = record.Body.Messages
	}
	return turns
}

// repairedChecks counts the failed checks of the open turn that are repaired:
// each file that failed there later has a passed deciding run in the same turn.
func repairedChecks(messages []openai.Message, tools Tools) int {
	repaired := 0
	for _, index := range FailedChecks(messages, tools) {
		files := filesOfRun(messages[:index+1], tools)
		for end := index + 2; end <= len(messages); end++ {
			checks, _ := checkTurn(messages[:end], tools)
			files = slices.DeleteFunc(files, func(file string) bool { return checks[file] != nil && checks[file].passed })
		}
		if len(files) == 0 {
			repaired++
		}
	}
	return repaired
}

// filesOfRun gives the changed files that the check run covers whose client result is the last message.
func filesOfRun(messages []openai.Message, tools Tools) []string {
	history := transcript.Derive(messages, transcript.AgentTurn, nil)
	run, _ := history.CallForResult(history.Facts[len(history.Facts)-1])
	checks, _ := checkTurn(messages, tools)
	for file := range checks {
		checks[file] = nil // Forget each earlier run, so that only the files of this run have one.
	}
	args, _ := tools.Map.CallArguments(run.Name, run.Arguments)
	checks.addRun(args.Command, false)
	var files []string
	for file, coveringRun := range checks {
		if coveringRun != nil {
			files = append(files, file)
		}
	}
	return files
}

func readWork(t *testing.T, path string) []workRecord {
	t.Helper()
	file, err := os.Open(path)
	if err != nil {
		t.Fatal(err)
	}
	defer file.Close()
	var work []workRecord
	lines := bufio.NewScanner(file)
	lines.Buffer(nil, 64<<20)
	for lines.Scan() {
		var record workRecord
		if err := json.Unmarshal(lines.Bytes(), &record); err != nil {
			t.Fatal("invalid request row")
		}
		if state := record.Observed.GraderState; state != nil && !stateAgrees(state, record.Observed.Check) {
			t.Fatal("a grader_state disagrees with the recorded check")
		}
		if record.Kind == "work" {
			work = append(work, record)
		}
	}
	if err := lines.Err(); err != nil {
		t.Fatal(err)
	}
	return work
}

// stateAgrees reports whether a grader_state and the old verdict of the same check say the same,
// as read_grader_state in scripts/eval/grading.py pairs them. UNCHECKED has no verdict: it is a missing grade.
func stateAgrees(state json.RawMessage, check string) bool {
	switch string(state) {
	case `"PASS"`:
		return check == "pass"
	case `"FAIL"`:
		return check == "fail"
	case `"INDETERMINATE"`:
		return check == "grader_error"
	case `"UNCHECKED"`:
		return check == ""
	}
	return false
}

func sessionCount(work []workRecord) int {
	sessions := map[string]bool{}
	for _, record := range work {
		sessions[record.Session] = true
	}
	return len(sessions)
}

// turnEnd is what the replay knows of one turn: whether it is eligible, and the arrival check of its end.
type turnEnd struct {
	eligible bool
	ended    bool
	check    string
}

// countRun counts the work requests of one client session in their order.
func countRun(work []workRecord, tools Tools, counts *replayCounts) {
	var turns []*turnEnd
	lastKey := ""
	for _, record := range work {
		messages := record.Body.Messages
		counts.WorkRequests++
		if startsWithClientSummary(messages) {
			counts.ClientSummaries++
		}
		if key := turnKey(messages, tools); key != lastKey {
			turns = append(turns, &turnEnd{})
			lastKey = key
		}
		if len(messages) > 0 && messages[len(messages)-1].Role == "tool" {
			countClientResult(messages, tools, record.Observed.Check, turns[len(turns)-1], counts)
		}
	}
	counts.Turns += len(turns)
	for _, turn := range turns {
		if turn.eligible {
			counts.Eligible++
		}
		if turn.eligible && turn.check == "pass" {
			counts.Covered++
		}
	}
}

// turnKey is the same for the requests of one turn: the place and the content of the last typed user message.
func turnKey(messages []openai.Message, tools Tools) string {
	last := LastTypedMessage(messages, tools.ClientRows)
	if last < 0 {
		return "no user message"
	}
	return fmt.Sprint(last, " ", string(messages[last].Content))
}

// countClientResult counts one client-result request with the arrival check of its folder.
func countClientResult(messages []openai.Message, tools Tools, check string, turn *turnEnd, counts *replayCounts) {
	counts.ClientResults++
	turn.eligible = turn.eligible || check == "pass"
	checks, _ := checkTurn(messages, tools)
	switch checks.state() {
	case Failed:
		counts.FailedStates.add(check)
	case Passed:
		counts.Firings.add(check)
		if allByTest(checks) {
			counts.TestFirings.add(check)
		} else {
			counts.OtherFirings.add(check)
		}
		if !turn.ended {
			turn.ended, turn.check = true, check
			counts.Ends.add(check)
		}
	}
}

// allByTest reports whether each deciding run reaches its file through a test file or a test runner.
func allByTest(checks turnChecks) bool {
	for _, run := range checks {
		if !run.byTest {
			return false
		}
	}
	return true
}

// startsWithClientSummary reports whether the first user message is the summary that OpenCode writes
// when it compacts a session (user_kind "checkpoint" in scripts/research/client_results.py).
func startsWithClientSummary(messages []openai.Message) bool {
	for _, message := range messages {
		if message.Role == "user" {
			var text string
			return json.Unmarshal(message.Content, &text) == nil && strings.HasPrefix(text, "<conversation-checkpoint>")
		}
	}
	return false
}

func logCounts(t *testing.T, label string, c replayCounts) {
	t.Helper()
	t.Logf("%s: work requests %d, client-result requests %d, first user message is a client summary %d, runs out (another client session) %d",
		label, c.WorkRequests, c.ClientResults, c.ClientSummaries, c.SharedFolderRuns)
	t.Logf("%s: firings %+v, correct of gradable %s", label, c.Firings, share(c.Firings.Correct, c.Firings.Correct+c.Firings.False))
	t.Logf("%s: firings by a test %+v, by another run %+v", label, c.TestFirings, c.OtherFirings)
	t.Logf("%s: turns %d, ends %+v, correct of gradable %s", label, c.Turns, c.Ends, share(c.Ends.Correct, c.Ends.Correct+c.Ends.False))
	t.Logf("%s: eligible turns %d, covered turns %d, covered of eligible %s", label, c.Eligible, c.Covered, share(c.Covered, c.Eligible))
	t.Logf("%s: failed states at client results %+v", label, c.FailedStates)
}

func logRuns(t *testing.T, label string, runs []runEvidence) {
	t.Helper()
	logLastStates(t, label, runs)
	logFailedChecks(t, label, runs)
}

// logLastStates logs the last state of each run against its delivery, for all runs and for the groups that the registration shows apart.
func logLastStates(t *testing.T, label string, runs []runEvidence) {
	t.Helper()
	for _, group := range []struct {
		name string
		runs []runEvidence
	}{
		{"all runs", runs},
		{"one user message, client ended", where(runs, func(r runEvidence) bool { return !r.SessionScript && r.ClientEnded })},
		{"one user message, not ended by the client", where(runs, func(r runEvidence) bool { return !r.SessionScript && !r.ClientEnded })},
		{"session script, client ended", where(runs, func(r runEvidence) bool { return r.SessionScript && r.ClientEnded })},
		{"session script, not ended by the client", where(runs, func(r runEvidence) bool { return r.SessionScript && !r.ClientEnded })},
	} {
		for _, state := range []State{None, Unchecked, Passed, Failed} {
			inState := where(group.runs, func(r runEvidence) bool { return r.LastState == state })
			delivered := len(where(inState, isDelivered))
			t.Logf("%s, %s: last state %s: delivered %d, not delivered %d", label, group.name, state, delivered, len(inState)-delivered)
		}
	}
}

// logFailedChecks logs the repair of the failed checks, the delivery of the runs that have them, and the largest gain.
func logFailedChecks(t *testing.T, label string, runs []runEvidence) {
	t.Helper()
	failed, repaired := 0, 0
	for _, run := range runs {
		failed += run.FailedChecks
		repaired += run.Repaired
	}
	t.Logf("%s: failed checks repaired %s", label, share(repaired, failed))

	noFailure := where(runs, func(r runEvidence) bool { return r.FailedChecks == 0 })
	allRepaired := where(runs, func(r runEvidence) bool { return r.FailedChecks > 0 && r.Repaired == r.FailedChecks })
	notRepaired := where(runs, func(r runEvidence) bool { return r.Repaired < r.FailedChecks })
	t.Logf("%s: delivered runs with no failed check %s", label, share(len(where(noFailure, isDelivered)), len(noFailure)))
	t.Logf("%s: delivered runs with each failed check repaired %s", label, share(len(where(allRepaired, isDelivered)), len(allRepaired)))
	t.Logf("%s: delivered runs with a failed check not repaired %s", label, share(len(where(notRepaired, isDelivered)), len(notRepaired)))

	gain := unrepairedLosses(runs)
	endFailed := where(runs, func(r runEvidence) bool { return !r.Delivered && r.LastState == Failed })
	t.Logf("%s: largest gain, runs not delivered with a failed check not repaired %s", label, share(len(gain), len(runs)))
	t.Logf("%s: different tasks of these runs %d", label, taskCount(gain))
	t.Logf("%s: runs not delivered with the last state failed %s", label, share(len(endFailed), len(runs)))
}

// unrepairedLosses gives the runs that are not delivered and have a failed check with no repair.
func unrepairedLosses(runs []runEvidence) []runEvidence {
	return where(runs, func(r runEvidence) bool { return !r.Delivered && r.Repaired < r.FailedChecks })
}

func taskCount(runs []runEvidence) int {
	tasks := map[string]bool{}
	for _, run := range runs {
		tasks[run.Task] = true
	}
	return len(tasks)
}

func isDelivered(run runEvidence) bool { return run.Delivered }

func where(runs []runEvidence, has func(runEvidence) bool) []runEvidence {
	return slices.DeleteFunc(slices.Clone(runs), func(run runEvidence) bool { return !has(run) })
}

// share gives k of n with its 95% Wilson interval.
func share(k, n int) string {
	if n == 0 {
		return "0 of 0"
	}
	const z = 1.96
	p, size := float64(k)/float64(n), float64(n)
	centre := (p + z*z/(2*size)) / (1 + z*z/size)
	half := z * math.Sqrt(p*(1-p)/size+z*z/(4*size*size)) / (1 + z*z/size)
	return fmt.Sprintf("%d of %d = %.3f [%.3f, %.3f]", k, n, p, centre-half, centre+half)
}
