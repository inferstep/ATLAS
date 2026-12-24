package verifier

import (
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/shellcmd"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
	"github.com/itigges22/atlas-proxy/internal/transcript"
)

// This file gives each lost run one class: why it gave no failed check that the candidate step can use.
// docs/reports/4.0/candidate-path-v1.md registers the rules in the section "Why lost runs give no failed check".

// lostClass is the class of a run that is not delivered.
type lostClass string

const (
	complete      lostClass = "a, complete"
	clientError   lostClass = "b, client error"
	failedCheck   lostClass = "c, failed check"
	missedFailure lostClass = "d, missed failure"
	passedCheck   lostClass = "e, passed check"
	noCheck       lostClass = "f, no check after the last change"
	noChange      lostClass = "g, no change in the last turn"
)

var lostClasses = []lostClass{complete, clientError, failedCheck, missedFailure, passedCheck, noCheck, noChange}

// classOf gives the class of a lost run. The first rule that matches decides. Without a match, it gives "".
func classOf(run runEvidence) lostClass {
	switch {
	case run.GraderState == "PASS":
		return complete
	case run.Status != "ok":
		return clientError
	case run.Repaired < run.FailedChecks || run.LastState == Failed:
		return failedCheck
	case run.OpenMissed != missedCounts{}:
		return missedFailure
	case run.LastState == Passed && run.GraderState == "FAIL":
		return passedCheck
	case run.LastState == Unchecked:
		return noCheck
	case run.LastState == None:
		return noChange
	}
	return ""
}

// missedReason tells why the endpoint did not count a failed run as a failed check.
type missedReason int

const (
	hiddenStatus missedReason = iota // the command line hides the exit status of the run
	testRunner                       // no changed file is connected to the run of a test runner
	otherProgram                     // no changed file is connected to the run of another program
	reasonCount
)

// missedCounts holds one number for each missedReason.
type missedCounts [reasonCount]int

func (c *missedCounts) add(o missedCounts) {
	for reason := range c {
		c[reason] += o[reason]
	}
}

// missedFailures counts the missed failures of the open turn, and those that are still open at its end.
// A missed failure is a failed run of the program or its tests, after a file change of the turn,
// that the endpoint connects to no changed file. The next run of the turn that succeeds closes it.
func missedFailures(messages []openai.Message, tools Tools) (missed, open missedCounts) {
	start := LastTypedMessage(messages, tools.ClientRows) + 1
	history := transcript.Derive(messages[start:], transcript.AgentTurn, nil)
	for _, result := range history.Facts {
		run, ok := history.CallForResult(result)
		if !ok || result.Text == nil || tools.Map.Class(run.Name) != toolmap.Shell {
			continue
		}
		args, _ := tools.Map.CallArguments(run.Name, run.Arguments)
		evidence := shellcmd.ClassifyCommandEvidence(args.Command)
		if !evidence.Kind.Verifies() && !evidence.Masked {
			continue
		}
		if Succeeded(*result.Text, true) {
			open = missedCounts{}
			continue
		}
		untilResult := messages[:start+result.Message+1]
		changedFiles, _ := checkTurn(untilResult, tools)
		if len(changedFiles) > 0 && len(filesOfRun(untilResult, tools)) == 0 {
			reason := reasonOf(args.Command, evidence.Masked)
			missed[reason]++
			open[reason]++
		}
	}
	return missed, open
}

var testRunnerCommand = regexp.MustCompile(`\b(pytest|py\.test|unittest|jest|vitest|mocha)\b|` +
	`\b(go|npm|pnpm|yarn|bun|deno|cargo) (run )?test\b|\bnode --test\b`)

func reasonOf(command string, masked bool) missedReason {
	switch {
	case masked:
		return hiddenStatus
	case testRunnerCommand.MatchString(command):
		return testRunner
	}
	return otherProgram
}

