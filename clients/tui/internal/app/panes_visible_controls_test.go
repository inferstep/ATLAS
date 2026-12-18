package app

import (
	"strings"
	"testing"
	"unicode/utf8"

	"github.com/itigges22/atlas-tui/internal/pipelinestate"
	"github.com/itigges22/atlas-tui/internal/proxyclient"
)

// windowTitle is a harmless sequence that would set the terminal window's title.
const windowTitle = "\x1b]0;atlas test\x07"

// markedInTheOutput are the characters that must not reach the terminal: the
// end of windowTitle and the direction marks. "ESC [" is not among them,
// because the TUI's own styles use it.
const markedInTheOutput = "\x07\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f\u061c"

// Text from the endpoint reaches the terminal with its control characters and
// direction marks replaced by a visible mark, on each path that renders it.
// `shown` is what must be on the screen in their place.
func TestTextFromTheEndpointReachesTheTerminalWithItsControlsMarked(t *testing.T) {
	mark := "\uFFFD" // the replacement character, which termtext puts in place of each control
	pipeline := pipelinestate.New()
	pipeline.Apply(proxyclient.Envelope{Type: proxyclient.EvtStageStart, Stage: "plan" + windowTitle})
	demo := &demoModel{width: 80, height: 24, prompt: "fix" + windowTitle,
		reply: "\u202eword\u202c \u200fword" + windowTitle}
	for _, c := range []struct {
		name   string
		render func() string
		shown  string
	}{
		{"a stage of the pipeline", func() string { return renderPipelineRow(pipeline.ActiveStage(), 80) }, mark},
		{"a stage name cut after a letter of two bytes", func() string {
			return renderPipelineRow(&pipelinestate.Stage{Name: "abcdefghijklmn\xc3\xa9xyz"}, 80)
		}, "abcdefghijklmn\xc3\xa9"},
		{"a line of the events pane", func() string {
			return formatEventLine(proxyclient.Envelope{Type: proxyclient.EvtError, Payload: map[string]interface{}{"message": windowTitle}}, 120)
		}, mark},
		{"a note", func() string { return strings.Join(notesLines([]string{"x" + windowTitle}, 80), "\n") }, mark},
		{"the prompt and the reply of the demo", demo.View, "fix" + mark + "]0;atlas test" + mark},
		{"direction marks in the reply of the demo", demo.View, mark + "word" + mark + " " + mark + "word"},
	} {
		t.Run(c.name, func(t *testing.T) {
			got := c.render()
			if strings.Contains(got, "\x1b]") || strings.ContainsAny(got, markedInTheOutput) || !utf8.ValidString(got) ||
				!strings.Contains(got, c.shown) {
				t.Errorf("rendered %q; want %q in place of the controls, and none of them", got, c.shown)
			}
		})
	}
}
