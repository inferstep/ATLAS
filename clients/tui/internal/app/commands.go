// The slash commands of the input. Each answer goes to the notes pane or to a
// toast; no command calls the endpoint. /record and /chat run the installed atlas command.

package app

import (
	"encoding/base64"
	"fmt"
	"os"
	"os/exec"
	"strconv"
	"strings"

	tea "github.com/charmbracelet/bubbletea"
	"github.com/itigges22/atlas-tui/internal/proxyclient"
	"github.com/itigges22/atlas-tui/internal/termtext"
)

// copyToClipboard writes s to the system clipboard. Tries in order:
//  1. Local CLI tools — wl-copy / xclip / xsel / pbcopy (only useful
//     when the TUI is running on the same machine as the desktop).
//  2. OSC52 escape sequence — works over SSH because the TERMINAL
//     EMULATOR (iTerm2 / Kitty / WezTerm / Alacritty / modern xterm /
//     gnome-terminal with the option enabled / Windows Terminal /
//     Ghostty) intercepts ESC]52;c;<base64>BEL and pushes the payload
//     to the local clipboard. The user gets the right behavior whether
//     they ran `atlas-tui` locally or via ssh atlas-host.
//
// Returns nil on the first success. The OSC52 path only fails when we
// can't write to the TTY at all — even on terminals that don't support
// the sequence the write itself is silent (the escape is just ignored).
func copyToClipboard(s string) (err error) {
	// Named return so the deferred tty.Close() below can promote a
	// close-time error when the write itself succeeded.
	tools := [][]string{
		{"wl-copy"},
		{"xclip", "-selection", "clipboard"},
		{"xsel", "--clipboard", "--input"},
		{"pbcopy"},
	}
	for _, cmd := range tools {
		if _, err := exec.LookPath(cmd[0]); err != nil {
			continue
		}
		c := exec.Command(cmd[0], cmd[1:]...)
		c.Stdin = strings.NewReader(s)
		if err := c.Run(); err == nil {
			return nil
		}
	}
	// Fallback: OSC52. Bubble Tea has its own clipboard cmd in newer
	// versions, but emitting the sequence directly works without a
	// dependency bump and lets us return synchronously.
	encoded := base64.StdEncoding.EncodeToString([]byte(s))
	// Some terminals enforce a payload cap on OSC52 (~ 8KB historically).
	// Truncate so the user gets *something* in the clipboard rather than
	// nothing — the full text is still on the screen.
	if len(encoded) > 7500 {
		encoded = base64.StdEncoding.EncodeToString([]byte(s[:5500]))
	}
	tty, err := os.OpenFile("/dev/tty", os.O_WRONLY, 0)
	if err != nil {
		return fmt.Errorf("OSC52 fallback: %w", err)
	}
	// Bare `defer tty.Close()` would swallow buffered-write errors on a
	// writable fd (go/unhandled-writable-file-close). Wrap so we surface
	// the close failure when the write itself succeeded — otherwise the
	// caller thinks the copy went through.
	defer func() {
		if cerr := tty.Close(); cerr != nil && err == nil {
			err = fmt.Errorf("OSC52 tty close: %w", cerr)
		}
	}()
	if _, err = fmt.Fprintf(tty, "\x1b]52;c;%s\x07", encoded); err != nil {
		return fmt.Errorf("OSC52 write: %w", err)
	}
	return nil
}

// slashCommandHelp is the text of /help. Keep it in step with handleSlash.
const slashCommandHelp = `Commands
  /help  (or ?)       Show this help.
  /hide <pane>        Hide a pane: pipeline, events or all.
  /show <pane>        Show a pane: pipeline, events or all.
  /copy [N]           Copy the last N lines of the events pane (default 1).
  /mouse [on|off]     Turn mouse capture on or off. No argument = off.
  /demo [len]         Start the demo of one raw model request (short, medium or long).
  /record [SESSION]   Show the saved turns of the newest session, or of SESSION.
                      It runs atlas record, so the atlas command must be on PATH.
  /chat MESSAGE       Send MESSAGE to the test chat. The notes show the reply
                      and its saved turn. It runs atlas chat and atlas record.
  /quit               Exit.

This screen shows the stages and the events of the endpoint, and /chat sends
one test message. For work with a coding client, connect it with ` + "`atlas connect`" + `.

Keys
  Enter               Run the command.
  PgUp / PgDn         Scroll the pane whose title shows PgUp/PgDn by 10 rows.
  Tab                 Move PgUp / PgDn between the events and the notes.
  Mouse wheel         Scroll the pane under the pointer by 3 rows.
  Mouse drag          Copy the rows that you select.
  Ctrl+C / Ctrl+D     Exit.`

