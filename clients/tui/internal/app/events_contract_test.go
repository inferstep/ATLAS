package app

import (
	"bytes"
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"

	"github.com/itigges22/atlas-tui/internal/pipelinestate"
	"github.com/itigges22/atlas-tui/internal/proxyclient"
)

// The 4.0 endpoint ends each engine stage with an outcome and no success
// flag. The terminal read the missing flag as false and showed each completed
// stage as failed. This test runs the endpoint's own producer test in the
// proxy module, which serializes the events of a completed and of a rejected
// engine request, and reads those bytes as the terminal does.
func TestEndpointStageEventsReadAsTheirOutcome(t *testing.T) {
	byOutcome, raw := producedStageEvents(t)
	for _, tc := range []struct {
		outcome     string
		wantSuccess bool
		wantMark    string
	}{
		{"complete", true, "✓"},
		{"engine_rejected", false, "✗"},
	} {
		ev, ok := byOutcome[tc.outcome]
		if !ok {
			t.Fatalf("the producer wrote no %s event; it wrote:\n%s", tc.outcome, raw)
		}
		if _, has := ev.Payload["success"]; has || ev.Type != proxyclient.EvtStageEnd {
			t.Fatalf("expected a stage_end with no success flag, got %+v", ev)
		}
		pipeline := pipelinestate.New()
		pipeline.Apply(ev)
		stage := pipeline.Stages()[0]
		if stage.Running() || stage.Success != tc.wantSuccess {
			t.Errorf("%s: pipeline stage running=%v success=%v, want ended with success=%v",
				tc.outcome, stage.Running(), stage.Success, tc.wantSuccess)
		}
		if mark := summarizePayload(ev); !strings.HasPrefix(mark, tc.wantMark) {
			t.Errorf("%s: event line %q, want it to start with %s", tc.outcome, mark, tc.wantMark)
		}
	}
}

// producedStageEvents runs the endpoint's producer test,
// TestDebugFormatStageEvent in services/proxy/internal/endpoint, and decodes
// the events it wrote as terminal envelopes, keyed by their outcome. It also
// returns the bytes that the producer wrote.
func producedStageEvents(t *testing.T) (map[string]proxyclient.Envelope, []byte) {
	t.Helper()
	out := filepath.Join(t.TempDir(), "stage-events.jsonl")
	producer := exec.Command("go", "test", "-count=1", "-run", "^TestDebugFormatStageEvent$", "./internal/endpoint")
	producer.Dir = filepath.Join(tuiModuleRoot(t), "..", "..", "services", "proxy")
	producer.Env = append(os.Environ(), "ATLAS_STAGE_EVENTS_OUT="+out)
	if output, err := producer.CombinedOutput(); err != nil {
		t.Fatalf("the proxy's producer test failed: %v\n%s", err, output)
	}
	raw, err := os.ReadFile(out)
	if err != nil {
		t.Fatal(err)
	}
	byOutcome := map[string]proxyclient.Envelope{}
	for _, line := range bytes.Split(bytes.TrimSpace(raw), []byte("\n")) {
		var ev proxyclient.Envelope
		if err := json.Unmarshal(line, &ev); err != nil {
			t.Fatalf("decode %s: %v", line, err)
		}
		outcome, _ := ev.Payload["outcome"].(string)
		byOutcome[outcome] = ev
	}
	return byOutcome, raw
}

// tuiModuleRoot is the folder of the TUI's go.mod, found from the test's own
// folder upward, so a test reads the same files from any package of the module.
func tuiModuleRoot(t *testing.T) string {
	t.Helper()
	dir, err := os.Getwd()
	if err != nil {
		t.Fatal(err)
	}
	for {
		if _, err := os.Stat(filepath.Join(dir, "go.mod")); err == nil {
			return dir
		}
		parent := filepath.Dir(dir)
		if parent == dir {
			t.Fatal("no go.mod in the test's folder or above it")
		}
		dir = parent
	}
}
