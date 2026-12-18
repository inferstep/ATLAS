// The panes of the screen, from top to bottom: the header, the pipeline (one
// row for each stage), the notes (the program's own text), the events (one
// row for each /events envelope) and the command input. Each function here
// draws from the state that it is given.

package app

import (
	"fmt"
	"strings"
	"time"

	"github.com/charmbracelet/lipgloss"
	"github.com/charmbracelet/x/ansi"
	"github.com/itigges22/atlas-tui/internal/pipelinestate"
	"github.com/itigges22/atlas-tui/internal/proxyclient"
	"github.com/itigges22/atlas-tui/internal/termtext"
)

var (
	bordStyle = lipgloss.NewStyle().
			Border(lipgloss.RoundedBorder()).
			BorderForeground(lipgloss.Color("240"))

	bordStyleFocused = lipgloss.NewStyle().
				Border(lipgloss.RoundedBorder()).
				BorderForeground(lipgloss.Color("117"))

	titleStyle = lipgloss.NewStyle().
			Foreground(lipgloss.Color("117")).
			Bold(true)

	dimStyle = lipgloss.NewStyle().Foreground(lipgloss.Color("245"))

	okStyle   = lipgloss.NewStyle().Foreground(lipgloss.Color("42"))
	failStyle = lipgloss.NewStyle().Foreground(lipgloss.Color("196"))
	runStyle  = lipgloss.NewStyle().Foreground(lipgloss.Color("214"))
)

// pipelineLines returns one row for each stage, or a waiting row when no stage has started.
func pipelineLines(p *pipelinestate.Pipeline, width int) []string {
	stages := p.Stages()
	if len(stages) == 0 {
		return []string{dimStyle.Render("waiting for events…")}
	}
	all := make([]string, 0, len(stages))
	for _, s := range stages {
		all = append(all, renderPipelineRow(s, width))
	}
	return all
}

func renderPipelineRow(s *pipelinestate.Stage, width int) string {
	icon, style := stageIcon(s)
	name := lipgloss.NewStyle().Width(16).Render(termtext.Truncate(termtext.VisibleControls(s.Name), 16))
	status := style.Width(8).Render(stageStatusLabel(s))
	// Truncate to the cell width — content wider than the Width(8) cell
	// would soft-wrap and push the whole row onto a second line.
	dur := dimStyle.Width(8).Render(termtext.Truncate(formatDuration(s.Duration()), 8))
	detail := dimStyle.Render(termtext.Truncate(termtext.VisibleControls(s.Detail), max(0, width-40)))
	return fmt.Sprintf("%s  %s %s %s %s", icon, name, status, dur, detail)
}

func stageIcon(s *pipelinestate.Stage) (string, lipgloss.Style) {
	if s.Running() {
		return runStyle.Render("⚙"), runStyle
	}
	if s.Success {
		return okStyle.Render("✓"), okStyle
	}
	return failStyle.Render("✗"), failStyle
}

func stageStatusLabel(s *pipelinestate.Stage) string {
	if s.Running() {
		return "RUN"
	}
	if s.Success {
		return "OK"
	}
	return "FAIL"
}

func formatDuration(d time.Duration) string {
	if d < time.Second {
		return fmt.Sprintf("%dms", d.Milliseconds())
	}
	return fmt.Sprintf("%.1fs", d.Seconds())
}

// eventsLines returns one row for each envelope, oldest first.
func eventsLines(events []proxyclient.Envelope, width int) []string {
	all := make([]string, 0, len(events))
	for _, ev := range events {
		all = append(all, formatEventLine(ev, width))
	}
	return all
}

// notesLines wraps the notes to the pane's width, with a blank row between
// two notes. A note can hold text that the user set or typed, so its control
// characters are made visible.
func notesLines(notes []string, width int) []string {
	var all []string
	for i, n := range notes {
		if i > 0 {
			all = append(all, "")
		}
		all = append(all, termtext.WrapPlain(termtext.VisibleControls(n), width)...)
	}
	return all
}

// selectionStyle shows the rows of a drag selection that a release will copy.
var selectionStyle = lipgloss.NewStyle().Reverse(true)

