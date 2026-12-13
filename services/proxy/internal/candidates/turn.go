// Package candidates gives the place of the open turn of a client in the stage order of the V3 service.
package candidates

import (
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

// stages gives the V3 start stage for each number of failed checks in the open turn.
// The names are the start_stage values of a V3 turn request.
// With no failed check, the turn takes the first-request path (""). 6 failed checks stop the turn.
// 6 is a start value, not a measured limit.
var stages = []string{"", "pr_cot", "refinement", "candidates", "pr_cot", "refinement"}

// Position is the place of the open turn in the stage order.
type Position struct {
	Stage  string // the start_stage of the next V3 request, or "" for the first-request path
	Failed []int  // the index in messages of each failed check result of the open turn, oldest first
	Stop   bool   // the turn used each stage; Stage is ""
}

// TurnPosition gives the position of the open turn: the messages after the last typed user message.
func TurnPosition(messages []openai.Message, tools verifier.Tools) Position {
	failed := verifier.FailedChecks(messages, tools)
	if len(failed) >= len(stages) {
		return Position{Failed: failed, Stop: true}
	}
	return Position{Stage: stages[len(failed)], Failed: failed}
}
