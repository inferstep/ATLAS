// The demo: one streamed model request through the endpoint's
// /v1/chat/completions, drawn in one pane. The prompt comes from a
// hand-picked bank (docs/assets/demo_prompts.json, or the copy built into the
// program); the reply is real.

package app

import (
	"context"
	"embed"
	"encoding/json"
	"fmt"
	"math/rand"
	"os"
	"path/filepath"
	"strings"

	tea "github.com/charmbracelet/bubbletea"
	"github.com/charmbracelet/lipgloss"
	"github.com/charmbracelet/x/ansi"
	"github.com/itigges22/atlas-tui/internal/proxyclient"
	"github.com/itigges22/atlas-tui/internal/termtext"
)

//go:embed demo_prompts_fallback.json
var demoPromptsFallback embed.FS

// demoPrompt is one entry of the prompt bank. Difficulty is the
// recording-budget bucket: "short" = single-file, fast (good for the
// 30-60s cut); "medium" = 2 files, ~3-5 min; "long" = multi-file
// Flask/FastAPI, can take 30+ min. /demo <length> filters the bank
// before random pick so the cut doesn't blow its budget.
type demoPrompt struct {
	Prompt     string `json:"prompt"`
	Difficulty string `json:"difficulty,omitempty"` // "short" | "medium" | "long"
}

// pickPrompt reads the bank and picks one prompt of the requested length at
// random: `short` picks only short prompts; `medium` picks short or
// medium (so the bank stays useful for 60s cuts even with no `medium`
// entries); `long` picks anything. If no prompt matches, falls back to
// the full bank so /demo always returns SOMETHING rather than
// erroring on a misconfigured length.
func pickPrompt(workingDir, length string) (demoPrompt, error) {
	candidates := []string{
		filepath.Join(workingDir, "docs", "assets", "demo_prompts.json"),
		"docs/assets/demo_prompts.json",
	}
	var raw []byte
	for _, p := range candidates {
		if b, err := os.ReadFile(p); err == nil {
			raw = b
			break
		}
	}
	if raw == nil {
		b, err := demoPromptsFallback.ReadFile("demo_prompts_fallback.json")
		if err != nil {
			return demoPrompt{}, fmt.Errorf("demo prompts not found: %w", err)
		}
		raw = b
	}
	var bank []demoPrompt
	if err := json.Unmarshal(raw, &bank); err != nil {
		return demoPrompt{}, fmt.Errorf("parse demo prompts: %w", err)
	}
	if len(bank) == 0 {
		return demoPrompt{}, fmt.Errorf("demo prompt bank empty")
	}
	pool := filterByDifficulty(bank, length)
	if len(pool) == 0 {
		pool = bank
	}
	return pool[rand.Intn(len(pool))], nil
}

// filterByDifficulty returns the subset of prompts that fit the
// requested length. Untagged prompts (Difficulty == "") are treated as
// "medium" so old banks keep working without back-fill.
func filterByDifficulty(bank []demoPrompt, length string) []demoPrompt {
	var out []demoPrompt
	for _, p := range bank {
		d := p.Difficulty
		if d == "" {
			d = "medium"
		}
		switch length {
		case "short":
			if d == "short" {
				out = append(out, p)
			}
		case "medium":
			if d == "short" || d == "medium" {
				out = append(out, p)
			}
		default: // "long" and anything unknown
			out = append(out, p)
		}
	}
	return out
}

const demoModelFallback = "MODEL"

// formatDemoModelLabel turns a registry identifier such as
// orion-code-10b-it-Q4_K_M into a compact title (Orion code 10B). The exact ID
// remains available from /v1/models; the demo title favors readability.
func formatDemoModelLabel(id string) string {
	id = strings.TrimSpace(filepath.Base(id))
	if strings.HasSuffix(strings.ToLower(id), ".gguf") {
		id = id[:len(id)-len(".gguf")]
	}
	if id == "" || id == "." {
		return demoModelFallback
	}
	parts := strings.FieldsFunc(id, func(r rune) bool { return r == '-' || r == '_' })
	kept := make([]string, 0, len(parts))
	for _, part := range parts {
		lower := strings.ToLower(part)
		if startsQuantization(lower) {
			break
		}
		if lower == "it" || lower == "instruct" || lower == "chat" {
			continue
		}
		if isModelSize(lower) {
			part = strings.ToUpper(part)
		}
		kept = append(kept, part)
	}
	if len(kept) == 0 {
		return demoModelFallback
	}
	if first := kept[0]; first != "" {
		kept[0] = strings.ToUpper(first[:1]) + first[1:]
	}
	return strings.Join(kept, " ")
}

