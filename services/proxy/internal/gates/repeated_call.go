package gates

import (
	"encoding/json"
	"fmt"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

// Execution pairs a proposal with the visible result from the current task.
// An unresolved proposal has an empty ResultID and interrupts a run of matching executions.
type Execution struct {
	Call       openai.ToolCall
	ResultID   string
	ResultText string
}

func (e Execution) hasVisibleResult() bool {
	return e.Call.ID != "" && e.ResultID == e.Call.ID && e.ResultText != ""
}

// CheckCalls examines the last two executions in proposal order. The caller supplies
// evidence again on each request so a retry cannot increase the count.
func (g *LoopGate) CheckCalls(task []Execution, proposals []openai.ToolCall) *Failure {
	if !g.Enabled || len(task) < 2 {
		return nil
	}
	first, last := task[len(task)-2], task[len(task)-1]
	if !first.hasVisibleResult() || !last.hasVisibleResult() || first.Call.ID == last.Call.ID ||
		first.ResultText != last.ResultText {
		return nil
	}
	name := first.Call.Function.Name
	if name == "" || last.Call.Function.Name != name {
		return nil
	}
	args := openai.CanonicalJSON(first.Call.Function.Arguments)
	if !json.Valid([]byte(args)) || args != openai.CanonicalJSON(last.Call.Function.Arguments) {
		return nil
	}
	for i, proposal := range proposals {
		if proposal.Function.Name == name && args == openai.CanonicalJSON(proposal.Function.Arguments) {
			return &Failure{Call: i + 1, Check: "loop", Reason: fmt.Sprintf("tool %q already ran twice with the same arguments and the same result", name)}
		}
	}
	return nil
}
