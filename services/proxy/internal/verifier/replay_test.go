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
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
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
		counts := replayArm(t, filepath.Join(round, arm.name), arm.runsSHA)
		logCounts(t, "arm "+arm.name, counts)
		pooled.add(counts)
	}
	logCounts(t, "pooled", pooled)
}

// The synthetic round has three runs. The first has two turns and changes and checks shapes.py.
// The second has two client sessions. The third starts with a client summary and has a false and an ungraded firing.
func TestCheckedRunReplayOnSyntheticRound(t *testing.T) {
	got := replayArm(t, "testdata/round", "")
	want := replayCounts{
		WorkRequests: 9, ClientResults: 7, ClientSummaries: 2, SharedFolderRuns: 1, Turns: 3, Eligible: 1, Covered: 1,
		Firings:      grades{Correct: 2, False: 1, Missing: 1},
		Ends:         grades{Correct: 1, False: 1},
		TestFirings:  grades{Correct: 1},
		OtherFirings: grades{Correct: 1, False: 1, Missing: 1},
		FailedStates: grades{False: 1},
	}
	if got != want {
		t.Fatalf("got %+v\nwant %+v", got, want)
	}
	logCounts(t, "synthetic", got)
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

// replayArm counts one arm folder: runs.jsonl and the request files that it names.
// An empty runsSHA skips the check of runs.jsonl.
func replayArm(t *testing.T, folder, runsSHA string) replayCounts {
	t.Helper()
	manifest, err := os.ReadFile(filepath.Join(folder, "runs.jsonl"))
	if err != nil {
		t.Fatal(err)
	}
	if digest := sha256.Sum256(manifest); runsSHA != "" && hex.EncodeToString(digest[:]) != runsSHA {
		t.Fatalf("%s: runs.jsonl is not the registered file", filepath.Base(folder))
	}
	var counts replayCounts
	for _, line := range bytes.Split(bytes.TrimSpace(manifest), []byte("\n")) {
		var run struct {
			RequestsFile string `json:"requests_file"`
		}
		if err := json.Unmarshal(line, &run); err != nil || !filepath.IsLocal(run.RequestsFile) {
			t.Fatal("invalid run row")
		}
		work := readWork(t, filepath.Join(folder, run.RequestsFile))
		if sessionCount(work) > 1 {
			counts.SharedFolderRuns++ // another client session worked in the same folder
			continue
		}
		countRun(work, &counts)
	}
	return counts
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
		if record.Observed.GraderState != nil {
			t.Fatal("a grader_state field needs the full read_grader_state of scripts/eval/grading.py")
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
func countRun(work []workRecord, counts *replayCounts) {
	var turns []*turnEnd
	lastKey := ""
	for _, record := range work {
		messages := record.Body.Messages
		counts.WorkRequests++
		if startsWithClientSummary(messages) {
			counts.ClientSummaries++
		}
		if key := turnKey(messages); key != lastKey {
			turns = append(turns, &turnEnd{})
			lastKey = key
		}
		if len(messages) > 0 && messages[len(messages)-1].Role == "tool" {
			countClientResult(messages, record.Observed.Check, turns[len(turns)-1], counts)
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
func turnKey(messages []openai.Message) string {
	last := LastTypedMessage(messages, openCode.ClientRows)
	if last < 0 {
		return "no user message"
	}
	return fmt.Sprint(last, " ", string(messages[last].Content))
}

// countClientResult counts one client-result request with the arrival check of its folder.
func countClientResult(messages []openai.Message, check string, turn *turnEnd, counts *replayCounts) {
	counts.ClientResults++
	turn.eligible = turn.eligible || check == "pass"
	checks, _ := checkTurn(messages, openCode)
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
