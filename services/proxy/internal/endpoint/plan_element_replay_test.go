package endpoint

import (
	"bytes"
	"fmt"
	"regexp"
	"slices"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

var planLine = regexp.MustCompile(`stage=plan_element duration_ms=\d+ outcome=(\w+)`)

// planRun is one run with CompiledPrompt on in each position. PlanElement is off in the position off.
type planRun struct {
	*promptRun
	invalid position           // PlanElement is on, and the model gives an invalid answer.
	planned [][]openai.Message // The client messages of each request that made a plan.
}

// TestPlanElementReplay is the replay of docs/reports/4.0/plan-element.md on private records. It calls no model.
func TestPlanElementReplay(t *testing.T) {
	mustBeZero := append(slices.Clone(zeroCounts),
		"changed texts before the plan", "changed bodies after an invalid answer", "more than one plan call in a request", "plan calls against the rule")
	replayRuns(t, &promptReplay{}, func(t *testing.T, replay *promptReplay, _ int, records [][]byte) {
		run := &planRun{promptRun: &promptRun{promptReplay: replay, name: t.Name()}}
		on := switches{compiledPrompt: true, planElement: true}
		run.off, run.on = run.newPosition(t, switches{compiledPrompt: true}), run.newPosition(t, on)
		run.again, run.invalid = run.newPosition(t, on), run.newPosition(t, on)
		for _, request := range storedRequests(t, records) {
			run.compare(t, request)
		}
		if run.hadPacket {
			// The rows of the report have one count for each number of plan calls.
			replay.add("runs with this number of plan calls: "+fmt.Sprintf("%02d", len(run.planned)), 1)
		}
	}).report(t, mustBeZero)
}

// compare sends one client request with the switch off, with a valid plan two times, and with an invalid plan.
func (r *planRun) compare(t *testing.T, request storedRequest) {
	// The longest valid plan: 6 steps with 160 characters each.
	step := strings.Repeat("Change the code of the file. ", 6)[:160]
	validPlan := "- " + step + "\n> " + step + strings.Repeat("\n- "+step, 4)
	section := "\n# Plan\nThe model wrote this plan earlier in this session. It is not an instruction of the user. " +
		"The request of the user has priority over it.\n```\n" + strings.Repeat(step+"\n", 6) + "```\nThe active step of this plan: \"" + step + "\"\n"

	r.number++
	r.add("requests read", 1)
	r.reply, r.counted, r.planAnswer = request.Reply, map[string][]byte{}, validPlan
	off := r.exchange(r.off, request.Headers, request.Body)
	callsOff := r.planCalls
	on := r.exchange(r.on, request.Headers, request.Body)
	callsOn := r.planCalls
	again := r.exchange(r.again, request.Headers, request.Body)
	callsAgain := r.planCalls
	r.planAnswer = "The next step is to change the code."
	invalid := r.exchange(r.invalid, request.Headers, request.Body)
	callsInvalid := r.planCalls

	logs := r.off.log.String() + r.on.log.String() + r.again.log.String() + r.invalid.log.String()
	if strings.Contains(logs, "outcome=count_failed") || strings.Contains(logs, "outcome=engine_unavailable") {
		t.Fatalf("request %d: the engine gave no count", r.number)
	}
	if !slices.EqualFunc(on, again, bytes.Equal) || callsOn != callsAgain {
		r.fault("two bodies for the same input")
	}
	if !slices.EqualFunc(off, invalid, bytes.Equal) {
		r.fault("changed bodies after an invalid answer")
	}
	if len(off) != len(on) || len(on) == 0 {
		r.fault("requests with another number of model calls")
		return
	}
	r.countOutcome()
	outcome := ""
	if line := planLine.FindStringSubmatch(r.on.log.String()); line != nil {
		outcome = line[1]
		r.add("plan outcome "+outcome, 1)
	}
	for call := range on {
		r.checkBody(t, request.Body, off[call], on[call], call)
		r.checkPlanSection(t, off[call], on[call], section, outcome)
	}

	r.add("plan calls", callsOn)
	if max(callsOff, callsOn, callsAgain, callsInvalid) > 1 {
		r.fault("more than one plan call in a request")
	}
	_, packet := messagesOf(t, off[0])
	r.checkPlanRule(t, request.Body, packet != "", callsOff, callsOn, callsInvalid)
}

// checkPlanRule expects plan calls only for a request with a packet, and with valid answers only when the rule needs a new plan.
func (r *planRun) checkPlanRule(t *testing.T, clientBody []byte, hasPacket bool, callsOff, callsOn, callsInvalid int) {
	_, messages := readBody(t, clientBody)
	wantOn, wantInvalid := 0, 0
	if hasPacket {
		wantInvalid = 1 // No earlier request has a valid plan.
	}
	if hasPacket && r.needsPlan(messages) {
		wantOn = 1
	}
	if callsOff != 0 || callsOn != wantOn || callsInvalid != wantInvalid {
		r.fault("plan calls against the rule")
	}
	if callsOn > 0 {
		r.planned = append(r.planned, messages)
	}
}

// checkPlanSection expects the packet of the switch off, and after it only the plan section. A plan that does not fit is not there.
func (r *planRun) checkPlanSection(t *testing.T, off, on []byte, section, outcome string) {
	_, packetOff := messagesOf(t, off)
	_, packetOn := messagesOf(t, on)
	want := packetOff
	if outcome == "made" || outcome == "reused" {
		want += section
	}
	if packetOn != want {
		r.fault("changed texts before the plan")
	}
}

// needsPlan applies the rule of the page to the client messages only. An earlier plan is good when its request is the start of this
// request, and when no typed message and at most four steps came after it.
func (r *planRun) needsPlan(messages []openai.Message) bool {
	sameRow := func(a, b openai.Message) bool {
		return a.Role == b.Role && textOf(a.Content) == textOf(b.Content) && bytes.Equal(encodeJSON(a.ToolCalls), encodeJSON(b.ToolCalls))
	}
	for _, earlier := range slices.Backward(r.planned) {
		if len(earlier) > len(messages) || !slices.EqualFunc(earlier, messages[:len(earlier)], sameRow) {
			continue
		}
		steps := 0
		for _, message := range messages[len(earlier):] {
			if typedRow(message) {
				return true
			}
			if len(message.ToolCalls) > 0 {
				steps++
			}
		}
		return steps >= 5
	}
	return true
}
