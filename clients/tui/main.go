// PC-062: Bubbletea TUI for ATLAS — main entry point.
//
// Connects to atlas-proxy /events (typed envelope SSE stream from
// PC-061) and renders the canonical chat UI: pipeline progress, event
// log, stats + chat input. Build it and start it by hand: see
// docs/reference/CLI.md#the-terminal-interface.
//
// main reads the flags and internal/app runs the program with them. The
// Bubbletea model is in internal/app/model.go; pane rendering in
// internal/app/panes.go; chat/agent client and the /events SSE consumer both
// in internal/proxyclient.

package main

import (
	"flag"
	"fmt"
	"os"

	"github.com/itigges22/atlas-tui/internal/app"
)

const (
	defaultProxyURL = "http://localhost:8090"
)

func main() {
	if os.Getenv("ATLAS_API_KEY") == "" {
		fmt.Fprintln(os.Stderr, `atlas-tui: ATLAS_API_KEY is not set. Start it as: ATLAS_API_KEY="$(atlas key)" atlas-tui`)
		os.Exit(2)
	}
	proxyURL := flag.String("proxy", envOr("ATLAS_PROXY_URL", defaultProxyURL),
		"atlas-proxy base URL (default: $ATLAS_PROXY_URL or http://localhost:8090)")
	logPath := flag.String("log", envOr("ATLAS_TUI_LOG", ""),
		"append-only debug log path (default: off; alt-screen makes copy hard, "+
			"so tail this file to see what the TUI saw)")
	mouseFlag := flag.String("mouse", envOr("ATLAS_TUI_MOUSE", "on"),
		"mouse capture: 'on' (wheel scrolls chat) or 'off' (lets you select/copy text). "+
			"Mid-session toggle: /mouse on|off")
	demoMode := flag.String("demo", "",
		"launch the split-pane recording demo directly (short|medium|long). "+
			"Skips the main TUI; same as typing /demo from inside it.")
	continueFlag := flag.Bool("continue", false,
		"resume the most recent saved session for the current directory")
	resumeFlag := flag.Bool("resume", false,
		"resume a saved session: 'atlas-tui --resume <id>' by id, or 'atlas-tui --resume' "+
			"to pick from a list")
	flag.Parse()

	app.Run(app.Options{
		ProxyURL:    *proxyURL,
		LogPath:     *logPath,
		Mouse:       *mouseFlag,
		Demo:        *demoMode,
		Resume:      *resumeFlag,
		Continue:    *continueFlag,
		StartupNote: envOr("ATLAS_TUI_STARTUP_NOTE", ""),
		DemoMouse:   envOr("ATLAS_TUI_MOUSE", "on"),
	})
}

func envOr(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}
