// The Bubbletea model of the terminal interface. It reads one stream, /events
// of the endpoint, into the pipeline pane and the events pane. The notes pane
// holds the program's own text: the help, the answers to commands and the
// startup note, and the test chat of /chat.
//
// Update hands key and mouse messages to the handlers in input.go and the
// slash commands to commands.go. The events pane's lines are built in
// events_lines.go, and the panes are drawn in panes.go.

package app

import (
	"fmt"
	"strings"
	"time"

	"github.com/charmbracelet/bubbles/textarea"
	tea "github.com/charmbracelet/bubbletea"
	"github.com/charmbracelet/lipgloss"
	"github.com/itigges22/atlas-tui/internal/debuglog"
	"github.com/itigges22/atlas-tui/internal/pipelinestate"
	"github.com/itigges22/atlas-tui/internal/proxyclient"
	"github.com/itigges22/atlas-tui/internal/termtext"
)

type envelopeMsg struct {
	ev proxyclient.Envelope
}

// eventsStatusMsg is the state of the /events stream: "connected", or why it stopped.
type eventsStatusMsg string

// tickMsg fires every 100 ms to refresh the durations of running stages and drop old toasts.
type tickMsg time.Time

type tuiModel struct {
	proxyURL string
	events   chan proxyclient.Envelope
	// eventsStatus carries the state of the /events stream to the header.
	eventsStatus chan string
	eventsState  string

	// /demo sets this just before it quits; Run then starts the demo with
	// this length (short|medium|long).
	launchDemoLength string

	width  int
	height int

	state    pipelinestate.Pipeline
	envelope []proxyclient.Envelope
	maxLines int

	input textarea.Model
	// notes are the program's own text, oldest first.
	notes []string

	// Each scroll counts rows up from the newest row; 0 follows the newest.
	notesScroll    int
	eventsScroll   int
	pipelineScroll int

	hidePipeline bool
	hideEvents   bool
	// Tab flips this. False means that PgUp and PgDn scroll the events.
	pageKeysOnNotes bool

	// The drag selection of highlight-to-copy, in screen cells.
	selecting            bool
	selPane              string // "notes", "events" or "pipeline"
	selStartX, selStartY int
	selEndX, selEndY     int

	toasts   []toast
	quitting bool
}

// toast is one short notice over the header. handleTick drops it after ExpiresAt.
type toast struct {
	Body      string
	ExpiresAt time.Time
}

// showToast shows body over the header for 2.5 s, for example "copied 40 chars".
func (m *tuiModel) showToast(body string) {
	m.toasts = append(m.toasts, toast{
		Body:      body,
		ExpiresAt: time.Now().Add(2500 * time.Millisecond),
	})
}

// note adds text to the notes pane and shows the newest row.
func (m *tuiModel) note(body string) {
	m.notes = append(m.notes, body)
	m.notesScroll = 0
}

func newTUIModel(proxyURL string) tuiModel {
	ta := textarea.New()
	ta.Placeholder = "Type / for a command · ? for help"
	// bubbles draws Prompt on each wrapped line and numbers the lines by
	// default; the input is one command, so it gets neither.
	ta.Prompt = ""
	ta.ShowLineNumbers = false
	ta.CharLimit = 8000
	ta.SetWidth(80)
	ta.SetHeight(3)
	ta.Focus()

	return tuiModel{
		proxyURL:     proxyURL,
		events:       make(chan proxyclient.Envelope, 256),
		eventsStatus: make(chan string, 4),
		eventsState:  "connecting",
		state:        pipelinestate.New(),
		maxLines:     1000,
		input:        ta,
	}
}

func (m tuiModel) Init() tea.Cmd {
	return tea.Batch(
		waitForEnvelope(m.events),
		waitForEventsStatus(m.eventsStatus),
		tickEvery(100*time.Millisecond),
		textarea.Blink,
		// Some terminals and multiplexers (tmux, screen) send no first
		// resize; ask for the size so the first frame has it.
		tea.WindowSize(),
	)
}

func waitForEnvelope(ch <-chan proxyclient.Envelope) tea.Cmd {
	return func() tea.Msg {
		ev, ok := <-ch
		if !ok {
			return nil
		}
		return envelopeMsg{ev: ev}
	}
}

func waitForEventsStatus(ch <-chan string) tea.Cmd {
	return func() tea.Msg {
		return eventsStatusMsg(<-ch)
	}
}

func tickEvery(d time.Duration) tea.Cmd {
	return tea.Tick(d, func(t time.Time) tea.Msg {
		return tickMsg(t)
	})
}

func (m tuiModel) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
	switch msg := msg.(type) {
	case tea.KeyMsg:
		return m.handleKey(msg)

	case tea.MouseMsg:
		return m.handleMouse(msg)

	case tea.WindowSizeMsg:
		return m.handleWindowSize(msg)

	case envelopeMsg:
		return m.handleEnvelope(msg)

	case eventsStatusMsg:
		m.eventsState = string(msg)
		return m, waitForEventsStatus(m.eventsStatus)

	case tickMsg:
		return m.handleTick()

	case recordMsg:
		m.note(string(msg))
		return m, nil

	case chatMsg:
		m.note(string(msg))
		return m, nil
	}

	return m.forwardToInput(msg)
}

