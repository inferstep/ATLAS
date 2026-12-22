package endpoint

import (
	"context"
	"fmt"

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

// applyGate asks the model one time to correct each edit that the client cannot apply.
// reply passed the form check and the loop check. The client gets it as it is, unless the repair passes each check.
// So the gate never blocks a call, and an internal error of the gate changes nothing. Its only error is a client that left.
func (run *formRun) applyGate(ctx context.Context, reply formCandidate) (chosen formCandidate, err error) {
	if !run.ApplyGate || !run.FormChecks || !run.clientMatchesProfile() {
		return reply, nil
	}
	defer func() {
		if recover() != nil {
			run.Logger.Warn("apply check failed", "request_id", run.id)
			chosen, err = run.withoutApplyRepair(reply), nil
		}
	}()
	number := reply.selected.Candidate
	failures, checked := run.checkEdits(reply.message.ToolCalls)
	if checked == 0 {
		return reply, nil
	}
	if len(failures) == 0 {
		run.gate(applyCheck, "pass", number)
		return reply, nil
	}
	if run.turn.RepairCount >= formRepairLimit || !run.request.spend(reply.selected) {
		run.gate(applyCheck, "reject", number)
		return reply, nil
	}
	run.gate(applyCheck, "repair", number)
	repaired, ok := run.repairEdits(ctx, reply, failures, checked)
	if ctx.Err() != nil {
		return formCandidate{}, ctx.Err()
	}
	if !ok {
		return run.withoutApplyRepair(reply), nil
	}
	return repaired, nil
}

// withoutApplyRepair gives the reply from before the gate. The record keeps its finish reason, not the one of the repair.
func (run *formRun) withoutApplyRepair(reply formCandidate) formCandidate {
	run.record.setFinish(reply.selected.FinishReason)
	return reply
}

// checkEdits gives a failure for each edit that the client cannot apply.
// checked is the number of checked edits. An edit is not checked when, for example, the messages do not show the text of its file.
func (run *formRun) checkEdits(calls []openai.ToolCall) (failures []gates.Failure, checked int) {
	walk := startWalk(run.fields.Messages, verifier.Tools{Map: profiles.Tools, ClientRows: run.Sessions.ClientRows()})
	for i, call := range calls {
		edit := walk.CheckEdit(call)
		walk.Deliver(call)
		if !edit.Checked {
			continue
		}
		checked++
		if edit.Applies {
			continue
		}
		run.Logger.Info("apply check", "request_id", run.id, "check", applyCheck, "call", i+1, "matches", edit.Matches)
		reason := "the old text is not in the file"
		if edit.Matches > 0 {
			reason = fmt.Sprintf("the old text is in the file %d times, and the call does not ask to replace all", edit.Matches)
		}
		oldText := profiles.Tools[call.Function.Name].Arguments[toolmap.OldText]
		failures = append(failures, gates.Failure{Call: i + 1, Check: applyCheck, Path: "/" + oldText, Reason: reason})
	}
	return failures, checked
}

// repairEdits asks the model for the reply again, with the failures. It gives false when the new reply fails a check.
// A repair with fewer checked edits is not good: it made an edit that nobody can check, for example with an empty old text.
func (run *formRun) repairEdits(ctx context.Context, reply formCandidate, failures []gates.Failure, checked int) (formCandidate, bool) {
	body, ok := run.engineBody(ctx, run.id, run.fields, run.request.repairBody(reply, failures))
	if !ok {
		return formCandidate{}, false
	}
	body = run.withCompiledPrompt(ctx, run.id, run.fields, body)
	number := reply.selected.Candidate + 1
	run.repair = applyCheck
	repaired, err := run.generate(ctx, body, nil, "repairing", number)
	if err != nil {
		run.Logger.Warn("apply repair failed", "request_id", run.id, "error", err)
		return formCandidate{}, false
	}
	invalid, err := run.check(&repaired)
	if err != nil || len(invalid) > 0 || len(repaired.checkRepair(reply, failures)) > 0 {
		run.gate(applyCheck, "reject", number)
		return formCandidate{}, false
	}
	if again, checkedAgain := run.checkEdits(repaired.message.ToolCalls); len(again) > 0 || checkedAgain < checked {
		run.gate(applyCheck, "reject", number)
		return formCandidate{}, false
	}
	run.passed(number)
	run.gate(applyCheck, "pass", number)
	return repaired, true
}