// applySelectionOverlay shows in reverse video the rows of rendered (one
// pane's window, "\n"-joined) that the drag selection covers. paneTopY is the
// screen row of the window's first row, and paneRows its number of rows. The
// selected rows lose their own styles, because terminals mix reverse video
// with other styles in different ways.
func applySelectionOverlay(rendered, paneName string, sel selectionState,
	paneTopY, paneRows int) string {
	if sel.pane == "" || sel.pane != paneName || paneRows <= 0 {
		return rendered
	}
	lo, hi := sel.startY, sel.endY
	if lo > hi {
		lo, hi = hi, lo
	}
	paneBottomY := paneTopY + paneRows - 1
	if hi < paneTopY || lo > paneBottomY {
		return rendered
	}
	if lo < paneTopY {
		lo = paneTopY
	}
	if hi > paneBottomY {
		hi = paneBottomY
	}
	startRow := lo - paneTopY
	endRow := hi - paneTopY
	lines := strings.Split(rendered, "\n")
	for i := startRow; i <= endRow && i < len(lines); i++ {
		lines[i] = selectionStyle.Render(stripPaneANSI(lines[i]))
	}
	return strings.Join(lines, "\n")
}

// stripPaneANSI removes the CSI sequences from a pane line for the selection
// overlay. It is not termtext.StripANSI: any other escape loses only its ESC
// and the byte after it, so the text of an OSC sequence stays.
func stripPaneANSI(s string) string {
	var b strings.Builder
	b.Grow(len(s))
	i := 0
	for i < len(s) {
		c := s[i]
		if c == 0x1b && i+1 < len(s) {
			next := s[i+1]
			if next == '[' {
				j := i + 2
				for j < len(s) {
					if s[j] >= 0x40 && s[j] <= 0x7e {
						j++
						break
					}
					j++
				}
				i = j
				continue
			}
			i += 2
			continue
		}
		b.WriteByte(c)
		i++
	}
	return b.String()
}

// windowLines slices a flat lines list to a (height)-tall window
// shifted up by `scroll` rows, padding short content with blanks at
// the top so the newest entry stays anchored at the bottom. Returns
// (rendered_joined, all_lines, viewStart) where viewStart is the
// absolute index of the first VISIBLE non-pad line.
func windowLines(all []string, height, scroll int) (string, []string, int) {
	total := len(all)
	if height <= 0 {
		return "", all, 0
	}
	if total == 0 {
		out := make([]string, height)
		return strings.Join(out, "\n"), all, 0
	}
	maxScroll := total - height
	if maxScroll < 0 {
		maxScroll = 0
	}
	if scroll > maxScroll {
		scroll = maxScroll
	}
	if scroll < 0 {
		scroll = 0
	}
	end := total - scroll
	start := end - height
	if start < 0 {
		start = 0
	}
	out := append([]string(nil), all[start:end]...)
	for len(out) < height {
		out = append([]string{""}, out...)
	}
	return strings.Join(out, "\n"), all, start
}

// slashCommandList drives the hint above the input. Keep the frequent commands first.
var slashCommandList = []string{
	"/help", "/hide", "/show", "/copy", "/mouse", "/record", "/chat", "/demo", "/quit",
}

// renderSlashHint shows a one-line list of slash commands matching
// the current prefix. Renders empty when the prefix matches nothing
// (e.g. "/foobar" — let the unknown-command error explain itself).
func renderSlashHint(value string, width int) string {
	prefix := strings.TrimSpace(value)
	matches := []string{}
	for _, c := range slashCommandList {
		if strings.HasPrefix(c, prefix) {
			matches = append(matches, c)
		}
	}
	if len(matches) == 0 {
		return ""
	}
	header := lipgloss.NewStyle().
		Foreground(lipgloss.Color("141")).
		Bold(true).
		Render("commands:")
	body := dimStyle.Render(strings.Join(matches, "  "))
	line := header + " " + body
	if lipgloss.Width(line) > width {
		line = ansi.Truncate(line, width, "")
	}
	return line
}

// selectionState carries the user's drag-in-progress info into
// layoutFullScreen so the overlay can highlight the active range.
// Empty pane name = no selection in flight.
type selectionState struct {
	pane         string
	startY, endY int
	startX, endX int
}

// headerH is the row of the header at the top. It has no border.
const headerH = 1

// fullScreenView is everything one full-screen render draws from, read off the
// model by View.
type fullScreenView struct {
	header   string
	pipeline *pipelinestate.Pipeline
	events   []proxyclient.Envelope
	notes    []string

	inputView, inputValue string

	notesScroll, eventsScroll, pipelineScroll int

	hidePipeline, hideEvents bool

	// pageKeysPane is the pane that PgUp and PgDn scroll: "notes" or "events".
	pageKeysPane string

	sel selectionState
}

