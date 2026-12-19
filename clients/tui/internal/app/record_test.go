// Tests for /record: the view of the saved turns that `atlas record --json` prints.
// Each test puts a small fake `atlas` program on PATH.

package app

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	tea "github.com/charmbracelet/bubbletea"
)

// putFakeAtlas makes PATH hold only a folder with an `atlas` shell program that runs script.
func putFakeAtlas(t *testing.T, script string) {
	t.Helper()
	folder := t.TempDir()
	program := "#!/bin/sh\n" + script + "\n"
	if err := os.WriteFile(filepath.Join(folder, "atlas"), []byte(program), 0o755); err != nil {
		t.Fatal(err)
	}
	t.Setenv("PATH", folder)
}

// typeCommand types input, runs the command that it starts and returns the screen
// with only the notes shown.
func typeCommand(t *testing.T, input string) string {
	t.Helper()
	var model tea.Model = newTUIModel("http://localhost:8090")
	model, _ = model.Update(tea.WindowSizeMsg{Width: 160, Height: 60})
	m := model.(tuiModel)
	m.handleSlash("/hide all")
	cmd, _ := m.handleSlash(input)
	if cmd == nil {
		t.Fatalf("%s started no command", input)
	}
	model, _ = m.Update(cmd())
	return model.View()
}

func TestRecordShowsEachSavedTurnAndEvent(t *testing.T) {
	putFakeAtlas(t, `[ "$*" = "record --json" ] || { echo "atlas record: wrong arguments: $*" >&2; exit 2; }
printf '%s' '[{"format_version": 1, "session_id": "s1", "task_id": "task-1", "turn_id": "req-1", "level": 2,
 "span": {"started_at": 100, "ended_at": 106.5},
 "summary": {"outcome": "successful", "prompt_tokens": 812, "completion_tokens": 96},
 "events": [
  {"type": "stage_end", "stage": "session_wait", "payload": {"record_type": "stage", "outcome": "acquired", "span": {"started_at": 100, "ended_at": 100.002}}},
  {"type": "metric", "stage": "generation", "payload": {"record_type": "candidate", "candidate_id": "c1", "p": 0.31}},
  {"type": "metric", "stage": "generation", "payload": {"record_type": "candidate", "candidate_id": "c3"}},
  {"type": "metric", "stage": "verifier", "payload": {"record_type": "verifier_score", "target_id": "c1", "p": 0.31, "span": {"started_at": 102, "ended_at": 102.25}}},
  {"type": "metric", "stage": "form", "payload": {"record_type": "gate", "gate": "form", "decision": "repair", "candidate_id": "c1"}},
  {"type": "metric", "stage": "form", "payload": {"record_type": "repair", "gate": "form", "attempt": 1, "candidate_id": "c2"}},
  {"type": "metric", "stage": "checks", "payload": {"record_type": "checked_fact", "check": "lint", "passed": false}},
  {"type": "stage_end", "stage": "request", "payload": {"record_type": "request", "outcome": "complete", "span": {"started_at": 100, "ended_at": 106.5}}}
 ]}]'`)

	view := typeCommand(t, "/record")

	for _, want := range []string{
		"Turn req-1 (task-1, level 2): successful, 6.500 s, 812 prompt and 96 completion tokens",
		"stage           session_wait  acquired, 2 ms",
		"candidate       generation    c1, p 0.31",
		"candidate       generation    c3, no score",
		"verifier_score  verifier      c1, p 0.31, 250 ms",
		"gate            form          repair, c1",
		"repair          form          attempt 1, c2",
		"checked_fact    checks        lint, failed",
		"request         request       complete, 6500 ms",
	} {
		if !strings.Contains(view, want) {
			t.Errorf("the view has no line %q:\n%s", want, view)
		}
	}
}

