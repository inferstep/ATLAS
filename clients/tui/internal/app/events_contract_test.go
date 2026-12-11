package app

import (
	"bytes"
	"encoding/json"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"testing"

	"github.com/itigges22/atlas-tui/internal/pipelinestate"
	"github.com/itigges22/atlas-tui/internal/proxyclient"
)

// Every event the proxy streams must have a case in appendChatEvent.
//
// There was no test for this, and an event type shipped that the TUI could not
// render: a content-loop recovery streamed `agent_loop_recovery`, the user saw
// a stream stop and a new turn begin with nothing said in between, and the
// reliability harness flagged it as a protocol defect on 2 of 28 sessions.
// Located by scanning source, the same way the harness does, so a file move
// cannot silently empty either side.
func TestEveryStreamedEventTypeIsRenderable(t *testing.T) {
	emitted := proxyStreamedEvents(t) // type -> where
	if len(emitted) == 0 {
		t.Fatal("found no ctx.Stream call sites — the scan is broken, not the contract")
	}

	handled := map[string]bool{}
	caseRE := regexp.MustCompile(`(?m)^\s*case ((?:"[a-z0-9_]+"(?:,\s*)?)+):`)
	litRE := regexp.MustCompile(`"([a-z0-9_]+)"`)
	tuiFiles, _ := filepath.Glob("*.go")
	for _, f := range tuiFiles {
		if strings.HasSuffix(f, "_test.go") {
			continue
		}
		src, err := os.ReadFile(f)
		if err != nil || !strings.Contains(string(src), "appendChatEvent") {
			continue
		}
		for _, m := range caseRE.FindAllStringSubmatch(string(src), -1) {
			for _, lit := range litRE.FindAllStringSubmatch(m[1], -1) {
				handled[lit[1]] = true
			}
		}
	}

	// Types deliberately not rendered as chat, with the reason. Anything else
	// missing is the defect this test exists to catch.
	exempt := map[string]string{
		"token": "token deltas are streamed for throughput accounting, never shown as a chat line",
	}
	var missing []string
	for typ, where := range emitted {
		if handled[typ] || exempt[typ] != "" {
			continue
		}
		missing = append(missing, typ+" (emitted in services/proxy/"+where+")")
	}
	sort.Strings(missing)
	if len(missing) > 0 {
		t.Errorf("the proxy streams %d event type(s) the TUI cannot render:\n  %s\n"+
			"Add a case in appendChatEvent, or exempt it here with the reason.",
			len(missing), strings.Join(missing, "\n  "))
	}
}

// The 4.0 endpoint ends each engine stage with an outcome and no success
// flag. The terminal read the missing flag as false and showed each completed
// stage as failed. This test runs the endpoint's own producer test in the
// proxy module, which serializes the events of a completed and of a rejected
// engine request, and reads those bytes as the terminal does.
func TestEndpointStageEventsReadAsTheirOutcome(t *testing.T) {
	byOutcome, raw := producedStageEvents(t)
	for _, tc := range []struct {
		outcome       string
		wantSuccess   bool
		wantMark      string
		wantCancelled bool
	}{
		{"complete", true, "✓", false},
		{"engine_rejected", false, "✗", true},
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
		if envelopeLooksCancelled(ev) != tc.wantCancelled {
			t.Errorf("%s: cancellation filter hides it = %v, want %v",
				tc.outcome, envelopeLooksCancelled(ev), tc.wantCancelled)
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

// proxyStreamedEvents maps each event type the proxy streams to a file that
// streams it. It walks the whole module, so a file moved into a package stays
// in the scan.
func proxyStreamedEvents(t *testing.T) map[string]string {
	t.Helper()
	emitted := map[string]string{}
	streamRE := regexp.MustCompile(`ctx\.Stream\(\s*"([a-z0-9_]+)"`)
	proxyDir := filepath.Join(tuiModuleRoot(t), "..", "..", "services", "proxy")
	if _, err := os.Stat(proxyDir); err != nil {
		// A skip here would pass in silence once the proxy moves.
		t.Fatalf("the proxy this contract reads is not at ../../services/proxy: %v", err)
	}
	err := filepath.WalkDir(proxyDir, func(path string, entry fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if entry.IsDir() || !strings.HasSuffix(path, ".go") || strings.HasSuffix(path, "_test.go") {
			return nil
		}
		src, err := os.ReadFile(path)
		if err != nil {
			return err
		}
		for _, m := range streamRE.FindAllStringSubmatch(string(src), -1) {
			if _, seen := emitted[m[1]]; !seen {
				emitted[m[1]] = entry.Name()
			}
		}
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	return emitted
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
