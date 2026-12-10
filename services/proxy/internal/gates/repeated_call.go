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

// CheckCall examines the last two executions in proposal order. The caller supplies
// evidence again on each request so a retry cannot increase the count.
func (g *LoopGate) CheckCall(task []Execution, proposal openai.ToolCall) error {
	if !g.Enabled || len(task) < 2 {
		return nil
	}
	first, last := task[len(task)-2], task[len(task)-1]
	if !first.hasVisibleResult() || !last.hasVisibleResult() || first.Call.ID == last.Call.ID ||
		first.ResultText != last.ResultText {
		return nil
	}
	name := proposal.Function.Name
	if name == "" || first.Call.Function.Name != name || last.Call.Function.Name != name {
		return nil
	}
	if !json.Valid([]byte(proposal.Function.Arguments)) {
		return nil
	}
	args := openai.CanonicalJSON(proposal.Function.Arguments)
	if args != openai.CanonicalJSON(first.Call.Function.Arguments) ||
		args != openai.CanonicalJSON(last.Call.Function.Arguments) {
		return nil
	}
	return fmt.Errorf("tool %q already ran twice with the same arguments and the same result", name)
}
