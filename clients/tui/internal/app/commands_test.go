// Tests for the slash commands: each answer, and the text that /copy takes.

package app

import (
	"strings"
	"testing"

	"github.com/itigges22/atlas-tui/internal/proxyclient"
)

// Each command answers in the notes, or quits.
func TestHandleSlash(t *testing.T) {
	cases := []struct {
		name  string
		input string
		sends bool   // returns a command to run
		quit  bool   // asks the program to quit
		note  string // text the one note contains; "" means no note
	}{
		{"help lists the commands", "/help", false, false, "/copy [N]"},
		{"quit quits", "/quit", true, true, ""},
		{"exit quits", "/exit", true, true, ""},
		{"demo quits to start the demo", "/demo short", true, true, ""},
		{"demo takes only a known length", "/demo huge", false, false, "usage: /demo"},
		{"hide a pane", "/hide events", false, false, "events hidden"},
		{"show a pane", "/show all", false, false, "all shown"},
		{"hide needs a pane", "/hide", false, false, "/hide pipeline | events | all"},
		{"an unknown pane is an error", "/hide files", false, false, `unknown pane "files"`},
		{"mouse on", "/mouse on", true, false, "mouse capture ON"},
		{"mouse with no argument is off", "/mouse", true, false, "mouse capture OFF"},
		{"mouse takes only on or off", "/mouse up", false, false, "/mouse on | off"},
		{"a removed command is unknown", "/diff", false, false, `unknown command "/diff"`},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			m := newTUIModel("http://localhost:8090")
			cmd, quit := m.handleSlash(c.input)
			if (cmd != nil) != c.sends || quit != c.quit {
				t.Errorf("command=%v quit=%v, want %v %v", cmd != nil, quit, c.sends, c.quit)
			}
			notes := strings.Join(m.notes, "\n")
			if c.note == "" && notes != "" {
				t.Errorf("notes = %q, want none", notes)
			}
			if !strings.Contains(notes, c.note) {
				t.Errorf("notes = %q, want %q", notes, c.note)
			}
		})
	}
}

func TestHideAndShowSetThePanes(t *testing.T) {
	m := newTUIModel("http://localhost:8090")
	m.handleSlash("/hide all")
	if !m.hidePipeline || !m.hideEvents {
		t.Errorf("after /hide all: pipeline hidden %v, events hidden %v", m.hidePipeline, m.hideEvents)
	}
	m.handleSlash("/show pipeline")
	if m.hidePipeline || !m.hideEvents {
		t.Errorf("after /show pipeline: pipeline hidden %v, events hidden %v", m.hidePipeline, m.hideEvents)
	}
	if m.handleSlash("/demo long"); m.launchDemoLength != "long" {
		t.Errorf("launchDemoLength = %q, want long", m.launchDemoLength)
	}
}

// /copy N takes the last N rows of the events pane as plain text.
func TestLastEventLinesTakesTheLastNRows(t *testing.T) {
	events := []proxyclient.Envelope{
		{Type: proxyclient.EvtError, Payload: map[string]interface{}{"message": "first"}},
		{Type: proxyclient.EvtError, Payload: map[string]interface{}{"message": "second"}},
		{Type: proxyclient.EvtError, Payload: map[string]interface{}{"message": "third"}},
	}
	got := lastEventLines(events, 2)
	lines := strings.Split(got, "\n")
	if len(lines) != 2 || !strings.Contains(lines[0], "second") || !strings.Contains(lines[1], "third") {
		t.Errorf("last 2 rows = %q, want the second and the third", got)
	}
	if strings.Contains(got, "\x1b") {
		t.Errorf("last 2 rows = %q, want no styles", got)
	}
	if got := lastEventLines(events, 10); strings.Count(got, "\n") != 2 {
		t.Errorf("more than there are = %q, want all three rows", got)
	}
	if got := lastEventLines(nil, 1); got != "" {
		t.Errorf("no events = %q, want nothing", got)
	}
}