// startsQuantization reports whether a lowercase part of a model name starts
// the quantization suffix, such as q4 in Q4_K_M: a q and a digit.
func startsQuantization(part string) bool {
	return len(part) > 1 && part[0] == 'q' && part[1] >= '0' && part[1] <= '9'
}

// isModelSize reports whether a lowercase part of a model name is a size, such
// as 10b: digits and a b.
func isModelSize(part string) bool {
	digits, endsInB := strings.CutSuffix(part, "b")
	return endsInB && digits != "" && strings.Trim(digits, "0123456789") == ""
}

var (
	demoRawTitleStyle = lipgloss.NewStyle().
				Bold(true).
				Padding(0, 1).
				Background(lipgloss.Color("88")). // muted red
				Foreground(lipgloss.Color("231"))

	demoStatusStyle = lipgloss.NewStyle().
			Faint(true).
			Padding(0, 1)

	demoPromptStyle = lipgloss.NewStyle().
			Bold(true).
			Foreground(lipgloss.Color("11"))
)

// demoPromptMaxLines caps the prompt on the screen, so the reply keeps most rows.
const demoPromptMaxLines = 6

// demoEventMsg is one step of the request, as SendRawChat reports it.
type demoEventMsg proxyclient.ChatEvent

// demoDoneMsg ends the request; err is nil when the reply is complete.
type demoDoneMsg struct{ err error }

type demoModel struct {
	proxyURL, modelID string
	prompt            string
	title             string

	ctx    context.Context
	cancel context.CancelFunc
	events chan proxyclient.ChatEvent
	// result carries the error of SendRawChat, written before events closes.
	result chan error

	width, height int
	status        string
	reply         string
	scroll        int // rows up from the newest row; 0 follows the reply
}

func newDemoModel(proxyURL, workingDir, length string) (*demoModel, error) {
	p, err := pickPrompt(workingDir, length)
	if err != nil {
		return nil, err
	}
	modelID := proxyclient.FirstModelID(proxyURL)
	ctx, cancel := context.WithCancel(context.Background())
	return &demoModel{
		proxyURL: proxyURL,
		modelID:  modelID,
		prompt:   p.Prompt,
		title:    formatDemoModelLabel(modelID) + "  ·  RAW MODEL",
		ctx:      ctx,
		cancel:   cancel,
		events:   make(chan proxyclient.ChatEvent, 64),
		result:   make(chan error, 1),
		status:   "waiting for the endpoint…",
	}, nil
}

func (m *demoModel) Init() tea.Cmd {
	go func() {
		m.result <- proxyclient.SendRawChat(m.ctx, m.proxyURL, m.modelID, m.prompt, m.events)
		close(m.events)
	}()
	return tea.Batch(waitForDemoEvent(m.events, m.result), tea.WindowSize())
}

// waitForDemoEvent returns the next step of the request, or its end when the
// request has no more steps.
func waitForDemoEvent(events <-chan proxyclient.ChatEvent, result <-chan error) tea.Cmd {
	return func() tea.Msg {
		ev, ok := <-events
		if !ok {
			return demoDoneMsg{err: <-result}
		}
		return demoEventMsg(ev)
	}
}

