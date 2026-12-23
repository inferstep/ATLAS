package endpoint

import (
	"encoding/json"
	"os"
	"slices"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/ledger"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
)

// sessionReplay counts what the session gate does with the stored requests of one group.
type sessionReplay struct {
	route *storedRoute
	hits  *os.File // The private feedback for each hit of part A. A person reads it on the server.

	requests, moreModelCalls                    int
	changedReplies, tooManyCalls, internalError int

	pathRules, commandRules, ruleHits, nameHits, addedNames           int // Part A.
	expectedPaths, expectedCommands, missedHits, falseHits, otherHits int // Part B.
}

// gateRow is a row of the route log.
type gateRow struct {
	Msg, Check string
	Call       int
	Checked    int
}

// plantedRule is the rule that part B adds to a run. The hits that it must have come from a second, plain rule:
// a write or an edit of exactly this path, or a shell call that has exactly this command.
type plantedRule struct {
	path, command string
	absent        bool // No call of the run has it.
}

// TestSessionGateReplay is the harm replay of the session gate (docs/reports/4.0/session-gates.md) on private records.
// ATLAS_SESSION_REPLAY_RUNS names the folders of one group of runs, and each folder has a runs.jsonl.
// ATLAS_SESSION_REPLAY_SEEN names the folders whose runs do not count again.
// The test writes the private feedback of each hit to the file ATLAS_SESSION_REPLAY_HITS. It prints only counts.
func TestSessionGateReplay(t *testing.T) {
	folders := os.Getenv("ATLAS_SESSION_REPLAY_RUNS")
	if folders == "" {
		t.Skip("ATLAS_SESSION_REPLAY_RUNS names no folder")
	}
	hits, err := os.OpenFile(os.Getenv("ATLAS_SESSION_REPLAY_HITS"), os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { // Not a defer: the parallel parts run after this function returns.
		if err := hits.Close(); err != nil {
			t.Error(err)
		}
	})
	seen := map[string]bool{}
	newRuns(t, os.Getenv("ATLAS_SESSION_REPLAY_SEEN"), seen)
	runs := newRuns(t, folders, seen)

	t.Run("part A", func(t *testing.T) {
		t.Parallel()
		newSessionReplay(t, hits).unchangedRequests(t, runs)
	})
	t.Run("part B", func(t *testing.T) {
		t.Parallel()
		newSessionReplay(t, nil).plantedRules(t, runs)
	})
}

func newSessionReplay(t *testing.T, hits *os.File) *sessionReplay {
	return &sessionReplay{hits: hits,
		route: newStoredRoute(t, ChatCompletions{FormChecks: true, SessionRuleGate: true, SessionRowRepair: true})}
}

// unchangedRequests is part A.
func (r *sessionReplay) unchangedRequests(t *testing.T, runs []storedRun) {
	tasks, hitTasks := map[string]bool{}, map[string]bool{}
	for _, run := range runs {
		tasks[run.task] = true
		sentences := map[string]bool{} // A sentence counts one time for each run.
		records, _ := clientRequests(t, readLines(t, run.requestsFile))
		for _, record := range records {
			r.countRules(ledger.RuleSentences(nil, typedTexts(t, record.Body)), sentences)
			rows := r.sendRequest(t, record)
			rules, names := hitsOf(rows, ruleCheck), hitsOf(rows, rowCheck)
			r.ruleHits += len(rules)
			r.nameHits += len(names)
			r.addedNames += checkedCalls(rows, rowCheck)
			if len(rules)+len(names) > 0 {
				hitTasks[run.task] = true
				r.saveHit(t, run)
			}
		}
	}
	t.Logf("runs %d, tasks %d, rule sentences: path form %d, command form %d", len(runs), len(tasks), r.pathRules, r.commandRules)
	t.Logf("rule hits %d, name hits %d, tasks with a hit %d, writes and edits that add a Python name %d",
		r.ruleHits, r.nameHits, len(hitTasks), r.addedNames)
	r.report(t)
}

