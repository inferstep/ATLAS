// Package candidates gives the place of the open turn of a client in the stage order of the V3 service.
package candidates

import (
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

// chainStages gives the V3 start stage for each number of failed checks in the open turn
// (docs/reports/4.0/evidence-chain.md, section "The repair").
// The names are the start_stage values of a V3 turn request. With no failed check, "" sends no request.
// 6 failed checks stop the turn. 6 is a start value, not a measured limit.
var chainStages = []string{"", "pr_cot", "refinement", "pr_cot", "refinement", "pr_cot"}

// Position is the place of the open turn in the stage order.
type Position struct {
	Stage  string // the start_stage of the next V3 request, or "" when the turn sends no request
	Failed []int  // the index in messages of each failed check result of the open turn, oldest first
	Stop   bool   // the turn used each stage; Stage is ""
}

// ChainPosition gives the position of the open turn: the messages after the last typed user message.
// The evidence chain has its own rule of a failed check.
func ChainPosition(messages []openai.Message, tools verifier.Tools) Position {
	failed := verifier.ReadWorkFacts(messages, tools).FailedChecks
	if len(failed) >= len(chainStages) {
		return Position{Failed: failed, Stop: true}
	}
	return Position{Stage: chainStages[len(failed)], Failed: failed}
}
