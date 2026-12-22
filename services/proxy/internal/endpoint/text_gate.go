package endpoint

import (
	"context"
	"slices"

	"github.com/itigges22/atlas-proxy/internal/gates"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/transcript"
)

const textCheck = "text"

// unfinishedText is the rule of the text gate. The rule has no error path, so a test replaces it to force an internal error.
var unfinishedText = gates.UnfinishedText

// textGate asks the model one time for a new reply when a final reply promises work and stops.
// reply passed the form check and the loop check. The client gets it as it is, unless the new reply passes each check.
// So the gate never blocks a reply, and an internal error of the gate changes nothing. Its only error is a client that left.
func (run *formRun) textGate(ctx context.Context, reply formCandidate) (chosen formCandidate, err error) {
	// A summary for a compaction can name the next steps, and it is not a reply to the user.
	if !run.TextGates || !run.FormChecks || !run.clientMatchesProfile() || run.compaction(run.fields.Messages) ||
		reply.selected.FinishReason != "stop" || !finalText(reply.message) {
		return reply, nil
	}
	defer func() {
		if recover() != nil {
			run.Logger.Warn("text check failed", "request_id", run.id)
			chosen, err = run.withoutGateRepair(reply), nil
		}
	}()
	number := reply.selected.Candidate
	check := unfinishedText(*reply.message.Content, run.toolRan())
	if check == "" {
		run.gate(textCheck, "pass", number)
		return reply, nil
	}
	run.Logger.Info("text check", "request_id", run.id, "check", check, "repairs", run.turn.RepairCount)
	if run.turn.RepairCount >= formRepairLimit || !run.request.spend(reply.selected) {
		run.gate(textCheck, "reject", number)
		return reply, nil
	}
	run.gate(textCheck, "repair", number)
	repaired, ok := run.repairText(ctx, reply)
	if ctx.Err() != nil {
		return formCandidate{}, ctx.Err()
	}
	if !ok {
		return run.withoutGateRepair(reply), nil
	}
	return repaired, nil
}

// finalText tells if the client gets only text, so that the reply ends the turn.
func finalText(message openai.AssistantReply) bool {
	return len(message.ToolCalls) == 0 && message.Content != nil
}

// toolRan tells if the client sent a tool result after the last message that the user typed.
func (run *formRun) toolRan() bool {
	return slices.ContainsFunc(run.history.Facts, func(fact transcript.Fact) bool {
		return fact.Kind == transcript.ToolResult && fact.Task == run.history.Task
	})
}

// repairText asks the model for the tool call or the complete answer. It gives false when the new reply fails a check.
// The new reply can have a tool call that the first one did not have, so the scope rule of the form repair does not apply.
func (run *formRun) repairText(ctx context.Context, reply formCandidate) (formCandidate, bool) {
	// A failed count gives the reply from before the gate, so the request stays at Level 1.
	body, ok := run.prepareBody(ctx, run.id, run.fields, run.request.repairBody(reply, []gates.Failure{{Check: textCheck}}))
	if !ok {
		return formCandidate{}, false
	}
	body = run.withCompiledPrompt(ctx, run.id, run.fields, body)
	number := reply.selected.Candidate + 1
	run.repair = textCheck
	repaired, err := run.generate(ctx, body, nil, "repairing", number)
	if err != nil {
		run.Logger.Warn("text repair failed", "request_id", run.id, "error", err)
		return formCandidate{}, false
	}
	invalid, err := run.check(&repaired)
	// A reply that the output limit cut is no complete answer.
	good := err == nil && len(invalid) == 0 && repaired.selected.FinishReason != "length"
	if good && finalText(repaired.message) {
		good = unfinishedText(*repaired.message.Content, run.toolRan()) == ""
	}
	if !good {
		run.gate(textCheck, "reject", number)
		return formCandidate{}, false
	}
	run.passed(number)
	run.gate(textCheck, "pass", number)
	return repaired, true
}
