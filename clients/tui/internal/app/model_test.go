// Tests for the Bubbletea model — drive Update directly with synthetic
// messages and assert on the resulting state. Skips teatest's harness
// because direct Update calls give the same coverage with less plumbing.

package app

import (
	"fmt"
	"reflect"
	"strings"
	"testing"
	"time"
	"unicode/utf8"

	tea "github.com/charmbracelet/bubbletea"
	"github.com/charmbracelet/lipgloss"
	"github.com/charmbracelet/x/ansi"
	"github.com/itigges22/atlas-tui/internal/proxyclient"
)

// keyMsg builds a tea.KeyMsg matching what the runtime sends for a
// named key (e.g. "enter", "pgup").
func keyMsg(s string) tea.KeyMsg {
	switch s {
	case "enter":
		return tea.KeyMsg(tea.Key{Type: tea.KeyEnter})
	case "ctrl+c":
		return tea.KeyMsg(tea.Key{Type: tea.KeyCtrlC})
	case "pgup":
		return tea.KeyMsg(tea.Key{Type: tea.KeyPgUp})
	case "pgdown":
		return tea.KeyMsg(tea.Key{Type: tea.KeyPgDown})
	case "tab":
		return tea.KeyMsg(tea.Key{Type: tea.KeyTab})
	}
	// Default: treat as a single rune.
	return tea.KeyMsg(tea.Key{Type: tea.KeyRunes, Runes: []rune(s)})
}

// sized returns a model that has already received a WindowSizeMsg.
func sized(width, height int) tuiModel {
	m := newTUIModel("http://test")
	updated, _ := m.Update(tea.WindowSizeMsg{Width: width, Height: height})
	return updated.(tuiModel)
}

// withStages returns a sized model with n pipeline stages started and
// enough notes that every pane renders at its full budget.
func withStages(t *testing.T, width, height, n int) tuiModel {
	t.Helper()
	m := sized(width, height)
	now := float64(time.Now().UnixNano()) / 1e9
	for i := 0; i < n; i++ {
		updated, _ := m.Update(envelopeMsg{ev: proxyclient.Envelope{
			EventID: fmt.Sprintf("e%d", i), Type: proxyclient.EvtStageStart,
			Stage: fmt.Sprintf("stage%d", i), Timestamp: now,
			Payload: map[string]interface{}{},
		}})
		m = updated.(tuiModel)
	}
	for i := 0; i < height; i++ {
		m.note(fmt.Sprintf("note %d", i))
	}
	return m
}

// submit types text into the input and presses Enter.
func submit(m tuiModel, text string) (tuiModel, tea.Cmd) {
	m.input.SetValue(text)
	updated, cmd := m.Update(keyMsg("enter"))
	return updated.(tuiModel), cmd
}

func TestEmptyEnterDoesNothing(t *testing.T) {
	m, cmd := submit(sized(80, 30), "")
	if len(m.notes) != 0 || cmd != nil || m.quitting {
		t.Errorf("notes = %q, command = %v, quitting = %v; want nothing", m.notes, cmd != nil, m.quitting)
	}
}

// Text that is not a command gets a note that names /chat and
// `atlas connect`, and "?" alone shows the help. The input is empty after each.
func TestEnterAnswersTextInTheNotes(t *testing.T) {
	cases := []struct {
		input string
		want  string
	}{
		{"fix the snake game", "/chat MESSAGE"},
		{"fix the snake game", "atlas connect"},
		{"?", "/help  (or ?)"},
		{"/help", "/help  (or ?)"},
	}
	for _, c := range cases {
		t.Run(c.input, func(t *testing.T) {
			m, _ := submit(sized(80, 30), c.input)
			if len(m.notes) != 1 || !strings.Contains(m.notes[0], c.want) {
				t.Errorf("notes = %q, want one note with %q", m.notes, c.want)
			}
			if m.input.Value() != "" {
				t.Errorf("input = %q, want it empty", m.input.Value())
			}
		})
	}
}