func TestClassOfLostRun(t *testing.T) {
	change := []openai.Message{
		user("Fix the prices."),
		call("e", "edit", "path", "prices.py"), result("e", "Edit applied successfully."),
	}
	run := func(id, command, output string) []openai.Message {
		return []openai.Message{call(id, "shell", "command", command), result(id, output)}
	}
	const failure, success = "1 failed, 2 passed in 0.03s", "3 passed in 0.02s"
	plainFails := run("r1", "python3 -m pytest", failure)

	for _, test := range []struct {
		name                string
		status, graderState string
		messages            []openai.Message
		want                lostClass
		missed, open        missedCounts
	}{
		{name: "the hidden tests pass, also with a failed check", status: "ok", graderState: "PASS",
			messages: slices.Concat(change, run("r1", "pytest test_prices.py", failure)), want: complete},
		{name: "the client ended with an error", status: "infra_error", graderState: "FAIL",
			messages: change, want: clientError},
		{name: "a failed run names the test file of the changed file", status: "ok", graderState: "FAIL",
			messages: slices.Concat(change, run("r1", "pytest tests/test_prices.py", failure)), want: failedCheck},
		{name: "a failed run of the plain test runner", status: "ok", graderState: "FAIL",
			messages: slices.Concat(change, plainFails), want: missedFailure,
			missed: missedCounts{testRunner: 1}, open: missedCounts{testRunner: 1}},
		{name: "a pipe hides the exit status of the failed run", status: "ok", graderState: "FAIL",
			messages: slices.Concat(change, run("r1", "python3 -m pytest | tail", failure)), want: missedFailure,
			missed: missedCounts{hiddenStatus: 1}, open: missedCounts{hiddenStatus: 1}},
		{name: "a failed run of another program", status: "ok", graderState: "FAIL",
			messages: slices.Concat(change, run("r1", "python3 main.py", "Traceback (most recent call last):")), want: missedFailure,
			missed: missedCounts{otherProgram: 1}, open: missedCounts{otherProgram: 1}},
		{name: "a later passed run closes the missed failure", status: "ok", graderState: "FAIL",
			messages: slices.Concat(change, plainFails, run("r2", "python3 -m pytest", success)), want: noCheck,
			missed: missedCounts{testRunner: 1}},
		{name: "a failed run before the first change is not missed", status: "ok", graderState: "FAIL",
			messages: slices.Concat(change[:1], plainFails, change[1:]), want: noCheck},
		{name: "a failed command that runs no program is not missed", status: "ok", graderState: "FAIL",
			messages: slices.Concat(change, run("r1", "cat notes.txt", "cat: notes.txt: No such file or directory")), want: noCheck},
		{name: "the check passes but the hidden tests fail", status: "ok", graderState: "FAIL",
			messages: slices.Concat(change, run("r1", "pytest test_prices.py", success)), want: passedCheck},
		{name: "the check passes and the hidden tests gave no result", status: "ok", graderState: "INDETERMINATE",
			messages: slices.Concat(change, run("r1", "pytest test_prices.py", success)), want: ""},
		{name: "no file changed", status: "ok", graderState: "FAIL",
			messages: slices.Concat(change[:1], plainFails), want: noChange},
	} {
		evidence := runEvidence{Status: test.status, GraderState: test.graderState, LastState: CheckedState(test.messages, openCode)}
		evidence.addTurn(test.messages, openCode)
		if got := classOf(evidence); got != test.want {
			t.Errorf("%s: got class %q, want %q", test.name, got, test.want)
		}
		if evidence.Missed != test.missed || evidence.OpenMissed != test.open {
			t.Errorf("%s: got missed %v and open %v, want %v and %v",
				test.name, evidence.Missed, evidence.OpenMissed, test.missed, test.open)
		}
	}
}

// The synthetic round has one delivered run and three lost runs.
func TestLostRunsByClassOnSyntheticRound(t *testing.T) {
	_, runs := replayArm(t, "testdata/round", "", openCode)
	classes := lostRunsByClass(t, runs)
	if len(classes) != 3 || len(classes[clientError]) != 1 || len(classes[failedCheck]) != 1 || len(classes[noChange]) != 1 {
		t.Fatalf("got %+v, want one run each with a client error, a failed check and no change", classes)
	}
	logLostRuns(t, "synthetic", runs)
}

