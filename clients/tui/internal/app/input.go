// The model's answers to the keyboard and the mouse: the key bindings, the
// Enter that runs a command, the wheel, highlight-to-copy, and the textarea,
// which takes every key with no binding of its own. Update in model.go hands
// each key and mouse message here.

package app

import (
	"fmt"
	"strings"

	tea "github.com/charmbracelet/bubbletea"
	"github.com/itigges22/atlas-tui/internal/debuglog"
	"github.com/itigges22/atlas-tui/internal/termtext"
)

// notCommandNote answers text that is not a command.
const notCommandNote = "This text is not a command. For a test message, type /chat MESSAGE. " +
	"For work with a coding client, connect it with `atlas connect`. Type /help for the commands."

func (m tuiModel) handleKey(msg tea.KeyMsg) (tea.Model, tea.Cmd) {
	switch msg.String() {
	case "ctrl+c", "ctrl+d":
		m.quitting = true
		return m, tea.Quit
	case "tab":
		m.pageKeysOnNotes = !m.pageKeysOnNotes
		return m, nil
	case "pgup":
		m.scrollPane(m.pageKeysPane(), 10)
		return m, nil
	case "pgdown":
		m.scrollPane(m.pageKeysPane(), -10)
		return m, nil
	case "enter":
		return m.submitInput()
	}
	return m.forwardToInput(msg)
}

// submitInput runs the typed command. "?" is /help, and text that is not a
// command gets a note that names /chat and `atlas connect`.
func (m tuiModel) submitInput() (tea.Model, tea.Cmd) {
	text := strings.TrimSpace(m.input.Value())
	if text == "" {
		return m, nil
	}
	m.input.Reset()
	debuglog.Log("user", "input", map[string]interface{}{"text": text})
	if text == "?" {
		text = "/help"
	}
	if !strings.HasPrefix(text, "/") {
		m.note(notCommandNote)
		return m, nil
	}
	cmd, quit := m.handleSlash(text)
	if quit {
		m.quitting = true
	}
	return m, cmd
}

// handleMouse answers the mouse: the wheel scrolls the pane under the cursor,
// and a left drag selects text in a pane and copies it on release.
func (m tuiModel) handleMouse(msg tea.MouseMsg) (tea.Model, tea.Cmd) {
	if msg.Action == tea.MouseActionPress {
		switch msg.Button {
		case tea.MouseButtonWheelUp:
			m.scrollPaneAt(msg.X, msg.Y, 3)
			return m, nil
		case tea.MouseButtonWheelDown:
			m.scrollPaneAt(msg.X, msg.Y, -3)
			return m, nil
		}
	}
	// A press finds the pane under the pointer, motion moves the end of the
	// selection, and the release copies the text from the pane's snapshot.
	switch msg.Action {
	case tea.MouseActionPress:
		if msg.Button == tea.MouseButtonLeft {
			m.startSelection(msg)
		}
	case tea.MouseActionMotion:
		if m.selecting {
			m.selEndX, m.selEndY = msg.X, msg.Y
		}
	case tea.MouseActionRelease:
		if m.selecting {
			return m.copySelection()
		}
	}
	return m, nil
}

// startSelection starts a highlight-to-copy selection when a left press lands
// inside a pane.
func (m *tuiModel) startSelection(msg tea.MouseMsg) {
	if pane := findPane(msg.X, msg.Y); pane != nil {
		m.selecting = true
		m.selPane = pane.name
		m.selStartX, m.selStartY = msg.X, msg.Y
		m.selEndX, m.selEndY = msg.X, msg.Y
		debuglog.Log("mouse", "press", map[string]interface{}{
			"x": msg.X, "y": msg.Y, "pane": pane.name,
			"paneTopY": pane.topY, "paneBottomY": pane.bottomY,
			"viewStart": pane.viewStart, "lines": len(pane.lines),
		})
	}
}

// copySelection ends the selection on release and copies the text it covers
// to the clipboard. A click with no drag copies nothing.
func (m tuiModel) copySelection() (tea.Model, tea.Cmd) {
	selPane := m.selPane
	m.selecting = false
	dy := m.selEndY - m.selStartY
	if dy < 0 {
		dy = -dy
	}
	dx := m.selEndX - m.selStartX
	if dx < 0 {
		dx = -dx
	}
	// Pure click (no drag) → no copy.
	if dy == 0 && dx < 2 {
		return m, nil
	}
	text := extractPaneSelection(selPane,
		m.selStartY, m.selEndY,
		m.selStartX, m.selEndX)
	debuglog.Log("mouse", "release", map[string]interface{}{
		"pane":   selPane,
		"startX": m.selStartX, "startY": m.selStartY,
		"endX": m.selEndX, "endY": m.selEndY,
		"text_len": len(text),
		"preview":  termtext.Truncate(text, 60),
	})
	if text == "" {
		m.showToast("nothing to copy")
		return m, nil
	}
	if err := copyToClipboard(text); err != nil {
		m.showToast(fmt.Sprintf("copy failed: %v", err))
		return m, nil
	}
	m.showToast(fmt.Sprintf("✓ copied %d chars from %s pane",
		len(text), selPane))
	return m, nil
}

// forwardToInput hands a message that no handler took to the textarea.
func (m tuiModel) forwardToInput(msg tea.Msg) (tea.Model, tea.Cmd) {
	if m.quitting {
		return m, nil
	}
	var cmd tea.Cmd
	m.input, cmd = m.input.Update(msg)
	return m, cmd
}