func TestRecordPassesTheSessionAfterTheOptions(t *testing.T) {
	putFakeAtlas(t, `[ "$*" = "record --json -- session-a" ] && printf '[]' || echo "wrong arguments: $*" >&2`)

	view := typeCommand(t, "/record session-a")

	if !strings.Contains(view, "/record: there are no saved turns.") {
		t.Errorf("the view has no line for an empty list:\n%s", view)
	}
}

func TestRecordShowsAnUnknownRecordTypeAndAnotherFormatVersion(t *testing.T) {
	putFakeAtlas(t, `printf '%s' '[
 {"format_version": 1, "turn_id": "req-1", "task_id": "task-1", "level": 0, "span": {"started_at": 1, "ended_at": 2},
  "summary": {"outcome": "failed"},
  "events": [{"type": "metric", "stage": "probe", "payload": {"record_type": "new_kind", "x": 1}}]},
 {"format_version": 2, "turn_id": "req-2", "events": [{"type": "metric", "stage": "probe", "payload": {"record_type": "stage"}}]}]'`)

	view := typeCommand(t, "/record")

	for _, want := range []string{
		"Turn req-1 (task-1, level 0): failed, 1.000 s",
		"new_kind        probe",
		"Turn req-2: format version 2, which this view cannot read.",
	} {
		if !strings.Contains(view, want) {
			t.Errorf("the view has no line %q:\n%s", want, view)
		}
	}
	if strings.Contains(view, "stage           probe") {
		t.Errorf("the view shows an event of the format version 2 turn:\n%s", view)
	}
}

func TestRecordShowsNoRawEscapeOfASavedValue(t *testing.T) {
	putFakeAtlas(t, `printf '%s' '[{"format_version": 1, "turn_id": "req\u001b]0;pwned\u0007", "task_id": "t",
 "level": 1, "span": {"started_at": 1, "ended_at": 2}, "summary": {"outcome": "failed"}, "events": []}]'`)

	view := typeCommand(t, "/record")

	if strings.Contains(view, "\x1b]0;pwned") {
		t.Errorf("the view holds the raw escape sequence of the turn ID:\n%q", view)
	}
	if !strings.Contains(view, "Turn req\uFFFD]0;pwned\uFFFD (t, level 1)") {
		t.Errorf("the view does not show the turn ID with visible marks:\n%s", view)
	}
}

func TestRecordWithoutAtlasOnPathTellsTheUserToInstallIt(t *testing.T) {
	t.Setenv("PATH", t.TempDir())

	view := typeCommand(t, "/record")

	if !strings.Contains(view, "/record needs the atlas command on PATH. Install ATLAS") {
		t.Errorf("the view has no install line:\n%s", view)
	}
}

func TestRecordShowsTheErrorLineOfAFailedAtlasRecord(t *testing.T) {
	putFakeAtlas(t, `echo "Reading the sessions." >&2
echo "atlas record: There are no saved sessions in /home/u/.local/share/atlas/sessions." >&2
exit 1`)

	view := typeCommand(t, "/record")

	if !strings.Contains(view, "atlas record: There are no saved sessions in /home/u/.local/share/atlas/sessions.") {
		t.Errorf("the view has no error line:\n%s", view)
	}
	if strings.Contains(view, "Reading the sessions.") {
		t.Errorf("the view shows more than the last error line:\n%s", view)
	}
}

func TestRecordStopsAtTheTimeLimit(t *testing.T) {
	putFakeAtlas(t, `exec /bin/sleep 30`)
	recordTimeLimit = 200 * time.Millisecond
	t.Cleanup(func() { recordTimeLimit = 10 * time.Second })

	started := time.Now()
	view := typeCommand(t, "/record")

	if elapsed := time.Since(started); elapsed > 5*time.Second {
		t.Errorf("/record took %s", elapsed)
	}
	if !strings.Contains(view, "/record: atlas record gave no answer in 0.2 s.") {
		t.Errorf("the view has no time limit line:\n%s", view)
	}
}
