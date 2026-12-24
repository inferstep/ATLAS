package endpoint

import (
	"context"
	"encoding/json"
	"errors"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/itigges22/atlas-proxy/internal/compiler"
	"github.com/itigges22/atlas-proxy/internal/gates"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

// The plan element asks the model for a short plan and writes it at the end of the packet.
// The rules are in docs/reports/4.0/plan-element.md.
const (
	planMinSteps     = 3
	planMaxSteps     = 6
	planLineLimit    = 160 // Characters of one step.
	planAnswerTokens = 400 // The output limit of the plan call.
	planStepsOfUse   = 5   // After this number of new steps, the plan is too old.
)

const planQuestion = "Write a short plan for the work that is left in the current request of the user. Do not call a tool. " +
	"Write 3 to 6 lines and nothing else. Each line is one step with at most 160 characters. " +
	"Start the line of the one step to do now with \"> \". Start each other line with \"- \"."

type planReport struct {
	outcome   string // "made" and "reused" are the only outcomes that send a plan.
	calls     int    // Plan calls to the engine, 0 or 1.
	age       int    // Steps after the plan.
	sent      int    // Engine prompt tokens of the request with the plan.
	generated int    // Generated tokens of the plan call.
	// regionsDropped counts the old regions of SessionRank that left the packet, because the plan did not fit with them.
	regionsDropped int
}

// withPlan gives the request with the plan at the end of its packet, or the request without a plan when there is none.
func (h ChatCompletions) withPlan(ctx context.Context, id string, fields *chatFields, compiled packetRequest) []byte {
	started := time.Now()
	body, report := h.addPlan(ctx, fields, compiled)
	counts := []any{"request_id", id, "stage", "plan_element", "duration_ms", time.Since(started).Milliseconds(),
		"outcome", report.outcome, "calls", report.calls, "age", report.age, "sent", report.sent, "generated", report.generated}
	if h.SessionRank {
		counts = append(counts, "regions_dropped", report.regionsDropped)
	}
	h.Logger.Info("chat request", counts...)
	return body
}

func (h ChatCompletions) addPlan(ctx context.Context, fields *chatFields, compiled packetRequest) ([]byte, planReport) {
	typed, steps := len(compiled.packet.Ledger.UserMessages), countSteps(fields.Messages)
	plan, report := storedPlan(fields.turn, typed, steps)
	if plan == nil {
		plan, report = h.makePlan(ctx, fields, compiled.body, typed, steps)
	}
	if plan == nil {
		return compiled.body, report
	}
	compiled.packet.Plan = plan
	body := compiled.encode(compiled.copies)
	count, err := h.countTokens(ctx, body)
	regions := len(compiled.packet.Regions)
	if err == nil && count > compiled.limit && regions > 0 {
		// The plan has priority over the old regions.
		compiled.packet.Regions = nil
		body = compiled.encode(compiled.copies)
		count, err = h.countTokens(ctx, body)
	}
	if err != nil {
		report.outcome = countFault(err)
		return compiled.body, report
	}
	if count > compiled.limit {
		report.outcome = "too_large"
		return compiled.body, report
	}
	report.sent, report.regionsDropped = count, regions-len(compiled.packet.Regions)
	return body, report
}

// storedPlan gives the newest plan of the path. It gives nil when the user typed a message after the plan or when the plan is
// too old. A compaction starts a new path, so its first packet has no stored plan.
func storedPlan(turn *session.Turn, typed, steps int) (*compiler.Plan, planReport) {
	var newest session.Event
	for _, event := range turn.Events {
		// A client can go back and then forward again, so a later record can belong to an earlier step.
		if event.Kind == session.Plan && event.Request >= newest.Request {
			newest = event
		}
	}
	age := steps - newest.Request
	if newest.Text == "" || newest.Task != typed || age >= planStepsOfUse {
		return nil, planReport{}
	}
	return readPlan(newest.Text), planReport{outcome: "reused", age: age}
}

// makePlan makes the one plan call of the request and stores a valid answer.
func (h ChatCompletions) makePlan(ctx context.Context, fields *chatFields, body []byte, typed, steps int) (*compiler.Plan, planReport) {
	if fields.turn.Status == session.StoreOff {
		return nil, planReport{outcome: session.StoreOff}
	}
	if fields.planned {
		return nil, planReport{outcome: "not_repeated"}
	}
	fields.planned = true
	report := planReport{outcome: "made", calls: 1}
	reply, err := h.callForPlan(ctx, body)
	report.generated = reply.selected.Usage.CompletionTokens
	if err != nil {
		report.outcome = planFault(ctx, err)
		return nil, report
	}
	var plan *compiler.Plan
	if reply.selected.FinishReason == "stop" && len(reply.message.ToolCalls) == 0 && reply.message.Content != nil {
		plan = readPlan(*reply.message.Content)
	}
	if plan == nil {
		report.outcome = "invalid"
		return nil, report
	}
	fields.turn.Record(session.Event{Kind: session.Plan, Text: *reply.message.Content, Task: typed, Request: steps})
	if fields.turn.Status == session.StoreOff {
		// Without its record, the next request has a different plan.
		report.outcome = session.StoreOff
		return nil, report
	}
	return plan, report
}

// callForPlan sends the request with the packet and the plan question as its last message.
// It keeps the engine slot, the tools and the thinking setting of the request, because a change of them can cost the prompt cache.
func (h ChatCompletions) callForPlan(ctx context.Context, body []byte) (formCandidate, error) {
	request, err := decodeChat(body)
	if err != nil {
		return formCandidate{}, err
	}
	request.messages = append(request.messages, map[string]json.RawMessage{"role": encodeJSON("user"), "content": encodeJSON(planQuestion)})
	for _, field := range []string{"stream", "stream_options", "max_completion_tokens", "n_predict"} {
		delete(request.fields, field)
	}
	request.fields["max_tokens"] = json.RawMessage(strconv.Itoa(planAnswerTokens))
	request.fields["reasoning_budget_tokens"] = json.RawMessage("0")
	request.fields["tool_choice"] = encodeJSON("none")
	resp, err := h.callEngine(ctx, request.encode())
	if err != nil {
		return formCandidate{}, err
	}
	return readCandidate(ctx, resp, false, nil, &gates.LoopGate{})
}

func planFault(ctx context.Context, err error) string {
	switch {
	case ctx.Err() != nil:
		return "client_gone"
	case errors.Is(err, errEngineUnavailable):
		return "engine_unavailable"
	case errors.Is(err, openai.ErrEngineRejected):
		return "engine_rejected"
	case errors.Is(err, openai.ErrEngineStopped):
		return "engine_error"
	}
	return "invalid"
}

// readPlan reads an answer of the plan call. It gives nil when the answer does not have the fixed form.
func readPlan(answer string) *compiler.Plan {
	lines := strings.Split(strings.TrimSpace(answer), "\n")
	if len(lines) < planMinSteps || len(lines) > planMaxSteps {
		return nil
	}
	var plan compiler.Plan
	activeSteps := 0
	for i, line := range lines {
		mark, step, _ := strings.Cut(line, " ")
		step = strings.TrimSpace(step)
		if (mark != "-" && mark != ">") || step == "" || utf8.RuneCountInString(step) > planLineLimit {
			return nil
		}
		if mark == ">" {
			plan.Active = i
			activeSteps++
		}
		plan.Steps = append(plan.Steps, step)
	}
	if activeSteps != 1 {
		return nil
	}
	return &plan
}

// countSteps counts the assistant messages with tool calls.
func countSteps(messages []openai.Message) int {
	steps := 0
	for _, message := range messages {
		if len(message.ToolCalls) > 0 {
			steps++
		}
	}
	return steps
}