// layoutFullScreen draws the whole screen: the header, then the boxes of the
// panes that are shown and the input box. It records each pane's screen
// bounds in paneSnaps for the mouse.
func layoutFullScreen(v fullScreenView, width, height int) string {
	if width <= 0 || height <= 0 {
		return ""
	}
	// A box's border takes 2 columns; a very narrow terminal still gets a 10-column pane.
	innerW := max(width, 20) - 2

	inputBox := renderInputBox(v.inputValue, v.inputView, innerW)
	notes := notesLines(v.notes, innerW-2)
	pipelineH, notesH, eventsH := layoutPaneHeights(len(v.pipeline.Stages()), len(notes),
		v.hidePipeline, v.hideEvents, lipgloss.Height(inputBox), height)

	paneSnaps = paneSnaps[:0]
	parts := []string{v.header}
	topY := headerH
	if !v.hidePipeline {
		parts = append(parts, renderPaneBox("pipeline", " Pipeline ", pipelineLines(v.pipeline, innerW),
			v.pipelineScroll, topY, pipelineH, innerW, v.sel))
		topY += pipelineH
	}
	parts = append(parts, renderPaneBox("notes", paneTitle("Notes", v.pageKeysPane == "notes"), notes,
		v.notesScroll, topY, notesH, innerW, v.sel))
	topY += notesH
	if !v.hideEvents {
		parts = append(parts, renderPaneBox("events", paneTitle("Events", v.pageKeysPane == "events"),
			eventsLines(v.events, innerW), v.eventsScroll, topY, eventsH, innerW, v.sel))
	}
	parts = append(parts, inputBox)
	return lipgloss.JoinVertical(lipgloss.Left, parts...)
}

// layoutPaneHeights shares the rows that the header and the input leave
// between the boxes of the pipeline, the notes and the events. Each height
// counts the box's title and borders; a hidden pane gets 0 rows. The events
// are the main view: the notes get the rows of their text, at most a third.
func layoutPaneHeights(stageCount, noteRows int, hidePipeline, hideEvents bool, inputH, height int) (int, int, int) {
	pipelineH := 0
	if !hidePipeline {
		pipelineH = min(max(stageCount, 1)+3, 10) // title + stage rows + 2 border
	}
	free := height - headerH - pipelineH - inputH
	need := 8 // 4 rows each for the notes and the events
	if hideEvents {
		need = 4
	}
	if free < need {
		// Shrink the pipeline to its 4-row minimum before the boxes go below their minimum.
		give := min(max(pipelineH-4, 0), need-free)
		pipelineH -= give
		free += give
	}
	if hideEvents {
		return pipelineH, max(free, 4), 0
	}
	notesH := max(min(noteRows+3, free/3), 4)
	return pipelineH, notesH, max(free-notesH, 4)
}

// paneTitle is the title of the notes or the events box. The pane that PgUp
// and PgDn scroll shows those keys in its title.
func paneTitle(name string, pageKeys bool) string {
	if pageKeys {
		return " " + name + " · PgUp/PgDn "
	}
	return " " + name + " "
}

// renderPaneBox draws one pane in a box under its title: the window of lines
// that scroll selects, with the rows of a drag selection highlighted. topY is
// the screen row of the box's top border, and boxH the box's rows. It records
// the pane's screen bounds in paneSnaps.
func renderPaneBox(name, title string, lines []string, scroll, topY, boxH, innerW int,
	sel selectionState) string {
	contentH := max(boxH-3, 1) // title + 2 border
	contentTopY := topY + 2    // top border + title
	rendered, all, viewStart := windowLines(lines, contentH, scroll)
	rendered = applySelectionOverlay(rendered, name, sel, contentTopY, contentH)
	paneSnaps = append(paneSnaps, paneSnapshot{
		name:      name,
		topY:      contentTopY,
		bottomY:   contentTopY + contentH - 1,
		leftX:     1,
		rightX:    innerW - 2, // a column short of the border, clear of styles at the right edge
		viewStart: viewStart,
		lines:     all,
	})
	return bordStyle.Width(innerW).Render(titleStyle.Render(title) + "\n" + rendered)
}

// renderInputBox draws the command input, with the matching commands above it
// while the input starts with "/".
func renderInputBox(inputValue, inputView string, innerW int) string {
	box := bordStyleFocused.Width(innerW).Render(titleStyle.Render(" Command ") + "\n" + inputView)
	if !strings.HasPrefix(inputValue, "/") {
		return box
	}
	if hint := renderSlashHint(inputValue, innerW); hint != "" {
		return hint + "\n" + box
	}
	return box
}
