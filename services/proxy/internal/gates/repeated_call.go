package gates

import (
	"fmt"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/transcript"
)

// CheckCalls flags a proposal that repeats the last two calls of the current task when
// both calls have the same visible result. The caller derives the history from each
// request again, so a retry cannot increase the count.
func (g *LoopGate) CheckCalls(history transcript.Transcript, proposals []openai.ToolCall) *Failure {
	if !g.Enabled {
		return nil
	}
	last, repeated := lastRepeatedExecution(history)
	if !repeated {
		return nil
	}
	for i, proposal := range proposals {
		next := transcript.Fact{Kind: transcript.ToolCall, Name: proposal.Function.Name, Arguments: proposal.Function.Arguments}
		if next.SameToolRequest(last) {
			return &Failure{Call: i + 1, Check: "loop", Reason: fmt.Sprintf("tool %q already ran twice with the same arguments and the same result", last.Name)}
		}
	}
	return nil
}

// lastRepeatedExecution returns the last call of the current task. It reports true when the call
// before it made the same request, and both calls have one equal visible result.
func lastRepeatedExecution(history transcript.Transcript) (transcript.Fact, bool) {
	var calls []transcript.Fact
	results := make(map[string][]string)
	for _, fact := range history.Facts {
		if fact.Task != history.Task {
			continue
		}
		if fact.Kind == transcript.ToolCall {
			calls = append(calls, fact)
		}
		if call, ok := history.CallForResult(fact); ok && fact.Text != nil {
			results[call.ID] = append(results[call.ID], *fact.Text)
		}
	}
	if len(calls) < 2 {
		return transcript.Fact{}, false
	}
	first, last := calls[len(calls)-2], calls[len(calls)-1]
	a, b := results[first.ID], results[last.ID]
	// Count each execution once. A second result for one call is not a second execution.
	sameResult := len(a) == 1 && len(b) == 1 && a[0] != "" && a[0] == b[0]
	return last, first.ID != last.ID && sameResult && first.SameToolRequest(last)
}