func (m *demoModel) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
	switch msg := msg.(type) {
	case tea.WindowSizeMsg:
		m.width, m.height = msg.Width, msg.Height
		return m, tea.ClearScreen
	case tea.KeyMsg:
		switch msg.String() {
		case "ctrl+c", "q", "esc":
			m.cancel()
			return m, tea.Quit
		case "pgup":
			m.scrollBy(10)
		case "pgdown":
			m.scrollBy(-10)
		}
	case tea.MouseMsg:
		if msg.Action == tea.MouseActionPress && msg.Button == tea.MouseButtonWheelUp {
			m.scrollBy(3)
		} else if msg.Action == tea.MouseActionPress && msg.Button == tea.MouseButtonWheelDown {
			m.scrollBy(-3)
		}
	case demoEventMsg:
		m.applyEvent(proxyclient.ChatEvent(msg))
		return m, waitForDemoEvent(m.events, m.result)
	case demoDoneMsg:
		m.status = "✓ done"
		if msg.err != nil {
			m.status = "✗ error: " + msg.err.Error()
		}
	}
	return m, nil
}

// applyEvent shows one step of the request: the status, and the reply so far.
func (m *demoModel) applyEvent(ev proxyclient.ChatEvent) {
	var data struct {
		Text    string `json:"text"`
		Content string `json:"content"`
	}
	_ = json.Unmarshal(ev.Data, &data)
	switch ev.Type {
	case "llm_call_start":
		m.status = "processing prompt…"
	case "reasoning_token":
		m.status = "thinking…"
	case "llm_token":
		m.status = "streaming…"
		m.reply += data.Text
	case "text":
		// The whole reply, which replaces the streamed tokens.
		m.reply = data.Content
	}
}

// replyLines is the reply wrapped to the box. The model's text can hold
// control characters, so they are made visible.
func (m *demoModel) replyLines() []string {
	return termtext.WrapPlain(termtext.VisibleControls(m.reply), max(m.width, 20)-2)
}

func (m *demoModel) scrollBy(delta int) {
	m.scroll = min(max(m.scroll+delta, 0), len(m.replyLines()))
}

func (m *demoModel) View() string {
	if m.width == 0 || m.height == 0 {
		return "loading demo…"
	}
	innerW := max(m.width, 20) - 2
	// The model's name and the status come from the endpoint. Each stays on one
	// line, with its control characters made visible.
	label := strings.ReplaceAll(termtext.VisibleControls(m.title), "\n", " ")
	status := strings.ReplaceAll(termtext.VisibleControls(m.status), "\n", " ")
	title := ansi.Truncate(demoRawTitleStyle.Render(label)+demoStatusStyle.Render(status), m.width, "")

	prompt := termtext.WrapPlain("Prompt: "+termtext.VisibleControls(m.prompt), m.width)
	if len(prompt) > demoPromptMaxLines {
		prompt = prompt[:demoPromptMaxLines]
		prompt[demoPromptMaxLines-1] = termtext.Truncate(prompt[demoPromptMaxLines-1]+" …", m.width)
	}
	for i := range prompt {
		prompt[i] = demoPromptStyle.Render(prompt[i])
	}

	footer := dimStyle.Render("PgUp/PgDn or wheel: scroll · q, Esc or Ctrl+C: quit")
	// The rows left for the box after the title, the prompt and the footer; 2 are its border.
	contentH := max(m.height-2-len(prompt)-2, 1)
	rendered, _, _ := windowLines(m.replyLines(), contentH, m.scroll)
	box := bordStyle.Width(innerW).Render(rendered)
	return lipgloss.JoinVertical(lipgloss.Left, title, strings.Join(prompt, "\n"), box, footer)
}

// runDemo runs the demo in the same terminal. Run calls it for --demo, or
// after /demo quits the main screen.
func runDemo(proxyURL, length, mouse string) error {
	cwd, _ := os.Getwd()
	model, err := newDemoModel(proxyURL, cwd, length)
	if err != nil {
		return err
	}
	defer model.cancel()
	// Mouse gating mirrors the primary TUI (run.go): wheel-scroll of
	// the demo pane needs cell-motion reporting, opt out with
	// ATLAS_TUI_MOUSE=off to keep the terminal's native selection.
	opts := []tea.ProgramOption{tea.WithAltScreen()}
	if strings.ToLower(mouse) != "off" {
		opts = append(opts, tea.WithMouseCellMotion())
	}
	_, err = tea.NewProgram(model, opts...).Run()
	return err
}