func TestEnterRunsASlashCommand(t *testing.T) {
	m, cmd := submit(sized(80, 30), "/quit")
	if !m.quitting {
		t.Error("/quit did not quit")
	}
	if cmd == nil {
		t.Fatal("/quit returned no command")
	}
	if _, quits := cmd().(tea.QuitMsg); !quits {
		t.Errorf("/quit's command sends %T, want tea.QuitMsg", cmd())
	}
}

// A key with no binding of its own is typed into the textarea.
func TestUnboundInputReachesTheTextarea(t *testing.T) {
	updated, _ := sized(80, 30).Update(keyMsg("a"))
	if got := updated.(tuiModel).input.Value(); got != "a" {
		t.Errorf("input = %q, want the typed key", got)
	}
}

func TestEnvelopeMsgUpdatesPipelineState(t *testing.T) {
	m := sized(80, 30)
	updated, _ := m.Update(envelopeMsg{ev: proxyclient.Envelope{
		EventID: "e1", Type: proxyclient.EvtStageStart, Stage: "phase2",
		Timestamp: 1.0, Payload: map[string]interface{}{},
	}})
	m = updated.(tuiModel)
	stages := m.state.Stages()
	if len(stages) != 1 || stages[0].Name != "phase2" {
		t.Fatalf("envelope didn't reach state: stages = %v", stages)
	}
	if len(m.envelope) != 1 {
		t.Errorf("envelope log length = %d, want 1", len(m.envelope))
	}
}

// The header shows the state of the /events stream, and the model waits for
// the next state.
func TestTheHeaderShowsTheStateOfTheEventStream(t *testing.T) {
	m := sized(120, 30)
	if !strings.Contains(ansi.Strip(m.View()), "events: connecting") {
		t.Error("the header does not show the state before the first one arrives")
	}
	updated, cmd := m.Update(eventsStatusMsg("connected"))
	if !strings.Contains(ansi.Strip(updated.(tuiModel).View()), "http://test · events: connected") {
		t.Error("the header does not show the new state")
	}
	if cmd == nil {
		t.Error("the model does not wait for the next state")
	}
}

func TestTickDropsTheExpiredToasts(t *testing.T) {
	m := sized(80, 30)
	m.toasts = []toast{{Body: "old", ExpiresAt: time.Now().Add(-time.Second)},
		{Body: "new", ExpiresAt: time.Now().Add(time.Minute)}}
	updated, cmd := m.Update(tickMsg(time.Now()))
	if got := updated.(tuiModel).toasts; len(got) != 1 || got[0].Body != "new" {
		t.Errorf("toasts = %+v, want only the new one", got)
	}
	if cmd == nil {
		t.Error("the tick does not come again")
	}
}

// The frame shows its panes, also before the terminal has sent its size:
// some terminals never send the first one, and the user must not be stuck on
// a placeholder.
func TestViewShowsThePanes(t *testing.T) {
	cases := []struct {
		name  string
		model tuiModel
	}{
		{"sized 120x40", sized(120, 40)},
		{"before the first size", newTUIModel("http://test")},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			view := c.model.View()
			for _, want := range []string{"Pipeline", "Notes", "Events", "Command", "waiting for events…"} {
				if !strings.Contains(view, want) {
					t.Errorf("view missing %q", want)
				}
			}
		})
	}
}

// The rendered frame is exactly as tall as the terminal: one row over pushes
// the top of the alt screen out of view. That holds for any number of stages,
// with the hint row of a "/" input, and with panes hidden.
func TestViewHeightMatchesTerminal(t *testing.T) {
	cases := []struct {
		name                     string
		width, height            int
		stages                   int
		input                    string
		hidePipeline, hideEvents bool
		show                     string // a text the frame must show as well
	}{
		{name: "100x30, no stage", width: 100, height: 30, stages: 0},
		{name: "100x30, one stage", width: 100, height: 30, stages: 1},
		{name: "100x30, four stages", width: 100, height: 30, stages: 4},
		{name: "100x30, twelve stages", width: 100, height: 30, stages: 12},
		{name: "80x24", width: 80, height: 24, stages: 2},
		{name: "120x40", width: 120, height: 40, stages: 2},
		{name: "a slash input", width: 100, height: 30, stages: 1, input: "/", show: "commands:"},
		{name: "panes hidden", width: 100, height: 30, stages: 1, hidePipeline: true, hideEvents: true},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			m := withStages(t, c.width, c.height, c.stages)
			m.input.SetValue(c.input)
			m.hidePipeline, m.hideEvents = c.hidePipeline, c.hideEvents
			view := m.View()
			if got := lipgloss.Height(view); got != c.height {
				t.Errorf("view height = %d, want %d", got, c.height)
			}
			if !strings.Contains(view, c.show) {
				t.Errorf("view missing %q", c.show)
			}
		})
	}
}

