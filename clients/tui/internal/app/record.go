// /record: the view of the saved turns of the endpoint. The terminal interface
// gets them from the installed `atlas record --json` and reads no file of the
// sessions folder, so the saved format keeps one reader: the core.

package app

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"os"
	"os/exec"
	"strings"
	"time"

	tea "github.com/charmbracelet/bubbletea"
	"github.com/itigges22/atlas-tui/internal/proxyclient"
)

// recordFormatVersion is the format version of the saved turns that this view reads.
const recordFormatVersion = 1

// recordTimeLimit is how long /record waits for `atlas record`. A test makes it shorter.
var recordTimeLimit = 10 * time.Second

// recordMsg is the text of /record for the notes pane.
type recordMsg string

// savedTurn is the part of one saved turn that the view shows.
type savedTurn struct {
	FormatVersion int        `json:"format_version"`
	TurnID        string     `json:"turn_id"`
	TaskID        string     `json:"task_id"`
	Level         int        `json:"level"`
	Span          recordSpan `json:"span"`
	Summary       struct {
		Outcome          string `json:"outcome"`
		PromptTokens     *int   `json:"prompt_tokens"`
		CompletionTokens *int   `json:"completion_tokens"`
	} `json:"summary"`
	Events []proxyclient.Envelope `json:"events"`
}

type recordSpan struct {
	StartedAt float64 `json:"started_at"`
	EndedAt   float64 `json:"ended_at"`
}

// slashRecord runs `atlas record --json` in the background (/record [SESSION]).
func slashRecord(args []string) tea.Cmd {
	argv := []string{"record", "--json"}
	if len(args) > 0 {
		// "--" keeps a session name that starts with "-" from being read as an option.
		argv = append(argv, "--", args[0])
	}
	return func() tea.Msg { return recordMsg(runRecord(argv)) }
}

// runRecord runs the installed atlas command with argv and returns the text of the view.
func runRecord(argv []string) string {
	out, problem := runAtlas("/record", argv, "", nil, recordTimeLimit)
	if problem != "" {
		return problem
	}
	return recordText(out)
}

// runAtlas runs the installed atlas command with argv, with stdin as its standard
// input and with env added to the environment of atlas-tui. It returns the
// standard output, or the line for the notes pane when the command did not exit
// with status 0. slash is the command of the view that runs it, such as "/record".
func runAtlas(slash string, argv []string, stdin string, env []string, limit time.Duration) (out []byte, problem string) {
	program, err := exec.LookPath("atlas")
	if err != nil {
		return nil, slash + " needs the atlas command on PATH. Install ATLAS, then start atlas-tui again."
	}
	ctx, cancel := context.WithTimeout(context.Background(), limit)
	defer cancel()
	cmd := exec.CommandContext(ctx, program, argv...)
	cmd.Stdin = strings.NewReader(stdin)
	// For a name in both, the last value in Env wins.
	cmd.Env = append(os.Environ(), env...)
	// A child process that keeps the output open does not keep the view waiting.
	cmd.WaitDelay = time.Second
	out, err = cmd.Output()
	var exitErr *exec.ExitError
	switch {
	case ctx.Err() != nil:
		return nil, fmt.Sprintf("%s: atlas %s gave no answer in %g s.", slash, argv[0], limit.Seconds())
	case errors.As(err, &exitErr):
		return nil, lastLine(string(exitErr.Stderr), fmt.Sprintf("%s: atlas %s exited with status %d.", slash, argv[0], exitErr.ExitCode()))
	case err != nil:
		return nil, fmt.Sprintf("%s: cannot run atlas: %v", slash, err)
	}
	return out, ""
}

// lastLine returns the last line of text that is not empty, or otherwise when there is none.
func lastLine(text, otherwise string) string {
	lines := strings.Split(strings.TrimSpace(text), "\n")
	if last := strings.TrimSpace(lines[len(lines)-1]); last != "" {
		return last
	}
	return otherwise
}

// recordText returns the lines of the saved turns in out, with a blank line between two turns.
func recordText(out []byte) string {
	var turns []json.RawMessage
	if err := json.Unmarshal(out, &turns); err != nil {
		return "/record: the output of atlas record is not a list of turns."
	}
	if len(turns) == 0 {
		return "/record: there are no saved turns."
	}
	texts := make([]string, 0, len(turns))
	for _, raw := range turns {
		texts = append(texts, turnText(raw))
	}
	return strings.Join(texts, "\n\n")
}

// turnText returns the head line of one saved turn and a line for each of its
// events, as _turn_text in atlas/commands/record.py does.
func turnText(raw json.RawMessage) string {
	var turn savedTurn
	// A type error leaves the other fields filled, so the format version is read first.
	err := json.Unmarshal(raw, &turn)
	if turn.FormatVersion != recordFormatVersion {
		return fmt.Sprintf("Turn %s: format version %d, which this view cannot read.", turn.TurnID, turn.FormatVersion)
	}
	if err != nil {
		return fmt.Sprintf("Turn %s: the turn does not match format version %d.", turn.TurnID, recordFormatVersion)
	}
	summary := turn.Summary
	head := fmt.Sprintf("Turn %s (%s, level %d): %s, %.3f s", turn.TurnID, turn.TaskID, turn.Level,
		summary.Outcome, turn.Span.EndedAt-turn.Span.StartedAt)
	if summary.PromptTokens != nil && summary.CompletionTokens != nil {
		head += fmt.Sprintf(", %d prompt and %d completion tokens", *summary.PromptTokens, *summary.CompletionTokens)
	}
	lines := []string{head}
	for _, event := range turn.Events {
		lines = append(lines, eventText(event))
	}
	return strings.Join(lines, "\n")
}

// eventText returns the line of one saved event: the record type, the stage and
// the same details as event_text in atlas/commands/record.py. An unknown record
// type shows its type and its stage only.
func eventText(event proxyclient.Envelope) string {
	p := event.Payload
	kind := fmt.Sprint(p["record_type"])
	details := ""
	switch kind {
	case "stage", "request":
		details = fmt.Sprintf("%v, %s", p["outcome"], milliseconds(p["span"]))
	case "candidate":
		details = fmt.Sprintf("%v, no score", p["candidate_id"])
		if score, scored := p["p"]; scored {
			details = fmt.Sprintf("%v, p %v", p["candidate_id"], score)
		}
	case "verifier_score":
		details = fmt.Sprintf("%v, p %v, %s", p["target_id"], p["p"], milliseconds(p["span"]))
	case "gate":
		details = fmt.Sprint(p["decision"]) + candidateSuffix(p)
	case "repair":
		details = fmt.Sprintf("attempt %v", p["attempt"]) + candidateSuffix(p)
	case "checked_fact":
		details = fmt.Sprintf("%v, failed", p["check"])
		if p["passed"] == true {
			details = fmt.Sprintf("%v, passed", p["check"])
		}
	}
	return strings.TrimRight(fmt.Sprintf("  %-15s %-13s %s", kind, event.Stage, details), " ")
}

// candidateSuffix returns ", <candidate ID>" when the payload names a candidate.
func candidateSuffix(p map[string]interface{}) string {
	if id, present := p["candidate_id"]; present {
		return fmt.Sprintf(", %v", id)
	}
	return ""
}

// milliseconds returns the length of a saved span, rounded as Python's round() does.
func milliseconds(span interface{}) string {
	fields, _ := span.(map[string]interface{})
	started, _ := fields["started_at"].(float64)
	ended, _ := fields["ended_at"].(float64)
	return fmt.Sprintf("%d ms", int64(math.RoundToEven((ended-started)*1000)))
}
