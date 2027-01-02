// The terminal interface of the ATLAS 4.0 endpoint: main entry point.
//
// It reads the endpoint's /events stream (typed envelopes) into a pipeline
// pane and an events pane, runs a demo of one raw model request, and sends
// one test message with /chat. Build it and start it by hand: see
// docs/reference/CLI.md#the-terminal-interface.
//
// main reads the flags and internal/app runs the program with them. The
// Bubbletea model is in internal/app/model.go; pane rendering in
// internal/app/panes.go; the client of the endpoint is internal/proxyclient.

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
	proxyURL := flag.String("proxy", envOr("ATLAS_PROXY_URL", defaultProxyURL),
		"base URL of the endpoint (default: $ATLAS_PROXY_URL or http://localhost:8090)")
	logPath := flag.String("log", envOr("ATLAS_TUI_LOG", ""),
		"append-only debug log path (default: off; alt-screen makes copy hard, "+
			"so tail this file to see what the TUI saw)")
	mouseFlag := flag.String("mouse", envOr("ATLAS_TUI_MOUSE", "on"),
		"mouse capture: 'on' (wheel scrolls a pane) or 'off' (lets you select/copy text). "+
			"Mid-session toggle: /mouse on|off")
	demoMode := flag.String("demo", "",
		"launch the demo of one raw model request directly (short|medium|long). "+
			"Skips the main TUI; same as typing /demo from inside it.")
	flag.Parse()
	if envOr("ATLAS_API_KEY", "") == "" {
		fmt.Fprintln(os.Stderr, `atlas-tui: ATLAS_API_KEY is not set. Start it as: ATLAS_API_KEY="$(atlas key)" atlas-tui`)
		os.Exit(2)
	}

	app.Run(app.Options{
		ProxyURL:    *proxyURL,
		LogPath:     *logPath,
		Mouse:       *mouseFlag,
		Demo:        *demoMode,
		StartupNote: envOr("ATLAS_TUI_STARTUP_NOTE", ""),
		DemoMouse:   envOr("ATLAS_TUI_MOUSE", "on"),
	})
}

func envOr(key, fallback string) string {
	if v := os.Getenv(key); v != "" { //nolint:forbidigo // The settings of the terminal interface; docs/reference/CLI.md lists each one.
		return v
	}
	return fallback
}