// Each pane's snapshot holds the screen rows and columns its text fills, so
// the mouse finds the pane, and the pane's title is on the row just above. A
// hidden pane has no snapshot, and the other panes share its rows. The frame is
// 120x40 with two stages: the header is row 0, and the input box, titled
// "Command", is the last six rows.
func TestPaneSnapshotsMatchTheFrame(t *testing.T) {
	type bounds struct {
		name                         string
		topY, bottomY, leftX, rightX int
		titled                       bool // the row above topY holds the pane's title
	}
	cases := []struct {
		name                     string
		hidePipeline, hideEvents bool
		panes                    []bounds // paneSnaps, in order
	}{
		{"all shown", false, false, []bounds{{"pipeline", 3, 4, 1, 116, true},
			{"notes", 8, 13, 1, 116, true}, {"events", 17, 32, 1, 116, true}}},
		{"pipeline hidden", true, false, []bounds{
			{"notes", 3, 10, 1, 116, true}, {"events", 14, 32, 1, 116, true}}},
		{"events hidden", false, true, []bounds{
			{"pipeline", 3, 4, 1, 116, true}, {"notes", 8, 32, 1, 116, true}}},
	}
	titles := map[string]string{"pipeline": "Pipeline", "notes": "Notes", "events": "Events"}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			m := withStages(t, 120, 40, 2)
			m.hidePipeline, m.hideEvents = c.hidePipeline, c.hideEvents
			rows := strings.Split(ansi.Strip(m.View()), "\n")
			if len(rows) != 40 {
				t.Fatalf("frame has %d rows, want 40", len(rows))
			}
			var got []bounds
			for _, p := range paneSnaps {
				titled := strings.Contains(rows[p.topY-1], titles[p.name])
				got = append(got, bounds{p.name, p.topY, p.bottomY, p.leftX, p.rightX, titled})
			}
			if !reflect.DeepEqual(got, c.panes) {
				t.Errorf("snapshots = %+v, want %+v", got, c.panes)
			}
			if !strings.Contains(rows[35], "Command") {
				t.Errorf("row 35 = %q, want the input box's title", rows[35])
			}
		})
	}
}

// formatEventLine truncates styled lines by visible width — a byte
// slice would spend the budget on escape codes and cut mid-sequence.
func TestFormatEventLineTruncatesByVisibleWidth(t *testing.T) {
	ev := proxyclient.Envelope{Type: proxyclient.EvtError, Stage: "phase2", Timestamp: 1.0,
		Payload: map[string]interface{}{"message": strings.Repeat("x", 200)}}
	line := formatEventLine(ev, 40)
	if got := lipgloss.Width(line); got != 40 {
		t.Errorf("visible width = %d, want exactly 40", got)
	}
	if !utf8.ValidString(line) {
		t.Errorf("truncated line is invalid UTF-8")
	}
}

// A pane with fewer lines than rows has blank rows above them; a selection
// maps each screen row past those blank rows to its line.
func TestExtractPaneSelectionSkipsTheBlankRowsAbove(t *testing.T) {
	old := paneSnaps
	defer func() { paneSnaps = old }()
	// Five rows (5..9) and three lines: rows 5 and 6 are blank.
	paneSnaps = []paneSnapshot{{name: "events", topY: 5, bottomY: 9, leftX: 1, rightX: 60,
		lines: []string{"one", "two", "three"}}}
	if got := extractPaneSelection("events", 7, 8, 1, 60); got != "one\ntwo" {
		t.Errorf("rows 7-8 = %q, want %q", got, "one\ntwo")
	}
	if got := extractPaneSelection("events", 5, 6, 1, 60); got != "" {
		t.Errorf("the blank rows = %q, want nothing", got)
	}
}

