package endpoint

import (
	"context"
	"encoding/json"
	"maps"
	"path/filepath"
	"slices"
	"time"

	"github.com/itigges22/atlas-proxy/internal/candidates"
	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/gates"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
	"github.com/itigges22/atlas-proxy/internal/v3client"
	"github.com/itigges22/atlas-proxy/internal/verifier"
	"github.com/itigges22/atlas-proxy/internal/wire"
)

// chainRepairs is the largest number of repairs of one client request with the evidence chain
// (docs/reports/4.0/evidence-chain.md, section "The repair").
const chainRepairs = 2

// improve sends each code write or edit of a reply that passed its checks to the V3 service, in the order
// of the calls. A file that the service returns takes the place of the call when the new message passes
// the form check. The client gets one reply: first, or first with one or more of its calls replaced.
// With Candidates, each code change goes to the service. With EvidenceChain, only a code change after a failed check does.
// The service is the limit of the work: there is no deadline here, and the client ends the request when it leaves.
func (run *formRun) improve(ctx context.Context, first formCandidate) (formCandidate, error) {
	if !run.usesV3() {
		return first, nil
	}
	if !run.clientMatchesProfile() {
		run.Logger.Warn("profile_drift", "request_id", run.id)
		run.emitStage(run.id, "profile", time.Now(), "profile_drift")
		return first, nil
	}
	tools := verifier.Tools{Map: profiles.Tools, ClientRows: run.Sessions.ClientRows()}
	messages, calls := run.fields.Messages, first.message.ToolCalls
	walk := run.newWalk(messages, tools)
	if position := walk.Position(); position.Stop {
		// The stop rule: six failed checks used each stage of the turn, so the client gets the plain reply.
		run.Logger.Info("chat request", "request_id", run.id, "stage", "candidates", "duration_ms", 0,
			"outcome", "stop", "failed_checks", len(position.Failed))
		run.emitStage(run.id, "candidates", time.Now(), "stop")
		return first, nil
	}
	// The step continues: a file whose change has an unknown result only counts as not known.
	if class := candidates.UnknownResult(messages, profiles.Tools); class != "" {
		run.Logger.Warn("profile_drift", "request_id", run.id, "class", string(class))
		run.emitStage(run.id, "profile", time.Now(), "profile_drift")
	}
	gate := candidates.GateResult{Passed: true} // improve gets only a reply that passed its checks.
	if run.Score != nil {
		gate.Score, gate.Threshold = run.Score(first.message)
	}
	// shortcut: the service does not report the model calls that it used, so each service request counts
	// as its whole share. Subtract the real count when the result of the service holds it.
	callsLeft := run.V3Limits.ModelCalls
	repairsLeft := min(run.V3Limits.Repairs, chainRepairs)

	relay := run.relayService(first.selected.Candidate)
	chosen := first
	for i, call := range calls {
		limits := run.V3Limits
		changes := max(1, changeCalls(calls[i:]))
		limits.ModelCalls = callsLeft / changes
		limits.Repairs = run.repairsOfCall(repairsLeft, changes)
		// The service gets only the last change of a file in the reply: a later call starts from the text
		// that this call leaves, so a replacement here could make that call fail at the client.
		request, ok := walk.Request(call, gate, &limits)
		if ok && !changesPath(calls[i+1:], request.FilePath) {
			maps.Copy(request.Stages, run.V3StagesOff)
			replaced, answered := run.askService(ctx, chosen, i, request, relay)
			if ctx.Err() != nil {
				return formCandidate{}, ctx.Err()
			}
			if !answered {
				return run.afterServiceFailure(first, chosen), nil
			}
			chosen = replaced
			callsLeft -= limits.ModelCalls
			repairsLeft -= limits.Repairs
		}
		walk.Deliver(chosen.message.ToolCalls[i])
	}
	return chosen, nil
}

func (run *formRun) usesV3() bool { return run.Candidates || run.EvidenceChain }

func (run *formRun) newWalk(messages []openai.Message, tools verifier.Tools) *candidates.Walk {
	if run.EvidenceChain {
		return candidates.NewChainWalk(messages, tools)
	}
	return candidates.NewWalk(messages, tools)
}

