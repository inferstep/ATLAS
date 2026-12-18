// Package app is the terminal interface of the ATLAS 4.0 endpoint: the
// Bubbletea model (model.go), its panes (panes.go), the slash commands
// (commands.go) and the demo of one raw model request (demo.go). main reads
// the flags and calls Run with them.
package app

import (
	"context"
	"fmt"
	"os"

	tea "github.com/charmbracelet/bubbletea"
	"github.com/itigges22/atlas-tui/internal/debuglog"
	"github.com/itigges22/atlas-tui/internal/proxyclient"
)

// Options is what main hands the program: its flags, and the two settings the
// program reads from the environment.
type Options struct {
	ProxyURL, LogPath, Mouse, Demo string
	// StartupNote is ATLAS_TUI_STARTUP_NOTE, shown as the first note.
	StartupNote string
	// DemoMouse is ATLAS_TUI_MOUSE as the demo reads it: the demo does not
	// take the --mouse flag.
	DemoMouse string
}

// Run is the program once main has read its flags: the demo when --demo asks
// for it, otherwise the debug log, the interactive TUI with its /events stream,
// and the demo the TUI hands off to. It ends the process with status 1 when one
// of them fails.
func Run(options Options) {
	proxyURL := options.ProxyURL
	if options.Demo != "" {
		if err := runDemo(proxyURL, options.Demo, options.DemoMouse); err != nil {
			fmt.Fprintf(os.Stderr, "atlas-tui demo: %v\n", err)
			os.Exit(1)
		}
		return
	}

	if closer, err := debuglog.Open(options.LogPath); err != nil {
		fmt.Fprintf(os.Stderr, "atlas-tui: %v\n", err)
		os.Exit(1)
	} else if closer != nil {
		defer closer()
	}

	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	model := newTUIModel(proxyURL)
	// The alt-screen would cover a note printed to stderr at once.
	if note := options.StartupNote; note != "" {
		model.note(note)
	}

	// SSE consumer goroutine: pushes envelopes onto a channel that
	// the Bubbletea program drains via a tea.Cmd.
	go proxyclient.StreamEventsWithReconnect(ctx, proxyURL+"/events", model.events, model.eventsStatus)

	prog := tea.NewProgram(model, programOptions(options.Mouse)...)
	finalModel, err := prog.Run()
	if err != nil {
		fmt.Fprintf(os.Stderr, "atlas-tui: %v\n", err)
		os.Exit(1)
	}

	// /demo handoff: the slash command sets launchDemoLength on the
	// model and quits; we now relaunch in the same terminal.
	if fm, ok := finalModel.(tuiModel); ok && fm.launchDemoLength != "" {
		if err := runDemo(proxyURL, fm.launchDemoLength, options.DemoMouse); err != nil {
			fmt.Fprintf(os.Stderr, "atlas-tui demo: %v\n", err)
			os.Exit(1)
		}
	}
}

// programOptions returns the Bubble Tea options of the interactive TUI: the
// alternate screen, and mouse capture unless the --mouse flag is "off".
func programOptions(mouseFlag string) []tea.ProgramOption {
	// Cell-motion (vs all-motion) only captures when buttons are held
	// or pressed, which keeps idle text selection working on most
	// modern terminals. iTerm2/Kitty/WezTerm let users hold Option/
	// Shift while dragging to override capture entirely.
	//
	// --mouse off (or ATLAS_TUI_MOUSE=off) skips the WithMouseCellMotion
	// option entirely so users who prefer to select/copy without holding
	// modifiers can launch the TUI with capture pre-disabled. The
	// /mouse slash command still toggles either way at runtime.
	opts := []tea.ProgramOption{tea.WithAltScreen()}
	if mouseFlag != "off" {
		opts = append(opts, tea.WithMouseCellMotion())
	}
	return opts
}