// A selection is cut to the columns of its first and its last row, in each
// direction of the drag, and to the rows that the pane shows.
func TestExtractPaneSelectionCutsColumnsAndRows(t *testing.T) {
	old := paneSnaps
	defer func() { paneSnaps = old }()
	// Rows 5 to 9 show the lines "alpha one" to "echo five". Column 1 is the first character.
	paneSnaps = []paneSnapshot{{name: "events", topY: 5, bottomY: 9, leftX: 1, rightX: 60, viewStart: 1,
		lines: []string{"above", "alpha one", "bravo two", "charlie three", "delta four", "echo five", "below"}}}
	for _, c := range []struct {
		name                       string
		startY, endY, startX, endX int
		want                       string
	}{
		{"one row, left to right", 6, 6, 7, 10, "two"},
		{"one row, right to left", 6, 6, 10, 7, "two"},
		{"more rows, top to bottom", 5, 7, 7, 8, "one\nbravo two\ncharlie"},
		{"more rows, bottom to top", 7, 5, 8, 7, "one\nbravo two\ncharlie"},
		{"starts above the pane", 2, 6, 7, 6, "one\nbravo"},
		{"starts above the pane and ends in its first row", 2, 5, 10, 7, "one"},
		{"ends below the pane", 8, 12, 7, 5, "four\necho"},
	} {
		t.Run(c.name, func(t *testing.T) {
			if got := extractPaneSelection("events", c.startY, c.endY, c.startX, c.endX); got != c.want {
				t.Errorf("selection = %q, want %q", got, c.want)
			}
		})
	}
}

// The selected rows lose their own styles and show in reverse video. The
// other rows do not change.
func TestTheSelectedRowsShowInReverseVideo(t *testing.T) {
	old := lipgloss.ColorProfile()
	defer lipgloss.SetColorProfile(old)
	lipgloss.SetColorProfile(0) // termenv.TrueColor: without a terminal, lipgloss writes no styles
	// The pane shows these rows on the screen rows 5 to 7.
	rendered := "\x1b[31mone\x1b[0m\n\x1b[31mtwo\x1b[0m\n\x1b[31mthree\x1b[0m"
	for _, c := range []struct {
		name         string
		startY, endY int
		want         string
	}{
		{"one row", 6, 6, "\x1b[31mone\x1b[0m\n\x1b[7mtwo\x1b[0m\n\x1b[31mthree\x1b[0m"},
		{"bottom to top", 7, 6, "\x1b[31mone\x1b[0m\n\x1b[7mtwo\x1b[0m\n\x1b[7mthree\x1b[0m"},
		{"starts above the pane", 2, 5, "\x1b[7mone\x1b[0m\n\x1b[31mtwo\x1b[0m\n\x1b[31mthree\x1b[0m"},
		{"ends below the pane", 7, 12, "\x1b[31mone\x1b[0m\n\x1b[31mtwo\x1b[0m\n\x1b[7mthree\x1b[0m"},
	} {
		t.Run(c.name, func(t *testing.T) {
			sel := selectionState{pane: "events", startY: c.startY, endY: c.endY}
			if got := applySelectionOverlay(rendered, "events", sel, 5, 3); got != c.want {
				t.Errorf("rows = %q, want %q", got, c.want)
			}
		})
	}
}