// handleWindowSize takes the terminal's new size and resizes the input.
func (m tuiModel) handleWindowSize(msg tea.WindowSizeMsg) (tea.Model, tea.Cmd) {
	// A drag-resize sends many equal sizes; repaint only for a change.
	if msg.Width == m.width && msg.Height == m.height {
		return m, nil
	}
	m.width = msg.Width
	m.height = msg.Height
	m.input.SetWidth(max(20, msg.Width-2))
	// A full repaint, so no row of the earlier size stays on the screen.
	return m, tea.ClearScreen
}

// handleEnvelope applies one /events envelope to the pipeline state and the
// events log, then waits for the next one.
func (m tuiModel) handleEnvelope(msg envelopeMsg) (tea.Model, tea.Cmd) {
	m.state.Apply(msg.ev)
	m.envelope = append(m.envelope, msg.ev)
	if len(m.envelope) > m.maxLines {
		m.envelope = m.envelope[len(m.envelope)-m.maxLines:]
	}
	debuglog.Log("event", msg.ev.Type, map[string]interface{}{
		"stage": msg.ev.Stage, "payload": msg.ev.Payload,
	})
	return m, waitForEnvelope(m.events)
}

// handleTick drops the toasts that have expired. The next frame also shows
// the new durations of running stages.
func (m tuiModel) handleTick() (tea.Model, tea.Cmd) {
	if len(m.toasts) > 0 {
		now := time.Now()
		kept := m.toasts[:0]
		for _, t := range m.toasts {
			if t.ExpiresAt.After(now) {
				kept = append(kept, t)
			}
		}
		m.toasts = kept
	}
	return m, tickEvery(100 * time.Millisecond)
}

// extractPaneSelection returns the text of a drag selection in a pane, from
// the pane's snapshot of the last View. The selection takes whole rows, cut
// to the columns of the first and the last row; the text has no ANSI codes,
// and rows outside the pane's window are clamped to it.
func extractPaneSelection(paneName string, startY, endY, startX, endX int) string {
	pane := findPaneByName(paneName)
	if pane == nil || len(pane.lines) == 0 {
		return ""
	}
	if startY > endY {
		startY, endY = endY, startY
		startX, endX = endX, startX
	}
	if startY < pane.topY {
		startY = pane.topY
	}
	if endY > pane.bottomY {
		endY = pane.bottomY
	}
	if endY < pane.topY || startY > pane.bottomY {
		return ""
	}
	// windowLines puts blank rows above short content, and pane.lines does
	// not hold them, so screen row Y is line viewStart + (Y - topY) - padTop.
	paneH := pane.bottomY - pane.topY + 1
	visible := min(max(len(pane.lines)-pane.viewStart, 0), paneH)
	padTop := paneH - visible
	rowStart := max((startY-pane.topY)-padTop, 0)
	rowEnd := (endY - pane.topY) - padTop
	if rowEnd < 0 {
		// Both ends are in the blank rows: nothing to copy.
		return ""
	}
	startLine := max(pane.viewStart+rowStart, 0)
	endLine := min(pane.viewStart+rowEnd, len(pane.lines)-1)
	if startLine > endLine {
		return ""
	}
	var out []string
	for i := startLine; i <= endLine; i++ {
		raw := termtext.StripANSI(pane.lines[i])
		if i == startLine && i == endLine {
			lo, hi := startX, endX
			if lo > hi {
				lo, hi = hi, lo
			}
			raw = termtext.ClipColumns(raw, lo-pane.leftX, hi-pane.leftX)
		} else if i == startLine {
			raw = termtext.ClipColumns(raw, startX-pane.leftX, len(raw))
		} else if i == endLine {
			raw = termtext.ClipColumns(raw, 0, endX-pane.leftX)
		}
		out = append(out, raw)
	}
	return strings.TrimRight(strings.Join(out, "\n"), "\n ")
}

// scrollPane moves the named pane by delta rows: a positive delta goes toward
// older rows. The scroll stays within the lines that the pane drew last.
func (m *tuiModel) scrollPane(name string, delta int) {
	var scroll *int
	switch name {
	case "notes":
		scroll = &m.notesScroll
	case "events":
		scroll = &m.eventsScroll
	case "pipeline":
		scroll = &m.pipelineScroll
	default:
		return
	}
	limit := 0
	if pane := findPaneByName(name); pane != nil {
		limit = len(pane.lines)
	}
	*scroll = min(max(*scroll+delta, 0), limit)
}

// pageKeysPane names the pane that PgUp and PgDn scroll. With the events
// hidden, that is the notes.
func (m tuiModel) pageKeysPane() string {
	if m.pageKeysOnNotes || m.hideEvents {
		return "notes"
	}
	return "events"
}