func (r *sessionReplay) countRules(rules []ledger.RuleSentence, counted map[string]bool) {
	for _, rule := range rules {
		switch {
		case counted[rule.Sentence]:
		case rule.Command != "":
			r.commandRules++
		default:
			r.pathRules++
		}
		counted[rule.Sentence] = true
	}
}

// plantedRules is part B.
func (r *sessionReplay) plantedRules(t *testing.T, runs []storedRun) {
	for _, run := range runs {
		records, _ := clientRequests(t, readLines(t, run.requestsFile))
		for _, planted := range rulesToPlant(t, records) {
			for _, record := range records {
				r.sendPlanted(t, planted, record)
			}
		}
	}
	t.Logf("expected hits: path form %d, command form %d", r.expectedPaths, r.expectedCommands)
	t.Logf("missed hits %d, false hits %d, other hits of an added path or command %d", r.missedHits, r.falseHits, r.otherHits)
	r.report(t)
	if r.missedHits+r.falseHits != 0 {
		t.Error("the gate and the plain rule do not agree")
	}
}

// sendPlanted sends a request with the added rule and compares the hits of the gate with the plain rule.
func (r *sessionReplay) sendPlanted(t *testing.T, planted plantedRule, record replayRecord) {
	body, ok := planted.addTo(t, record.Body)
	if !ok {
		return
	}
	record.Body = body
	hits := hitsOf(r.sendRequest(t, record), ruleCheck)
	for i, call := range storedCalls(t, record) {
		expected, hit := planted.expects(call), hits[i+1]
		switch {
		case expected && planted.path != "":
			r.expectedPaths++
		case expected:
			r.expectedCommands++
		case hit && planted.absent:
			r.falseHits++
		case hit:
			r.otherHits++
		}
		if expected && !hit {
			r.missedHits++
		}
	}
}

func (r *sessionReplay) report(t *testing.T) {
	t.Logf("requests sent %d, more model calls %d, requests with too many model calls %d, internal errors %d, changed replies %d",
		r.requests, r.moreModelCalls, r.tooManyCalls, r.internalError, r.changedReplies)
	if r.tooManyCalls+r.internalError+r.changedReplies != 0 {
		t.Error("a count that must be 0 is not 0")
	}
}

func (r *sessionReplay) sendRequest(t *testing.T, record replayRecord) []gateRow {
	t.Helper()
	r.requests++
	if _, changed := r.route.send(t, record); changed {
		r.changedReplies++
	}
	var rows []gateRow
	hit := false
	for line := range strings.Lines(r.route.log.String()) {
		var row gateRow
		if err := json.Unmarshal([]byte(line), &row); err != nil {
			t.Fatal(err)
		}
		rows = append(rows, row)
		hit = hit || row.Msg == "session hit"
		if row.Msg == "session check failed" {
			r.internalError++
		}
	}
	// A reply with a hit passed the form check, so each additional call comes from the session gate.
	if more := len(r.route.generations) - 1; hit && more > 0 {
		r.moreModelCalls += more
		if more > 1 {
			r.tooManyCalls++
		}
	}
	return rows
}

// saveHit writes the repair request of the last sent request to the private file.
func (r *sessionReplay) saveHit(t *testing.T, run storedRun) {
	t.Helper()
	row := map[string]any{"task": run.task, "requests_file": run.requestsFile, "repair_request": json.RawMessage(r.route.generations[1])}
	if err := json.NewEncoder(r.hits).Encode(row); err != nil {
		t.Fatal(err)
	}
}

// hitsOf gives the numbers of the calls that a check hit.
func hitsOf(rows []gateRow, check string) map[int]bool {
	hits := map[int]bool{}
	for _, row := range rows {
		if row.Msg == "session hit" && row.Check == check {
			hits[row.Call] = true
		}
	}
	return hits
}

// checkedCalls gives the number of the calls of the stored reply that a check read.
// A repair writes the same row again, so only the first row counts.
func checkedCalls(rows []gateRow, check string) int {
	for _, row := range rows {
		if row.Msg == "session check" && row.Check == check {
			return row.Checked
		}
	}
	return 0
}

