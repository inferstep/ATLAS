// Serve the registered endpoint for the product masking screen (docs/reports/4.0/product-masking-screen.md)
// and for the paired replays of masking, of the short tool view, of tuned masking, of the compiled prompt, of its session scope, of
// the old regions in it and of their recall.
// Model calls go to the engine door of the Phase 0 harness, so that its relay records them.
// The door serves only the chat route, so token counts and health checks go to the engine itself.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"log/slog"
	"net"
	"net/http"
	"net/url"
	"os"

	"github.com/itigges22/atlas-proxy/internal/endpoint"
	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/session"
)

type engineRoutes struct{ door, engine *url.URL }

func (e engineRoutes) RoundTrip(r *http.Request) (*http.Response, error) {
	target := e.engine
	if r.URL.Path == "/v1/chat/completions" {
		target = e.door
	}
	r = r.Clone(r.Context())
	r.URL.Scheme, r.URL.Host, r.Host = target.Scheme, target.Host, ""
	return http.DefaultTransport.RoundTrip(r)
}

func main() {
	listen := flag.String("listen", "127.0.0.1:8092", "address of the endpoint")
	door := flag.String("door", "", "URL of the engine door, for model calls")
	engine := flag.String("engine", "", "URL of the engine, for token counts and health checks")
	data := flag.String("data", "", "new folder for the session store")
	masking := flag.Bool("masking", false, "Level 1 masking")
	maskingTuned := flag.Bool("masking-tuned", false, "with -masking: keep the newest steps that the client profile names")
	shortToolView := flag.Bool("short-tool-view", false, "the short tool texts of the client profile")
	compiledPrompt := flag.Bool("compiled-prompt", false, "with -masking: one message from the ledger in place of the messages before the newest steps")
	sessionScope := flag.Bool("session-scope", false, "with -compiled-prompt: the task cards and the session rules")
	sessionRank := flag.Bool("session-rank", false, "with -compiled-prompt: old regions of the session, the best text match first")
	sessionRecall := flag.Bool("session-recall", false, "with -session-rank: the best old region with a name that the model writes again")
	flag.Parse()
	key := os.Getenv("PHASE0_API_KEY") //nolint:forbidigo // The client key of the measurement, not a proxy setting. The engine runs without a key, as the relay sends none.
	doorURL, doorErr := url.Parse(*door)
	engineURL, engineErr := url.Parse(*engine)
	if key == "" || *data == "" || doorErr != nil || engineErr != nil || doorURL.Host == "" || engineURL.Host == "" {
		fmt.Fprintln(os.Stderr, "usage: PHASE0_API_KEY=... maskingscreen -door URL -engine URL -data DIR [-listen ADDR] [-masking] [-masking-tuned] [-short-tool-view] [-compiled-prompt] [-session-scope] [-session-rank] [-session-recall]")
		os.Exit(2)
	}
	const contextTokens, outputTokens = 32768, 4096 // The registered slot size and output limit.
	mux := http.NewServeMux()
	endpoint.ChatCompletions{
		ClientKey: func() string { return key }, EngineURL: *engine, Transport: engineRoutes{doorURL, engineURL},
		Sessions: session.NewStore(session.Options{DataDir: *data, Compaction: profiles.Compaction}),
		Logger:   slog.New(slog.NewJSONHandler(os.Stderr, nil)),
		Masking:  *masking, MaskingTuned: *maskingTuned, ContextTokens: contextTokens, OutputTokens: outputTokens,
		ShortToolView:     *shortToolView,
		CompiledPrompt:    *compiledPrompt,
		SessionScope:      *sessionScope,
		SessionRank:       *sessionRank,
		SessionRecall:     *sessionRecall,
		CompactionPrompts: profiles.Compaction.SummaryPrompts,
	}.Register(mux)
	listener, err := net.Listen("tcp", *listen)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	// The launch record. The endpoint is ready when it appears.
	launch, _ := json.Marshal(map[string]any{"listen": listener.Addr().String(), "door": *door, "engine": *engine,
		"data": *data, "masking": *masking, "masking_tuned": *maskingTuned, "short_tool_view": *shortToolView,
		"compiled_prompt": *compiledPrompt, "session_scope": *sessionScope, "session_rank": *sessionRank, "session_recall": *sessionRecall,
		"context_tokens": contextTokens, "output_tokens": outputTokens})
	fmt.Println(string(launch))
	fmt.Fprintln(os.Stderr, http.Serve(listener, mux))
	os.Exit(1)
}
