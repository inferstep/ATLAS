package endpoint

import (
	"context"
	"fmt"
	"slices"

	"github.com/itigges22/atlas-proxy/internal/candidates"
	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/gates"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

const applyCheck = "apply"

// startWalk starts the walk of the apply gate. The walk has no error path, so a test replaces it to force an internal error.
var startWalk = candidates.NewWalk

// applyResult is what one check of the apply gate found in a reply.
type applyResult struct {
	check     string // applyCheck or syntaxCheck, also the name in the session record
	failures  []gates.Failure
	checked   []int // the numbers of the checked calls
	unchecked bool  // the reply writes a code file that was not parsed
}

// applyGate asks the model one time to correct each edit that the client cannot apply and each written file that does not parse.
// reply passed the form check and the loop check. The client gets it as it is, unless the repair passes each check.
// So the gate never blocks a call, and an internal error of the gate changes nothing. Its only error is a client that left.
func (run *formRun) applyGate(ctx context.Context, reply formCandidate) (chosen formCandidate, err error) {
	if (!run.ApplyGate && !run.SyntaxCheck) || !run.FormChecks || !run.clientMatchesProfile() {
		return reply, nil
	}
	defer func() {
		if recover() != nil {
			run.Logger.Warn("apply check failed", "request_id", run.id)
			chosen, err = run.withoutGateRepair(reply), nil
		}
	}()
	number := reply.selected.Candidate
	results := run.applyChecks(ctx, reply.message.ToolCalls)
	if ctx.Err() != nil {
		return formCandidate{}, ctx.Err()
	}
	var failures []gates.Failure
	for _, result := range results {
		failures = append(failures, result.failures...)
	}
	if len(failures) == 0 {
		run.recordApply(results, "", number)
		return reply, nil
	}
	if run.turn.RepairCount >= formRepairLimit || !run.request.spend(reply.selected) {
		run.recordApply(results, "reject", number)
		return reply, nil
	}
	run.recordApply(results, "repair", number)
	repaired, ok := run.repairCalls(ctx, reply, failures, results)
	if ctx.Err() != nil {
		return formCandidate{}, ctx.Err()
	}
	if !ok {
		return run.withoutGateRepair(reply), nil
	}
	return repaired, nil
}

// applyChecks gives the result of each check that is on, always in the same order.
func (run *formRun) applyChecks(ctx context.Context, calls []openai.ToolCall) (results []applyResult) {
	if run.ApplyGate {
		results = append(results, run.checkEdits(calls))
	}
	if run.SyntaxCheck {
		results = append(results, run.checkBodies(ctx, calls))
	}
	return results
}

// recordApply records one decision for each check that had something to check. failed is the decision of a check with a failure.
func (run *formRun) recordApply(results []applyResult, failed string, number int) {
	for _, result := range results {
		switch {
		case len(result.failures) > 0:
			run.gate(result.check, failed, number)
		case len(result.checked) > 0:
			run.gate(result.check, "pass", number)
		case result.unchecked:
			run.gate(result.check, "not_checked", number)
		}
	}
}

// withoutGateRepair gives the reply from before the text gate or the apply gate. The record keeps its finish reason, not the one of the repair.
func (run *formRun) withoutGateRepair(reply formCandidate) formCandidate {
	run.record.setFinish(reply.selected.FinishReason)
	return reply
}

// checkEdits gives a failure for each edit that the client cannot apply.
// An edit is not checked when, for example, the messages do not show the text of its file.
func (run *formRun) checkEdits(calls []openai.ToolCall) applyResult {
	result := applyResult{check: applyCheck}
	walk := startWalk(run.fields.Messages, verifier.Tools{Map: profiles.Tools, ClientRows: run.Sessions.ClientRows()})
	for i, call := range calls {
		edit := walk.CheckEdit(call)
		walk.Deliver(call)
		if !edit.Checked {
			continue
		}
		result.checked = append(result.checked, i+1)
		if edit.Applies {
			continue
		}
		run.Logger.Info("apply check", "request_id", run.id, "check", applyCheck, "call", i+1, "matches", edit.Matches)
		reason := "the old text is not in the file"
		if edit.Matches > 0 {
			reason = fmt.Sprintf("the old text is in the file %d times, and the call does not ask to replace all", edit.Matches)
		}
		oldText := profiles.Tools[call.Function.Name].Arguments[toolmap.OldText]
		result.failures = append(result.failures, gates.Failure{Call: i + 1, Check: applyCheck, Path: "/" + oldText, Reason: reason})
	}
	return result
}

// repairCalls asks the model for the reply again, with the failures. It gives false when the new reply fails a check.
func (run *formRun) repairCalls(ctx context.Context, reply formCandidate, failures []gates.Failure, before []applyResult) (formCandidate, bool) {
	// A failed count gives the reply from before the gate, so the request stays at Level 1.
	body, ok := run.prepareBody(ctx, run.id, run.fields, run.request.repairBody(reply, failures))
	if !ok {
		return formCandidate{}, false
	}
	body = run.withCompiledPrompt(ctx, run.id, run.fields, body)
	number := reply.selected.Candidate + 1
	run.repair = failures[0].Check // One repair for both checks has the kind of the first failure.
	repaired, err := run.generate(ctx, body, nil, "repairing", number)
	if err != nil {
		run.Logger.Warn("apply repair failed", "request_id", run.id, "error", err)
		return formCandidate{}, false
	}
	invalid, err := run.check(&repaired)
	good := err == nil && len(invalid) == 0 && len(repaired.checkRepair(reply, failures)) == 0
	var after []applyResult
	if good {
		after = run.applyChecks(ctx, repaired.message.ToolCalls)
		good = passedAgain(before, after)
	}
	if !good {
		for _, result := range before {
			if len(result.failures) > 0 {
				run.gate(result.check, "reject", number)
			}
		}
		return formCandidate{}, false
	}
	run.passed(number)
	run.recordApply(after, "", number)
	return repaired, true
}

// passedAgain tells if a repaired reply has no failure and each call that was checked before is checked again.
// Without the second rule, a repair could pass with a call that nobody can check, for example an edit with an empty old text.
func passedAgain(before, after []applyResult) bool {
	for i, result := range after {
		if len(result.failures) > 0 {
			return false
		}
		for _, call := range before[i].checked {
			if !slices.Contains(result.checked, call) {
				return false
			}
		}
	}
	return true
}
