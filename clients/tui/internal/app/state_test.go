// Tests for how the TUI draws the pipeline state: a failed stage, and the
// pane before any stage has started.

package app

import (
	"strings"
	"testing"
	"time"

	"github.com/itigges22/atlas-tui/internal/pipelinestate"
)

// A stage that ended without success shows an icon and the label FAIL.
func TestAFailedStageRendersFailState(t *testing.T) {
	failed := &pipelinestate.Stage{Name: "pr_cot", StartedAt: time.Unix(1, 0), EndedAt: time.Unix(2, 0), Success: false}
	icon, _ := stageIcon(failed)
	if icon == "" {
		t.Fatal("stageIcon empty")
	}
	if stageStatusLabel(failed) != "FAIL" {
		t.Errorf("label = %q, want FAIL", stageStatusLabel(failed))
	}
}

func TestThePipelinePaneWaitsBeforeTheFirstStage(t *testing.T) {
	p := pipelinestate.New()
	if got := strings.Join(pipelineLines(&p, 80), "\n"); !strings.Contains(got, "waiting for events") {
		t.Errorf("got %q, want the waiting text", got)
	}
}
