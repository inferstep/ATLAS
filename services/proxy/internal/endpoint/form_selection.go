package endpoint

import (
	"context"
	"errors"
	"net/http"

	"github.com/itigges22/atlas-proxy/internal/gates"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

const formRepairLimit = 2

type formRun struct {
	ChatCompletions
	request    *formRequest
	id         string
	fields     *chatFields
	clientBody []byte // The request body of the client, for a Level 0 call.
	stream     bool
	turn       *session.Turn
	report     func(openai.Progress) error
	unrepaired bool // The client gets the first reply, which failed a check and has no accepted repair.
}

func (run *formRun) progress(stage string, number int, reasoning string) error {
	if run.report == nil {
		return nil
	}
	return run.report(openai.Progress{Stage: stage, Candidate: number, Reasoning: reasoning})
}

// One decision loop serves both wire formats. The caller owns the turn until final delivery.
func (run *formRun) selectReply(ctx context.Context, body []byte, first *http.Response) (formCandidate, error) {
	var original formCandidate
	var originalFailures []gates.Failure
	stage := "generating"
	for number := 1; ; number++ {
		candidate, err := run.generate(ctx, body, first, stage, number)
		first = nil
		if err != nil {
			return run.generationFailed(ctx, number, original, err)
		}
		failures, err := run.check(candidate)
		if err != nil {
			return run.checkFault(ctx, candidate, number)
		}
		switch {
		case number == 1:
			original, originalFailures = candidate, failures
		case len(failures) == 0:
			failures = candidate.checkRepair(original, originalFailures)
		}
		if len(failures) == 0 {
			run.gate("pass", number)
			return run.improve(ctx, candidate)
		}
		f := failures[0]
		run.Logger.Info("form check", "request_id", run.id, "check", f.Check, "call", f.Call, "repairs", run.turn.RepairCount)
		if run.turn.RepairCount >= formRepairLimit || !run.request.spend(candidate.selected) {
			run.gate("reject", number)
			return run.withoutRepair(original), nil
		}
		run.gate("repair", number)
		var ok bool
		body, ok = run.engineBody(ctx, run.id, run.fields, run.request.repairBody(candidate, failures))
		if !ok {
			return run.levelZero(ctx, number+1)
		}
		body = run.withCompiledPrompt(ctx, run.id, run.fields, body)
		stage = "repairing"
	}
}

// gate records a decision of the form check: pass, repair or reject.
func (run *formRun) gate(decision string, number int) {
	run.record.check("form", map[string]interface{}{
		"record_type": "gate", "gate": "form", "decision": decision, "candidate_id": candidateID(number),
	})
}

// A failed first generation is an engine error. A failed repair generation leaves the request without a repair.
// A departed client needs no reply.
func (run *formRun) generationFailed(ctx context.Context, number int, original formCandidate, err error) (formCandidate, error) {
	if number == 1 || ctx.Err() != nil {
		return formCandidate{}, err
	}
	run.Logger.Warn("form repair failed", "request_id", run.id, "error", err)
	return run.withoutRepair(original), nil
}

// withoutRepair ends a request that has no accepted repair. The client gets the first reply, as with
// the checks off. The record keeps its finish reason, not the one of the last repair.
func (run *formRun) withoutRepair(original formCandidate) formCandidate {
	run.unrepaired = true
	run.record.setFinish(original.selected.FinishReason)
	return original
}

// check runs the form check. An error or a panic of the check is an internal error.
func (run *formRun) check(candidate formCandidate) (failures []gates.Failure, err error) {
	defer func() {
		if recover() != nil {
			failures, err = nil, errors.New("a check panicked")
		}
	}()
	return candidate.check(run.request.form)
}

// checkFault moves the request to Level 0 after an internal error of a check. A first reply goes to the client
// without the gates. After a repair, the first reply failed a check, so the engine answers the client body again.
func (run *formRun) checkFault(ctx context.Context, candidate formCandidate, number int) (formCandidate, error) {
	run.levelDown(run.id, "check", 1)
	if number == 1 {
		run.fields.passThrough = true
		run.record.setLevel(0)
		return candidate, nil
	}
	return run.levelZero(ctx, number+1)
}

// levelZero sends the client body to the engine and returns the reply without checks.
func (run *formRun) levelZero(ctx context.Context, number int) (formCandidate, error) {
	run.fields.passThrough = true
	run.record.setLevel(0)
	return run.generate(ctx, run.clientBody, nil, "generating", number)
}

func (run *formRun) generate(ctx context.Context, body []byte, resp *http.Response, stage string, number int) (formCandidate, error) {
	publish := func(reasoning string) error { return run.progress(stage, number, reasoning) }
	err := publish("")
	if err == nil {
		err = ctx.Err()
	}
	if err != nil {
		if resp != nil {
			_ = resp.Body.Close()
		}
		return formCandidate{}, err
	}
	if resp == nil {
		if stage == "repairing" {
			run.record.check("form", map[string]interface{}{
				"record_type": "repair", "gate": "form", "attempt": number - 1, "candidate_id": candidateID(number),
			})
			run.turn.Record(session.Event{Kind: session.Repair, Repair: "form"})
			run.Logger.Info("form repair", "request_id", run.id, "repairs", run.turn.RepairCount)
		}
		var err error
		resp, err = run.callEngine(ctx, body)
		if err != nil {
			return formCandidate{}, err
		}
	}
	candidate, err := readCandidate(ctx, resp, run.stream, publish)
	if err != nil {
		run.record.failedGeneration()
		if ctx.Err() != nil {
			return formCandidate{}, ctx.Err()
		}
		if errors.Is(err, openai.ErrEngineRejected) {
			return formCandidate{}, openai.ErrEngineRejected
		}
		return formCandidate{}, run.readFailure(number, err)
	}
	candidate.selected.Candidate = number
	run.record.candidate(candidate.selected)
	return candidate, nil
}

// readFailure logs why a candidate could not be read. The client gets only a fixed message.
func (run *formRun) readFailure(number int, err error) error {
	run.Logger.Warn("engine reply failed", "request_id", run.id, "candidate", number, "error", err.Error())
	if errors.Is(err, openai.ErrEngineStopped) {
		return openai.ErrEngineStopped
	}
	return errors.New("could not read the engine reply")
}

func (c *formCandidate) checkRepair(original formCandidate, failures []gates.Failure) []gates.Failure {
	if original.missingIndex != 0 {
		return failures
	}
	if scope := repairScope(original.message, c.message, failures); scope != nil {
		return []gates.Failure{*scope}
	}
	c.restoreIDs(original.message)
	return nil
}