// handleSlash runs one slash command. quit is true when the program must stop.
func (m *tuiModel) handleSlash(input string) (cmd tea.Cmd, quit bool) {
	parts := strings.Fields(input)
	args := parts[1:]
	switch parts[0] {
	case "/help":
		m.note(slashCommandHelp)
		return nil, false
	case "/quit", "/exit":
		return tea.Quit, true
	case "/demo":
		return m.slashDemo(args)
	case "/hide":
		return m.slashPanes("/hide", args, true), false
	case "/show":
		return m.slashPanes("/show", args, false), false
	case "/mouse":
		return m.slashMouse(args), false
	case "/copy":
		m.slashCopy(args)
		return nil, false
	case "/record":
		return slashRecord(args), false
	case "/chat":
		return m.slashChat(input), false
	}
	m.note(fmt.Sprintf("unknown command %q. Type /help for the list.", parts[0]))
	return nil, false
}

// slashDemo quits so that Run can start the demo
// (/demo [short|medium|long]). The length selects the prompt.
func (m *tuiModel) slashDemo(args []string) (tea.Cmd, bool) {
	length := "medium"
	if len(args) > 0 {
		switch args[0] {
		case "short", "medium", "long":
			length = args[0]
		default:
			m.note("usage: /demo [short|medium|long]")
			return nil, false
		}
	}
	m.launchDemoLength = length
	return tea.Quit, true
}

// slashPanes hides or shows one pane, or all of them (/hide <pane>, /show <pane>).
func (m *tuiModel) slashPanes(name string, args []string, hide bool) tea.Cmd {
	if len(args) == 0 {
		m.note(name + " pipeline | events | all")
		return nil
	}
	m.applyPaneVisibility(args[0], hide)
	return nil
}

// slashMouse turns mouse capture on or off (/mouse [on|off]).
func (m *tuiModel) slashMouse(args []string) tea.Cmd {
	// No argument means "off": users type /mouse to select text with the
	// terminal, and a toggle would need the state, which the model does not keep.
	want := "off"
	if len(args) > 0 {
		want = strings.ToLower(args[0])
	}
	switch want {
	case "off":
		m.note("mouse capture OFF — drag-highlight to select, then your terminal's own hotkey copies (Ctrl+Shift+C on Linux, Cmd+C on Mac, right-click → Copy elsewhere). Wheel scroll won't work until /mouse on. Tip: launch with ATLAS_TUI_MOUSE=off atlas-tui to default to this.")
		return tea.DisableMouse
	case "on":
		m.note("mouse capture ON — the wheel scrolls the pane under the pointer. Hold Shift/Option while dragging to override capture for one selection.")
		return tea.EnableMouseCellMotion
	}
	m.note("/mouse on | off  (no arg = off)")
	return nil
}

// slashCopy copies the last N lines of the events pane to the system
// clipboard (/copy [N]), as plain text.
func (m *tuiModel) slashCopy(args []string) {
	n := 1
	if len(args) > 0 {
		if v, err := strconv.Atoi(args[0]); err == nil && v > 0 {
			n = v
		}
	}
	text := lastEventLines(m.envelope, n)
	if text == "" {
		m.showToast("/copy: no events to copy yet")
		return
	}
	if err := copyToClipboard(text); err != nil {
		m.showToast(fmt.Sprintf("/copy failed: %v", err))
		return
	}
	m.showToast(fmt.Sprintf("✓ copied %d chars", len(text)))
}

// lastEventLines returns the last n rows of the events pane as plain text, one row a line.
func lastEventLines(events []proxyclient.Envelope, n int) string {
	events = events[max(len(events)-n, 0):]
	lines := make([]string, 0, len(events))
	for _, ev := range events {
		// A width that cuts no row.
		lines = append(lines, termtext.StripANSI(formatEventLine(ev, 1<<16)))
	}
	return strings.Join(lines, "\n")
}

// applyPaneVisibility hides or shows the named pane: pipeline, events or all.
func (m *tuiModel) applyPaneVisibility(name string, hide bool) {
	verb := "shown"
	if hide {
		verb = "hidden"
	}
	switch strings.ToLower(name) {
	case "pipeline":
		m.hidePipeline = hide
	case "events":
		m.hideEvents = hide
	case "all":
		m.hidePipeline = hide
		m.hideEvents = hide
	default:
		m.note(fmt.Sprintf("unknown pane %q. Use: pipeline, events, all.", name))
		return
	}
	m.note(fmt.Sprintf("%s %s", name, verb))
}
