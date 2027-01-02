// Tests for the demo of one raw model request. httptest.NewServer stands in
// for the endpoint.

package app

import (
	"context"
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	tea "github.com/charmbracelet/bubbletea"
	"github.com/charmbracelet/lipgloss"
	"github.com/charmbracelet/x/ansi"
)

func TestFormatDemoModelLabel(t *testing.T) {
	tests := map[string]string{
		"orion-code-10b-it-Q4_K_M":                "Orion code 10B",
		"nova-7B-Q6_K":                            "Nova 7B",
		"/models/atlas-test-3.1-8B-Instruct.gguf": "Atlas test 3.1 8B",
		"qwen-web-7b":                             "Qwen web 7B",
		"orion-q-b":                               "Orion q b",
		"it-Q4_K_M":                               demoModelFallback,
		"":                                        demoModelFallback,
	}
	for input, want := range tests {
		t.Run(input, func(t *testing.T) {
			if got := formatDemoModelLabel(input); got != want {
				t.Fatalf("formatDemoModelLabel(%q) = %q, want %q", input, got, want)
			}
		})
	}
}

// runDemoRequest builds the demo against the endpoint at url, shows it in an
// 80x24 terminal and runs its request to the end, as the program does.
func runDemoRequest(t *testing.T, url string) *demoModel {
	t.Helper()
	m, err := newDemoModel(url, t.TempDir(), "short")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(m.cancel)
	m.Init()
	m.Update(tea.WindowSizeMsg{Width: 80, Height: 24})
	for {
		msg := waitForDemoEvent(m.events, m.result)()
		m.Update(msg)
		if _, done := msg.(demoDoneMsg); done {
			return m
		}
	}
}

// The demo asks the endpoint for the model's name, makes one streamed
// /v1/chat/completions request and shows the reply. It calls no other route:
// no capability check and no agent.
func TestTheDemoMakesOneRequestAndShowsTheReply(t *testing.T) {
	calls := map[string]int{}
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		calls[r.URL.Path]++
		switch r.URL.Path {
		case "/v1/models":
			_, _ = w.Write([]byte(`{"object":"list","data":[{"id":"orion-code-10b-it-Q4_K_M"}]}`))
		case "/v1/chat/completions":
			w.Header().Set("Content-Type", "text/event-stream")
			for _, tok := range []string{"raw ", "answer"} {
				_, _ = fmt.Fprintf(w, "data: {\"choices\":[{\"delta\":{\"content\":%q}}]}\n\n", tok)
			}
			_, _ = w.Write([]byte("data: [DONE]\n\n"))
		default:
			http.NotFound(w, r)
		}
	}))
	defer srv.Close()

	m := runDemoRequest(t, srv.URL)

	want := map[string]int{"/v1/models": 1, "/v1/chat/completions": 1}
	if fmt.Sprint(calls) != fmt.Sprint(want) {
		t.Errorf("calls = %v, want %v", calls, want)
	}
	view := m.View()
	for _, shown := range []string{"Orion code 10B  ·  RAW MODEL", "✓ done", "Prompt: ", "raw answer"} {
		if !strings.Contains(ansi.Strip(view), shown) {
			t.Errorf("view does not show %q:\n%s", shown, ansi.Strip(view))
		}
	}
	// The prompts of the bank are long; the prompt rows are capped, so the frame fits.
	if got := lipgloss.Height(view); got != 24 {
		t.Errorf("view height = %d, want 24", got)
	}
}

// The model's name and the error come from the endpoint. The header shows
// them on one row, made visible.
func TestTheDemoHeaderShowsEndpointTextOnOneLine(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/v1/models":
			_, _ = w.Write([]byte(`{"data":[{"id":"orion\u001b[2J\nnext"}]}`))
		case "/v1/chat/completions":
			w.WriteHeader(http.StatusBadGateway)
			_, _ = w.Write([]byte("first\nsecond \x1b[2Jcleared"))
		default:
			http.NotFound(w, r)
		}
	}))
	defer srv.Close()

	view := runDemoRequest(t, srv.URL).View()
	if strings.Contains(view, "\x1b[2J") {
		t.Errorf("view holds ESC[2J:\n%q", view)
	}
	if got := lipgloss.Height(view); got != 24 {
		t.Errorf("view height = %d, want 24", got)
	}
	header := strings.Split(ansi.Strip(view), "\n")[0]
	for _, shown := range []string{"Orion\uFFFD[2J next", "✗ error: raw model returned 502: first second"} {
		if !strings.Contains(header, shown) {
			t.Errorf("header %q does not show %q", header, shown)
		}
	}
}

// When the endpoint names no model and refuses the request, the title has the
// neutral label and the status gives the error.
func TestTheDemoShowsAFailedRequest(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/v1/chat/completions" {
			http.Error(w, "engine unavailable", http.StatusServiceUnavailable)
			return
		}
		http.NotFound(w, r)
	}))
	defer srv.Close()

	view := ansi.Strip(runDemoRequest(t, srv.URL).View())
	for _, shown := range []string{"MODEL  ·  RAW MODEL", "✗ error: raw model returned 503"} {
		if !strings.Contains(view, shown) {
			t.Errorf("view does not show %q:\n%s", shown, view)
		}
	}
}

// The endpoint ends a failed stream with an error frame and no [DONE].
func TestTheDemoShowsAnErrorAtTheEndOfTheStream(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/v1/chat/completions" {
			w.Header().Set("Content-Type", "text/event-stream")
			fmt.Fprint(w, "data: {\"choices\":[{\"delta\":{\"content\":\"partial \"}}]}\n\n")
			fmt.Fprint(w, "data: {\"error\":{\"message\":\"engine stopped\",\"type\":\"server_error\"}}\n\n")
			return
		}
		http.NotFound(w, r)
	}))
	defer srv.Close()

	view := ansi.Strip(runDemoRequest(t, srv.URL).View())
	for _, shown := range []string{"✗ error: engine stopped", "partial"} {
		if !strings.Contains(view, shown) {
			t.Errorf("view does not show %q:\n%s", shown, view)
		}
	}
	if strings.Contains(view, "✓ done") {
		t.Errorf("view shows ✓ done for a failed request:\n%s", view)
	}
}

// PgUp, PgDn and the wheel scroll the reply within its lines, and q quits and
// ends the request.
func TestDemoKeysScrollAndQuit(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	m := &demoModel{width: 80, height: 24, ctx: ctx, cancel: cancel,
		reply: strings.Repeat("line\n", 14)}
	steps := []struct {
		msg  tea.Msg
		want int
	}{
		{keyMsg("pgup"), 10},
		{tea.MouseMsg{Action: tea.MouseActionPress, Button: tea.MouseButtonWheelUp}, 13},
		{keyMsg("pgup"), 15}, // the reply has 15 lines
		{tea.MouseMsg{Action: tea.MouseActionPress, Button: tea.MouseButtonWheelDown}, 12},
		{keyMsg("pgdown"), 2},
		{keyMsg("pgdown"), 0},
	}
	for i, s := range steps {
		if m.Update(s.msg); m.scroll != s.want {
			t.Errorf("step %d: scroll = %d, want %d", i, m.scroll, s.want)
		}
	}
	_, cmd := m.Update(keyMsg("q"))
	if cmd == nil {
		t.Fatal("q returned no command")
	}
	if _, quits := cmd().(tea.QuitMsg); !quits || ctx.Err() == nil {
		t.Errorf("q sends %T and the request is ended: %v; want a quit and an ended request", cmd(), ctx.Err() != nil)
	}
}