// scrollPaneAt scrolls the pane under (x, y), or the notes when the pointer
// is between the panes.
func (m *tuiModel) scrollPaneAt(x, y, delta int) {
	if pane := findPane(x, y); pane != nil {
		m.scrollPane(pane.name, delta)
		return
	}
	m.scrollPane("notes", delta)
}

func (m tuiModel) View() string {
	if m.quitting {
		return ""
	}
	// Draw with a default size until the first WindowSizeMsg arrives.
	width, height := m.width, m.height
	if width <= 0 {
		width = 100
	}
	if height <= 0 {
		height = 30
	}
	sel := selectionState{}
	if m.selecting {
		sel = selectionState{
			pane:   m.selPane,
			startY: m.selStartY, endY: m.selEndY,
			startX: m.selStartX, endX: m.selEndX,
		}
	}
	out := layoutFullScreen(fullScreenView{
		header:         renderHeader(m.proxyURL, m.eventsState, width),
		pipeline:       &m.state,
		events:         m.envelope,
		notes:          m.notes,
		inputView:      m.input.View(),
		inputValue:     m.input.Value(),
		notesScroll:    m.notesScroll,
		eventsScroll:   m.eventsScroll,
		pipelineScroll: m.pipelineScroll,
		hidePipeline:   m.hidePipeline,
		hideEvents:     m.hideEvents,
		pageKeysPane:   m.pageKeysPane(),
		sel:            sel,
	}, width, height)
	if len(m.toasts) > 0 {
		out = overlayToast(out, m.toasts[len(m.toasts)-1].Body, width)
	}
	return out
}

// toastStyle is reverse video: of all the ANSI styles, terminals keep it best.
var toastStyle = lipgloss.NewStyle().
	Reverse(true).
	Bold(true).
	Padding(0, 1)

// overlayToast puts the toast over the right end of the header row. The
// header is one styled string, so a cut there breaks no box border.
func overlayToast(rendered, body string, width int) string {
	if body == "" || width < 30 {
		return rendered
	}
	idx := strings.IndexByte(rendered, '\n')
	if idx < 0 {
		return rendered
	}
	head := rendered[:idx]
	rest := rendered[idx:]
	styled := toastStyle.Render(body)
	tw := lipgloss.Width(styled)
	if tw > width-4 {
		max := width - 6
		if max < 8 {
			return rendered
		}
		styled = toastStyle.Render(termtext.Truncate(body, max))
		tw = lipgloss.Width(styled)
	}
	headW := lipgloss.Width(head)
	if headW <= tw {
		return styled + rest
	}
	// Keep the leftmost (headW - tw) columns of the header as plain text and
	// put the toast after them.
	plainRunes := []rune(termtext.StripANSI(head))
	keep := max(len(plainRunes)-tw, 0)
	return string(plainRunes[:keep]) + styled + rest
}

// paneSnapshot is where a pane was drawn in the last View, so that the mouse
// handler can find the pane and the line under a screen cell.
//
//	name          — "notes", "events" or "pipeline"
//	topY/bottomY  — the inclusive screen rows of the pane's content
//	leftX/rightX  — the inclusive screen columns of the pane's content
//	viewStart     — the index in lines of the first row shown
//	lines         — every line of the pane, with ANSI styles
type paneSnapshot struct {
	name                         string
	topY, bottomY, leftX, rightX int
	viewStart                    int
	lines                        []string
}

// paneSnaps are the panes of the last View. layoutFullScreen writes them and
// Update reads them; the program has one model, so they need no lock.
var paneSnaps []paneSnapshot

// findPane returns the snapshot whose bounds contain (x, y), or nil.
func findPane(x, y int) *paneSnapshot {
	for i := range paneSnaps {
		p := &paneSnaps[i]
		if y >= p.topY && y <= p.bottomY &&
			x >= p.leftX && x <= p.rightX {
			return p
		}
	}
	return nil
}

// findPaneByName returns the snapshot of the named pane, or nil when the last
// View did not draw it.
func findPaneByName(name string) *paneSnapshot {
	for i := range paneSnaps {
		if paneSnaps[i].name == name {
			return &paneSnaps[i]
		}
	}
	return nil
}

// renderHeader draws the top row: the program's name, the endpoint and the
// state of its event stream.
func renderHeader(proxyURL, eventsState string, width int) string {
	left := lipgloss.NewStyle().
		Bold(true).
		Background(lipgloss.Color("63")).
		Foreground(lipgloss.Color("231")).
		Padding(0, 1).
		Render("ATLAS TUI")
	right := lipgloss.NewStyle().
		Background(lipgloss.Color("236")).
		Foreground(lipgloss.Color("251")).
		Padding(0, 1).
		Render(fmt.Sprintf("%s · events: %s", proxyURL, eventsState))
	gap := max(width-lipgloss.Width(left)-lipgloss.Width(right), 1)
	return left + strings.Repeat(" ", gap) + right
}