// TestLostRunClasses counts the classes of the lost runs of the endpoint arm of the Level 1 check
// and of the count on the 12 new tasks. The SHA-256 values are those of the two replays in replay_test.go.
func TestLostRunClasses(t *testing.T) {
	level1, newTasks := os.Getenv("ATLAS_LEVEL1_ROUND"), os.Getenv("ATLAS_NEW_TASKS_COUNT")
	if level1 == "" || newTasks == "" {
		t.Skip("set ATLAS_LEVEL1_ROUND and ATLAS_NEW_TASKS_COUNT to read the private records of both inputs")
	}
	tools := openCode
	tools.ClientRows = profiles.Compaction.ClientRows // as the endpoint sets it
	_, firstRuns := replayArm(t, filepath.Join(level1, "b"), "592268ac052c1b346e3f544d830d660e44cf3be7aca6f2ac8b6611858529aec7", tools)
	_, newRuns := replayArm(t, newTasks, "e136ac0fdd5a3089f614e683c888770c686a1923bf86928a0010dda9d4a634e9", tools)
	logLostRuns(t, "24 first tasks", firstRuns)
	logLostRuns(t, "12 new tasks", newRuns)
	logLostRuns(t, "both inputs", slices.Concat(firstRuns, newRuns))
}

// lostRunsByClass groups the runs that are not delivered. A lost run with no class stops the test.
func lostRunsByClass(t *testing.T, runs []runEvidence) map[lostClass][]runEvidence {
	t.Helper()
	classes := map[lostClass][]runEvidence{}
	for _, run := range runs {
		if run.Delivered {
			continue
		}
		class := classOf(run)
		if class == "" {
			t.Fatalf("a lost run has no class: last state %s, hidden tests %q", run.LastState, run.GraderState)
		}
		classes[class] = append(classes[class], run)
	}
	return classes
}

// logLostRuns logs totals only. A task name is private.
func logLostRuns(t *testing.T, label string, runs []runEvidence) {
	t.Helper()
	classes := lostRunsByClass(t, runs)
	for _, class := range lostClasses {
		ends := map[string]int{}
		for _, run := range classes[class] {
			ends[run.Stop]++
		}
		t.Logf("%s: class %s: runs %d, tasks %d, by end %v", label, class, len(classes[class]), taskCount(classes[class]), ends)
	}
	t.Logf("%s: N, the tasks with a run in class c or d: %d", label,
		taskCount(slices.Concat(classes[failedCheck], classes[missedFailure])))

	lost := where(runs, func(r runEvidence) bool { return !r.Delivered })
	var missed, open missedCounts
	for _, run := range lost {
		missed.add(run.Missed)
		open.add(run.OpenMissed)
	}
	for reason, name := range []string{"hidden exit status", "no changed file, test runner", "no changed file, other program"} {
		inClassD := where(classes[missedFailure], func(r runEvidence) bool { return r.OpenMissed[reason] > 0 })
		t.Logf("%s: missed failures, %s: %d, closed by a later run %d, open in class d: runs %d, tasks %d",
			label, name, missed[reason], missed[reason]-open[reason], len(inClassD), taskCount(inClassD))
	}
	notConnected := where(classes[missedFailure], func(r runEvidence) bool {
		return r.OpenMissed[testRunner] > 0 || r.OpenMissed[otherProgram] > 0
	})
	t.Logf("%s: no changed file, both parts, open in class d: runs %d, tasks %d", label, len(notConnected), taskCount(notConnected))

	anyFailure := where(lost, func(r runEvidence) bool { return r.FailedChecks > 0 || r.Missed != missedCounts{} })
	t.Logf("%s: upper number, the tasks with a failed check or a missed failure, repaired or not: %d", label, taskCount(anyFailure))
}