// repairsOfCall gives the repairs of the next service request. With Candidates, each request has the whole setting.
// With EvidenceChain, the code changes of the reply that remain share the repairs that are left.
func (run *formRun) repairsOfCall(left, changes int) int {
	if !run.EvidenceChain {
		return run.V3Limits.Repairs
	}
	return min(left, max(1, left/changes))
}

// askService sends one request to the V3 service and gives the candidate for the client after it:
// with call i replaced, or as it was. It gives false when the service fails.
// relay gets each progress event of the service. The log gets one line for the request, whatever its end is.
func (run *formRun) askService(ctx context.Context, chosen formCandidate, i int, request wire.V3GenerateRequest,
	relay v3client.ProgressFn) (formCandidate, bool) {
	started, modelCalls := time.Now(), 0
	countCalls := func(event, detail string, data map[string]interface{}) {
		if event == "llm_start" {
			modelCalls++
		}
		relay(event, detail, data)
	}
	result, err := (v3client.Client{Token: run.V3Key}).GenerateStreaming(ctx, run.V3URL, run.id, request, countCalls)
	if err != nil {
		// The client left: this is not a failure of the service, and no reply goes to Level 1.
		if ctx.Err() != nil {
			run.logServiceRequest(request, nil, "client_left", modelCalls, started)
			return chosen, false
		}
		// A failure of the service never fails the request of the client.
		run.Logger.Warn("candidate service failed", "request_id", run.id, "call", i, "error", err.Error())
		run.logServiceRequest(request, nil, "service_failed", modelCalls, started)
		// The stage candidates gives the cause. The stage level gives the move: the client gets a Level 1 reply.
		run.emitStage(run.id, "candidates", started, "service_failed")
		run.levelDown(run.id, "candidates", 2)
		return chosen, false
	}
	outcome := "kept"
	if replaced, ok := chosen.withFile(i, request, result, run.request.form); ok {
		chosen, outcome = replaced, "replaced"
	}
	run.logServiceRequest(request, result, outcome, modelCalls, started)
	run.recordStage(run.id, "candidates", started, outcome, nil)
	return chosen, true
}

// logServiceRequest writes the log line of one request to the V3 service: its form, its end and its cost.
// A request with no result has a nil result. The line holds no text, no file path and no key.
// "usage" is the number of generated tokens: the log filter of the program masks each key that has "token" in it.
func (run *formRun) logServiceRequest(request wire.V3GenerateRequest, result *wire.V3GenerateResponse,
	outcome string, modelCalls int, started time.Time) {
	form, startStage := "first_reply", ""
	if request.Turn != nil {
		form, startStage = "turn", request.Turn.StartStage
	}
	if result == nil {
		result = &wire.V3GenerateResponse{}
	}
	run.Logger.Info("candidate request", "request_id", run.id, "form", form, "start_stage", startStage,
		"outcome", outcome, "phase_solved", result.PhaseSolved, "candidates", result.CandidatesTested,
		"model_calls", modelCalls, "usage", result.TotalTokens, "duration_ms", time.Since(started).Milliseconds())
}

// relayService gives the function that sends the progress of the service to the client stream.
// It serves each service request of one reply, so the numbers continue from one request to the next.
// number is the number of the last candidate that the client saw. Each model call of the service gets
// the next number. A new stage shows the number of the model call that comes next, so the first call
// of a stage writes no second line. The stage is "candidates" until the service names one.
// The draft text of a candidate (the token event) and each other event do not go to the client.
func (run *formRun) relayService(number int) v3client.ProgressFn {
	stage := "candidates"
	return func(event, detail string, data map[string]interface{}) {
		// An error of progress means that the client left. The request context then ends the service request.
		switch event {
		case "stage_ran":
			if name, ok := data["name"].(string); ok {
				stage = name
			}
			_ = run.progress(stage, number+1, "")
		case "llm_start":
			number++
			_ = run.progress(stage, number, "")
		case "reasoning_token":
			_ = run.progress(stage, number, detail)
		}
	}
}

// clientMatchesProfile tells if the candidate step can read the request by the client profile.
// A request without tools has nothing that the profile describes.
func (run *formRun) clientMatchesProfile() bool {
	return len(run.request.tools) == 0 ||
		run.fields.recognized && toolsMatchProfile(run.request.tools, profiles.Tools)
}

