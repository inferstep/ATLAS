package endpoint

import (
	"context"
	"slices"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/gates"
	"github.com/itigges22/atlas-proxy/internal/ledger"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

// The checks of the session gate, also their names in the session record.
const (
	ruleCheck = "session_rule"
	rowCheck  = "session_row"
)

// readLedger reads the facts of the session gate. It has no error path, so a test replaces it to force an internal error.
var readLedger = ledger.Read

// sessionGate asks the model one time to select the next step again when a tool call goes against a rule of the user,
// or when it defines a name that the session already defined in another file.
// reply passed the form check and the loop check. The client gets it as it is, unless the new reply passes each check.
// So the gate never blocks a call, and an internal error of the gate changes nothing. Its only error is a client that left.
func (run *formRun) sessionGate(ctx context.Context, reply formCandidate) (chosen formCandidate, err error) {
	if (!run.SessionRuleGate && !run.SessionRowRepair) || !run.FormChecks || !run.clientMatchesProfile() ||
		len(reply.message.ToolCalls) == 0 {
		return reply, nil
	}
	defer func() {
		if recover() != nil {
			run.Logger.Warn("session check failed", "request_id", run.id)
			chosen, err = run.withoutGateRepair(reply), nil
		}
	}()
	facts := readLedger(run.fields.Messages, profiles.Tools, profiles.Compaction)
	results := run.sessionChecks(facts, reply.message.ToolCalls)
	failures := run.failuresToRepair(results, reply.selected.Candidate)
	if len(failures) == 0 {
		return reply, nil
	}
	repaired, ok := run.askAgain(ctx, reply, failures)
	if ctx.Err() != nil {
		return formCandidate{}, ctx.Err()
	}
	if !ok {
		return run.withoutGateRepair(reply), nil
	}
	invalid, checkErr := run.check(&repaired)
	// A reply that the output limit cut is no complete next step.
	good := checkErr == nil && len(invalid) == 0 && repaired.selected.FinishReason != "length"
	var after []checkResult
	if good {
		after = run.sessionChecks(facts, repaired.message.ToolCalls)
		good = !slices.ContainsFunc(after, func(result checkResult) bool { return len(result.failures) > 0 })
	}
	if !good {
		run.recordRejected(results, repaired.selected.Candidate)
		return run.withoutGateRepair(reply), nil
	}
	run.passed(repaired.selected.Candidate)
	run.recordChecks(after, "", repaired.selected.Candidate)
	return repaired, nil
}

// sessionChecks gives the result of each check that is on, always in the same order.
func (run *formRun) sessionChecks(facts ledger.Ledger, calls []openai.ToolCall) (results []checkResult) {
	if run.SessionRuleGate {
		results = append(results, run.checkRules(facts, calls))
	}
	if run.SessionRowRepair {
		results = append(results, run.checkNames(facts, calls))
	}
	for _, result := range results {
		if len(result.checked) > 0 {
			run.Logger.Info("session check", "request_id", run.id, "check", result.check,
				"checked", len(result.checked), "hits", len(result.failures))
		}
	}
	return results
}

// checkRules gives a failure for each call that goes against a rule sentence of the user.
func (run *formRun) checkRules(facts ledger.Ledger, calls []openai.ToolCall) checkResult {
	result := checkResult{check: ruleCheck}
	var typed []string
	for _, message := range facts.UserMessages {
		typed = append(typed, message.Text)
	}
	rules := ledger.RuleSentences(run.fields.carried, typed)
	if len(rules) == 0 {
		return result
	}
	for i, call := range calls {
		class := profiles.Tools.Class(call.Function.Name)
		if !class.ChangesFile() && class != toolmap.Shell {
			continue
		}
		result.checked = append(result.checked, i+1)
		args, _ := profiles.Tools.CallArguments(call.Function.Name, call.Function.Arguments) // An argument of a wrong type is empty.
		if rule, hit := ledger.RuleAgainst(rules, class, args); hit {
			run.Logger.Info("session hit", "request_id", run.id, "check", ruleCheck, "call", i+1, "rules", len(rules))
			result.failures = append(result.failures, gates.Failure{Call: i + 1, Check: ruleCheck,
				Reason: "goes against this sentence of the user: " + rule.Sentence})
		}
	}
	return result
}

// checkNames gives a failure for each write or edit that defines a name of another file again.
func (run *formRun) checkNames(facts ledger.Ledger, calls []openai.ToolCall) checkResult {
	result := checkResult{check: rowCheck}
	walk := startWalk(run.fields.Messages, verifier.Tools{Map: profiles.Tools, ClientRows: run.Sessions.ClientRows()})
	for i, call := range calls {
		args, _ := profiles.Tools.CallArguments(call.Function.Name, call.Function.Arguments)
		before, _ := walk.Text(args.Path)
		walk.Deliver(call)
		after, _ := walk.Text(args.Path) // Empty after an edit of a file with no known text, so the edit is not checked.
		added := ledger.AddedNames(args.Path, before, after)
		if len(added) == 0 {
			continue
		}
		result.checked = append(result.checked, i+1)
		var again []string
		for _, name := range added {
			if other, ok := facts.DefinedElsewhere(name, args.Path, walk.Text); ok {
				again = append(again, name+" is already in the file "+other)
			}
		}
		if len(again) > 0 {
			run.Logger.Info("session hit", "request_id", run.id, "check", rowCheck, "call", i+1, "names", len(again))
			result.failures = append(result.failures, gates.Failure{Call: i + 1, Check: rowCheck,
				Reason: "defines a name of this session again: " + strings.Join(again, ", ")})
		}
	}
	return result
}