// The wheel scrolls the pane under the cursor. A left press there starts a
// selection, and a release with no drag ends it without copying anything.
func TestMouseScrollsAndSelectsThePaneUnderIt(t *testing.T) {
	old := paneSnaps
	defer func() { paneSnaps = old }()
	paneSnaps = []paneSnapshot{{name: "events", topY: 5, bottomY: 9, leftX: 1, rightX: 60,
		lines: []string{"one", "two", "three", "four", "five", "six"}}}
	m := sized(80, 30)

	updated, _ := m.Update(tea.MouseMsg{X: 10, Y: 6, Action: tea.MouseActionPress, Button: tea.MouseButtonWheelUp})
	m = updated.(tuiModel)
	if m.eventsScroll != 3 {
		t.Errorf("events scroll after a wheel turn up = %d, want 3", m.eventsScroll)
	}

	updated, _ = m.Update(tea.MouseMsg{X: 10, Y: 6, Action: tea.MouseActionPress, Button: tea.MouseButtonLeft})
	m = updated.(tuiModel)
	if !m.selecting {
		t.Error("a left press in a pane did not start a selection")
	}
	if m.selPane != "events" {
		t.Errorf("selection pane = %q, want events", m.selPane)
	}

	updated, _ = m.Update(tea.MouseMsg{X: 10, Y: 6, Action: tea.MouseActionRelease, Button: tea.MouseButtonLeft})
	m = updated.(tuiModel)
	if m.selecting {
		t.Error("the release did not end the selection")
	}
	if len(m.toasts) != 0 {
		t.Errorf("a click with no drag showed %+v, want nothing copied", m.toasts)
	}
}

// The events are the main view. At 160x45 with one stage, the events have the
// free rows: 27 with no note, and 20 after /help, which takes 8 rows of notes.
func TestEventsGetTheFreeRowsAt160x45(t *testing.T) {
	rows := func() (notes, events int) {
		for _, p := range paneSnaps {
			switch p.name {
			case "notes":
				notes = p.bottomY - p.topY + 1
			case "events":
				events = p.bottomY - p.topY + 1
			}
		}
		return notes, events
	}
	m := withStages(t, 160, 45, 1)
	m.notes = nil
	m.View()
	if notes, events := rows(); notes != 1 || events != 27 {
		t.Errorf("no note: notes %d rows, events %d rows; want 1 and 27", notes, events)
	}
	m, _ = submit(m, "/help")
	m.View()
	if notes, events := rows(); notes != 8 || events != 20 {
		t.Errorf("after /help: notes %d rows, events %d rows; want 8 and 20", notes, events)
	}
}

// PgUp and PgDn scroll the events at start. Tab moves them to the notes, and
// Tab again moves them back. The title of the pane they scroll shows the keys.
func TestPageKeysFollowTheTab(t *testing.T) {
	m := withStages(t, 80, 30, 2)
	m.View()
	updated, _ := m.Update(keyMsg("pgup"))
	m = updated.(tuiModel)
	if m.eventsScroll <= 0 || m.notesScroll != 0 {
		t.Errorf("PgUp: events scroll %d, notes scroll %d; want events above 0 and notes 0",
			m.eventsScroll, m.notesScroll)
	}
	updated, _ = m.Update(keyMsg("pgdown"))
	m = updated.(tuiModel)
	if m.eventsScroll != 0 {
		t.Errorf("PgDn: events scroll %d, want 0", m.eventsScroll)
	}
	updated, _ = m.Update(keyMsg("tab"))
	m = updated.(tuiModel)
	if view := ansi.Strip(m.View()); !strings.Contains(view, "Notes · PgUp/PgDn") {
		t.Errorf("after Tab, the frame has no %q title", "Notes · PgUp/PgDn")
	}
	updated, _ = m.Update(keyMsg("pgup"))
	m = updated.(tuiModel)
	if m.notesScroll <= 0 {
		t.Errorf("PgUp after Tab: notes scroll %d, want above 0", m.notesScroll)
	}
	updated, _ = m.Update(keyMsg("tab"))
	m = updated.(tuiModel)
	if pane := m.pageKeysPane(); pane != "events" {
		t.Errorf("second Tab: PgUp and PgDn scroll %q, want events", pane)
	}
}

// With the events hidden, PgUp and PgDn scroll the notes even before Tab.
func TestPageKeysScrollTheNotesWhenEventsAreHidden(t *testing.T) {
	m := withStages(t, 80, 30, 2)
	m, _ = submit(m, "/hide events")
	m.View()
	updated, _ := m.Update(keyMsg("pgup"))
	if got := updated.(tuiModel).notesScroll; got <= 0 {
		t.Errorf("notes scroll after PgUp = %d, want above 0", got)
	}
}