// toolsMatchProfile reports whether the parameters schema of each declared tool has every expected property name.
// A client can hide a tool from the model, so a tool with arguments can be missing. But when the client also declares
// a name that the profile does not have, that name can be the new name of the missing tool, and the tools do not match.
func toolsMatchProfile(declared []openai.Tool, expected toolmap.Map) bool {
	byName := make(map[string]json.RawMessage, len(declared))
	unknownName := false
	for _, tool := range declared {
		if tool.Type == "function" {
			byName[tool.Function.Name] = tool.Function.Parameters
			if _, named := expected[tool.Function.Name]; !named {
				unknownName = true
			}
		}
	}
	for name, tool := range expected {
		raw, isDeclared := byName[name]
		if !isDeclared && !unknownName {
			continue
		}
		if len(tool.Arguments) > 0 && !schemaHasProperties(raw, tool.Arguments) {
			return false
		}
	}
	return true
}

func schemaHasProperties(raw json.RawMessage, names map[toolmap.Role]string) bool {
	var schema struct {
		Properties map[string]json.RawMessage `json:"properties"`
	}
	if len(raw) == 0 || json.Unmarshal(raw, &schema) != nil {
		return false
	}
	for _, name := range names {
		if _, ok := schema.Properties[name]; !ok {
			return false
		}
	}
	return true
}

// changeCalls counts the calls that write or edit a file.
func changeCalls(calls []openai.ToolCall) int {
	count := 0
	for _, call := range calls {
		if profiles.Tools.Class(call.Function.Name).ChangesFile() {
			count++
		}
	}
	return count
}

// changesPath tells if one of the calls writes or edits the file at path.
func changesPath(calls []openai.ToolCall, path string) bool {
	for _, call := range calls {
		args, _ := profiles.Tools.CallArguments(call.Function.Name, call.Function.Arguments)
		if profiles.Tools.Class(call.Function.Name).ChangesFile() && filepath.Clean(args.Path) == filepath.Clean(path) {
			return true
		}
	}
	return false
}

// afterServiceFailure gives the reply for the client when the service fails: the reply with the higher
// score of the turn verifier, or the first reply when a score is not known.
// partial is the first reply with the calls that the service replaced before it failed.
func (run *formRun) afterServiceFailure(first, partial formCandidate) formCandidate {
	if run.Score == nil {
		return first
	}
	firstScore, _ := run.Score(first.message)
	partialScore, _ := run.Score(partial.message)
	if firstScore != nil && partialScore != nil && *partialScore > *firstScore {
		return partial
	}
	return first
}

// withFile gives the candidate with call i replaced by a call that leaves the file of the service result.
// It gives false when the service has no new file, when no safe call can make that file, or when the
// new message fails the form check. The other calls, and the ID, the name and the path of call i, stay.
func (c formCandidate) withFile(i int, request wire.V3GenerateRequest, result *wire.V3GenerateResponse,
	form gates.Form) (formCandidate, bool) {
	sameAsFirst := request.FirstReply != nil && request.FirstReply.Code == result.Code
	if !result.Passed || result.PhaseSolved == "first_reply" || result.PhaseSolved == "no_replacement" || sameAsFirst {
		return c, false
	}
	call, ok := candidates.NewCall(c.message.ToolCalls[i], request.BaselineCode, result.Code, profiles.Tools)
	if !ok || call == c.message.ToolCalls[i] {
		return c, false
	}
	replaced := c
	replaced.message.ToolCalls = slices.Clone(c.message.ToolCalls)
	replaced.message.ToolCalls[i] = call
	// The stream form of the reply: each call whole, in one part.
	replaced.selected.ToolCalls = nil
	for index, call := range replaced.message.ToolCalls {
		replaced.selected.ToolCalls = append(replaced.selected.ToolCalls, openai.ToolCallDelta{
			Index: index, ID: call.ID, Type: call.Type,
			Function: &openai.FunctionDelta{Name: call.Function.Name, Arguments: call.Function.Arguments},
		})
	}
	if c.complete != nil {
		var reply openai.Completion
		_ = json.Unmarshal(c.complete, &reply)
		reply.Choices[0].Message = replaced.message
		replaced.complete, _ = json.Marshal(reply)
	}
	failures, err := replaced.check(form)
	if err != nil || len(failures) > 0 {
		return c, false
	}
	return replaced, true
}