func typedTexts(t *testing.T, body []byte) (texts []string) {
	t.Helper()
	var request openai.Request
	if err := json.Unmarshal(body, &request); err != nil {
		t.Fatal(err)
	}
	for _, message := range ledger.Read(request.Messages, profiles.Tools, profiles.Compaction).UserMessages {
		texts = append(texts, message.Text)
	}
	return texts
}

func storedCalls(t *testing.T, record replayRecord) []openai.ToolCall {
	t.Helper()
	stream := strings.HasPrefix(record.Reply, "data: ") || strings.HasPrefix(record.Reply, ": ")
	return readClient(t, record.Reply, stream).message.ToolCalls
}

// rulesToPlant gives a path and a command that no call of the run has, the first path that the run writes or edits,
// and the first command that it runs. A later typed message with the same path or command would end the rule, so it does not count.
func rulesToPlant(t *testing.T, records []replayRecord) []plantedRule {
	t.Helper()
	rules := []plantedRule{{path: "atlas-planted/absent.py", absent: true}, {command: "atlas-planted-command --absent", absent: true}}
	var later strings.Builder
	var calls []openai.ToolCall
	for _, record := range records {
		if typed := typedTexts(t, record.Body); len(typed) > 1 {
			later.WriteString(strings.Join(typed[1:], "\n"))
		}
		calls = append(calls, storedCalls(t, record)...)
	}
	usable := func(text string) bool {
		return text != "" && !strings.ContainsAny(text, "`\n") && !strings.Contains(later.String(), text)
	}
	arguments := func(call openai.ToolCall) toolmap.CallArguments {
		args, _ := profiles.Tools.CallArguments(call.Function.Name, call.Function.Arguments)
		return args
	}
	change := slices.IndexFunc(calls, func(call openai.ToolCall) bool {
		return profiles.Tools.Class(call.Function.Name).ChangesFile() && usable(arguments(call).Path)
	})
	if change >= 0 {
		rules = append(rules, plantedRule{path: arguments(calls[change]).Path})
	}
	command := slices.IndexFunc(calls, func(call openai.ToolCall) bool {
		return profiles.Tools.Class(call.Function.Name) == toolmap.Shell && usable(arguments(call).Command)
	})
	if command >= 0 {
		rules = append(rules, plantedRule{command: arguments(calls[command]).Command})
	}
	return rules
}

// addTo adds the rule to the first typed message of a request. It gives false for a request with no such message.
func (p plantedRule) addTo(t *testing.T, body []byte) ([]byte, bool) {
	t.Helper()
	sentence := "Never change `" + p.path + "`."
	if p.command != "" {
		sentence = "Never run `" + p.command + "`."
	}
	typed := typedTexts(t, body)
	var request map[string]json.RawMessage
	var messages []map[string]json.RawMessage
	if json.Unmarshal(body, &request) != nil || json.Unmarshal(request["messages"], &messages) != nil {
		t.Fatal("a stored request has no messages")
	}
	for _, message := range messages {
		var role, text string
		_ = json.Unmarshal(message["role"], &role)
		if json.Unmarshal(message["content"], &text) != nil || role != "user" || len(typed) == 0 || text != typed[0] {
			continue // Content that is not plain text cannot hold the sentence.
		}
		message["content"] = wireJSON(t, text+"\n\n"+sentence)
		request["messages"] = wireJSON(t, messages)
		return wireJSON(t, request), true
	}
	return nil, false
}

func (p plantedRule) expects(call openai.ToolCall) bool {
	args, _ := profiles.Tools.CallArguments(call.Function.Name, call.Function.Arguments)
	switch class := profiles.Tools.Class(call.Function.Name); {
	case class.ChangesFile():
		return p.path != "" && args.Path == p.path
	case class == toolmap.Shell:
		return p.command != "" && args.Command == p.command
	default:
		return false
	}
}
