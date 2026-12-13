// Command atlas-endpoint serves the ATLAS endpoint: the OpenAI Chat Completions
// interface between a coding client and a local engine. The client owns the
// tools and the workspace. The routes are in internal/endpoint.
package main

import (
	"context"
	"errors"
	"fmt"
	"io/fs"
	"log"
	"log/slog"
	"net"
	"net/http"
	"os"
	"os/signal"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/itigges22/atlas-proxy/internal/endpoint"
	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/events"
	"github.com/itigges22/atlas-proxy/internal/logsafe"
)

func main() {
	// slog and net/http write through the standard logger, so this filters each log line.
	log.SetOutput(logsafe.Writer{W: os.Stderr})
	if err := run(); err != nil {
		slog.Error("atlas-endpoint stopped", "error", err)
		os.Exit(1)
	}
}

func run() error {
	// Settings. The names and defaults are those of the reference client.
	engineURL := setting("ATLAS_INFERENCE_URL", "http://localhost:8080")
	serviceToken, err := readServiceToken(setting("ATLAS_SERVICE_TOKEN_FILE", "/run/atlas-secrets/service-token"))
	if err != nil {
		return err
	}
	keyFile := setting("ATLAS_ENDPOINT_KEY_FILE", "/run/atlas-secrets/endpoint-key")
	engineSlots, err := strconv.Atoi(setting("ATLAS_PARALLEL_SLOTS", "1"))
	if err != nil {
		return fmt.Errorf("read ATLAS_PARALLEL_SLOTS: %w", err)
	}
	address := net.JoinHostPort(setting("ATLAS_PROXY_HOST", "127.0.0.1"), setting("ATLAS_PROXY_PORT", "8090"))

	// Handler, with each switch of Part 6, section 6.6, step 7 in the position that its item measured.
	handler := endpoint.ChatCompletions{
		ClientKey:         func() string { return readClientKey(keyFile, serviceToken) },
		EngineURL:         engineURL,
		EngineKey:         serviceToken,
		FormChecks:        true,  // #1141: the checks find each invalid tool call of the replay. An unrepaired call goes to the client.
		LoopChecks:        false, // #1142: the check failed its frozen rule.
		ReasoningLoops:    false, // #1142: the gain is not measured (docs/reports/4.0/reasoning-loop-check-fit.md).
		SilentChecks:      false, // No measured gain yet: the check of silent replies waits for its measurement.
		Masking:           true,  // #1140: the paired replay gave NO HARM (docs/reports/4.0/product-masking-replay-results.md).
		OutputTokens:      4096,  // The output allowance of the replay. With no ContextTokens, masking reads the slot size from the engine.
		CompactionPrompts: profiles.Compaction.SummaryPrompts,
		TitleSystemPrompt: profiles.TitlePrompt,
		EngineSlots:       engineSlots,
		AgentSlot:         true, // GF-762: on, the agent turns stay on slot 0 and a title does not wait (docs/reports/4.0/agent-slot-choice.md).
	}

	// Routes.
	mux := http.NewServeMux()
	handler.Register(mux)

	// Serve.
	listener, err := net.Listen("tcp", address)
	if err != nil {
		return err
	}
	server := &http.Server{Handler: mux, ReadHeaderTimeout: 10 * time.Second}
	stopped, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM, syscall.SIGINT)
	defer stop()
	served := make(chan error, 1)
	go func() { served <- server.Serve(listener) }()
	slog.Info("atlas-endpoint listening", "address", listener.Addr().String())

	// Stop on SIGTERM or SIGINT.
	select {
	case err := <-served:
		return err
	case <-stopped.Done():
	}
	// An event stream ends only when its client leaves, so end the streams first.
	events.Default.Drain()
	drain, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	if err := server.Shutdown(drain); err != nil {
		slog.Warn("requests still ran after 10 seconds; closing them")
		return server.Close()
	}
	return nil
}

// setting reads one setting from the environment, or gives its default.
func setting(name, fallback string) string {
	if value := os.Getenv(name); value != "" { //nolint:forbidigo // The settings of the endpoint command; the README lists each one.
		return value
	}
	return fallback
}

// readServiceToken reads the key of the engine once. With no file, the engine needs no key, as for the reference client.
func readServiceToken(path string) (string, error) {
	token, err := os.ReadFile(path)
	if errors.Is(err, fs.ErrNotExist) {
		return "", nil
	}
	if err != nil {
		return "", fmt.Errorf("read the service token: %w", err)
	}
	return strings.TrimSpace(string(token)), nil
}

// readClientKey reads the client key on each keyed request, so that a new key takes effect at once.
// A missing, unreadable or empty file gives no key, and each keyed route then answers 401.
// The service token never opens a keyed route.
func readClientKey(path, serviceToken string) string {
	file, err := os.ReadFile(path)
	key := strings.TrimSpace(string(file))
	if err != nil || key == serviceToken {
		return ""
	}
	return key
}
