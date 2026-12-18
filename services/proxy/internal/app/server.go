// atlas-proxy: ATLAS's local inference proxy.
//
// Hosts the structured agent endpoint (`/v1/agent`), the typed event
// broker (`/events`), and the cancel hook (`/cancel`) that the TUI
// drives. Plain OpenAI traffic on `/v1/chat/completions` and unmatched
// paths are passed through to llama-server via the catch-all handler
// in Run(). The verify-repair pipeline (lens scoring + sandbox +
// V3 stages) lives behind the agent loop's `write_file` tool.
//
// Usage:
//
//	atlas-proxy                  (default port 8090)
//	ATLAS_LLAMA_URL=http://localhost:8080 atlas-proxy
package app

import (
	"bytes"
	"context"
	"crypto/rand"
	"crypto/subtle"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"log"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/signal"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/itigges22/atlas-proxy/internal/events"
	"github.com/itigges22/atlas-proxy/internal/logsafe"
	"github.com/itigges22/atlas-proxy/internal/memoryenvelope"
	"github.com/itigges22/atlas-proxy/internal/shadowcapture"
	"github.com/itigges22/atlas-proxy/internal/turnpolicy"
	"github.com/itigges22/atlas-proxy/internal/wire"
	"github.com/itigges22/atlas-proxy/internal/workspacefs"
)

// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------

var (
	inferenceURL = envOr("ATLAS_INFERENCE_URL", "http://localhost:8080")
	lensURL      = envOr("ATLAS_LENS_URL", "http://localhost:8099")
	sandboxURL   = envOr("ATLAS_SANDBOX_URL", "http://localhost:30820")
	v3URL        = envOr("ATLAS_V3_URL", "http://localhost:8070")
	proxyPort    = envOr("ATLAS_PROXY_PORT", "8090")
	modelName    = envOr("ATLAS_MODEL_NAME", "local-model")
	healthClient = &http.Client{Timeout: 3 * time.Second}
	// v3-service can take longer to answer when a pipeline run is in
	// flight; keep its readiness probe on a shorter leash so /ready
	// stays snappy.
	v3HealthClient = &http.Client{Timeout: 2 * time.Second}
)

const (
	demoRawCapability   = "demo_raw_completion_v1"
	maxRequestBodyBytes = 16 << 20
)

func envOr(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

// declaredMemoryEnvelope is the memory envelope the operator declared in the
// environment; internal/memoryenvelope says what it holds and how it is checked.
func declaredMemoryEnvelope() memoryenvelope.Envelope {
	return memoryenvelope.FromSettings(func(name string) string { return envOr(name, "") })
}

// resolveVerifyTarget returns "host" when run_command should bypass
// the sandbox and execute on the host, or "sandbox" otherwise.
//
// Only the operator chooses the host: ATLAS_VERIFY_IN=host together with
// ATLAS_TRUST_MODE=fully-trusted. The workspace's .atlas/config.toml may
// choose the sandbox with `target = "sandbox"` under an [execution]
// header, but not the host, because the files of a workspace are not the
// operator's choice. A file that names the host is ignored, with a log
// line. The file is parsed by hand (no TOML library) for this one setting.
//
// Default: "sandbox".
func resolveVerifyTarget(workingDir string) string {
	target := "sandbox"
	if strings.ToLower(envOr("ATLAS_VERIFY_IN", "")) == "host" && resolveTrustMode().hostExecutionAllowed() {
		target = "host"
	}
	if workingDir == "" {
		return target
	}
	cfg, err := workspacefs.ReadConfined(workingDir, filepath.Join(".atlas", "config.toml"))
	if err != nil {
		return target
	}
	switch workspaceExecutionTarget(string(cfg)) {
	case "sandbox":
		return "sandbox"
	case "host":
		log.Printf("[execution] .atlas/config.toml names target = \"host\"; ignored: " +
			"only the operator chooses the host, with ATLAS_VERIFY_IN=host and ATLAS_TRUST_MODE=fully-trusted")
	}
	return target
}

// workspaceExecutionTarget is the first `target` under an [execution] header
// of a workspace config that names "sandbox" or "host", or "" when none does.
// Other values are skipped.
func workspaceExecutionTarget(cfg string) string {
	inExecution := false
	for _, raw := range strings.Split(cfg, "\n") {
		line := strings.TrimSpace(raw)
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		if strings.HasPrefix(line, "[") && strings.HasSuffix(line, "]") {
			inExecution = strings.EqualFold(strings.Trim(line, "[]"), "execution")
			continue
		}
		if !inExecution {
			continue
		}
		parts := strings.SplitN(line, "=", 2)
		if len(parts) != 2 || strings.TrimSpace(parts[0]) != "target" {
			continue
		}
		val := strings.ToLower(strings.Trim(strings.TrimSpace(parts[1]), `"'`))
		if val == "sandbox" || val == "host" {
			return val
		}
	}
	return ""
}

// ---------------------------------------------------------------------------
// HTTP server setup
// ---------------------------------------------------------------------------

func handleModels(w http.ResponseWriter, r *http.Request) {
	// Prefer llama-server's loaded model over our configured fallback. This
	// keeps the API (and /demo title) truthful when a local launch overrides
	// ATLAS_MODEL_NAME or the local .env lags behind the running server.
	id := modelName
	if loaded := upstreamModelID(r.Context()); loaded != "" {
		id = loaded
	}
	resp := map[string]any{
		"object": "list",
		"data": []map[string]any{
			{"id": id, "object": "model", "owned_by": "atlas"},
		},
	}
	writeJSON(w, http.StatusOK, resp)
}

// upstreamModelID is the first model llama-server reports as loaded, trimmed,
// or "" when it cannot be asked, does not answer 200, or names none.
func upstreamModelID(ctx context.Context) string {
	upstreamReq, err := http.NewRequestWithContext(ctx, http.MethodGet,
		strings.TrimRight(inferenceURL, "/")+"/v1/models", nil)
	if err != nil {
		return ""
	}
	upstream, err := healthClient.Do(upstreamReq)
	if err != nil {
		return ""
	}
	defer upstream.Body.Close()
	if upstream.StatusCode != http.StatusOK {
		return ""
	}
	var loaded struct {
		Data []struct {
			ID string `json:"id"`
		} `json:"data"`
	}
	if json.NewDecoder(io.LimitReader(upstream.Body, 1<<20)).Decode(&loaded) != nil {
		return ""
	}
	for _, candidate := range loaded.Data {
		if id := strings.TrimSpace(candidate.ID); id != "" {
			return id
		}
	}
	return ""
}

// healthPath is where a service of the stack, this proxy among them, answers
// its health check. The route table below names it as a literal, as
// test_openapi_contract.py reads the routes from that table.
const healthPath = "/health"

// serviceHealthy is whether the service at base answers its health check
// with 200.
func serviceHealthy(client *http.Client, base string) bool {
	resp, err := client.Get(base + healthPath)
	if err != nil {
		return false
	}
	resp.Body.Close()
	return resp.StatusCode == 200
}

func handleHealth(w http.ResponseWriter, r *http.Request) {
	llmOK := serviceHealthy(healthClient, inferenceURL)
	lensOK := serviceHealthy(healthClient, lensURL)
	// lens_ready is the gate /v1/agent applies: whether the lens can score
	// (lens_required.go). /health stays informational.
	lensCanScore, lensWhy := lensReady(lensURL)
	sandboxOK := serviceHealthy(healthClient, sandboxURL)

	overall := llmOK && lensOK && sandboxOK && lensCanScore
	overallStatus := "ok"
	if !overall {
		overallStatus = "degraded"
	}

	status := map[string]any{
		"status":       overallStatus,
		"inference":    llmOK,
		"lens":         lensOK,
		"lens_ready":   lensCanScore,
		"sandbox":      sandboxOK,
		"port":         proxyPort,
		"capabilities": []string{demoRawCapability},
	}
	if !lensCanScore {
		status["lens_reason"] = lensWhy
	}
	writeJSON(w, http.StatusOK, status)
}

func handleReady(w http.ResponseWriter, r *http.Request) {
	llmOK := serviceHealthy(healthClient, inferenceURL)
	// The same gate /v1/agent applies, so a client that asks /ready first
	// is not told "ready" for a request the proxy would refuse.
	lensCanScore, lensWhy := lensReady(lensURL)
	sandboxOK := serviceHealthy(healthClient, sandboxURL)
	// T2/T3 writes route through v3-service, so readiness includes it
	// whenever a V3 URL is configured.
	v3OK := true
	if v3URL != "" {
		v3OK = serviceHealthy(v3HealthClient, v3URL)
	}

	ready := llmOK && lensCanScore && sandboxOK && v3OK
	body := map[string]any{
		"ready":      ready,
		"inference":  llmOK,
		"lens_ready": lensCanScore,
		"sandbox":    sandboxOK,
		"v3":         v3OK,
	}
	if !lensCanScore {
		body["lens_reason"] = lensWhy
	}
	code := http.StatusOK
	if !ready {
		code = http.StatusServiceUnavailable
	}
	writeJSON(w, code, body)
}

// handleEvents serves the typed SSE event stream, with the proxy's error format.
func handleEvents(w http.ResponseWriter, r *http.Request) {
	if !events.Serve(w, r) {
		writeError(w, http.StatusInternalServerError, ErrInternal, "streaming unsupported")
	}
}

func newProxyMux() *http.ServeMux {
	mux := http.NewServeMux()
	mux.HandleFunc("/v1/models", handleModels)
	mux.HandleFunc("/models", handleModels)
	mux.HandleFunc("/health", handleHealth)
	mux.HandleFunc("/ready", handleReady)
	mux.HandleFunc("/v1/agent", handleAgent)           // tool-based agent endpoint
	mux.HandleFunc("/events", handleEvents)            // typed SSE event stream
	mux.HandleFunc("/cancel", handleCancel)            // TUI abort hook
	mux.HandleFunc("/v1/permission", handlePermission) // interactive approve/deny for destructive tools
	// TUI calls this on connect to render a Lens/ASA compat badge.
	mux.HandleFunc("/v1/calibration/status", handleCalibrationStatus)
	mux.HandleFunc("/version", handleVersion)
	mux.HandleFunc("/workspace", handleWorkspace)

	// Catch-all: proxy to llama-server
	mux.HandleFunc("/", handlePassthrough)
	return mux
}

// maxCompletionTokens is the ceiling every generation request leaving the
// proxy must carry (ATLAS_MAX_COMPLETION_TOKENS, default 8192).
func maxCompletionTokens() int {
	return envIntOr("ATLAS_MAX_COMPLETION_TOKENS", 8192)
}

// clampGenerationBody guarantees an explicit completion bound on a
// passthrough generation request. Without one, llama-server generates
// with its default n_predict=-1 (until the context fills); a client
// that disconnects mid-stream then leaves a zombie generation holding
// the slot — the H200 ops data showed these saturating every slot.
// The agent loop's own calls already carry max_tokens (agentMaxTokens);
// this closes the passthrough path.
//
// Missing, non-positive (-1 means "unlimited" to llama), or
// above-ceiling values are set to the ceiling. OpenAI-style endpoints
// carry the bound as max_tokens; llama-native /completion(s) and
// /infill as n_predict. Non-generation paths pass through unchanged.
// A generation body that is not one JSON object is refused (ok is
// false): the proxy cannot bound what it cannot read.
func clampGenerationBody(path string, body []byte) (clamped []byte, ok bool) {
	var key string
	switch path {
	case "/v1/chat/completions", "/v1/completions":
		key = "max_tokens"
	case "/completion", "/completions", "/infill":
		key = "n_predict"
	default:
		return body, true
	}
	// Raw values: a number too large for a float64 still decodes, and every
	// value the clamp does not touch is sent on as it was written.
	var req map[string]json.RawMessage
	if err := json.Unmarshal(body, &req); err != nil || req == nil {
		return nil, false
	}
	ceiling := maxCompletionTokens()
	var v float64
	if json.Unmarshal(req[key], &v) == nil && v > 0 && v <= float64(ceiling) {
		return body, true
	}
	req[key] = json.RawMessage(strconv.Itoa(ceiling))
	clamped, err := json.Marshal(req)
	return clamped, err == nil
}

func handlePassthrough(w http.ResponseWriter, r *http.Request) {
	// %q on the path quotes + escapes CR/LF so a crafted URL can't
	// fake additional log entries (go/log-injection).
	logEvent("info", fmt.Sprintf("passthrough: %s %q", r.Method, r.URL.Path),
		requestIDFromContext(r.Context()), nil)
	body, err := io.ReadAll(r.Body)
	if err != nil {
		writeError(w, http.StatusRequestEntityTooLarge, ErrResourceLimit, "request body exceeds the configured limit")
		return
	}
	if r.Method == http.MethodPost {
		clamped, ok := clampGenerationBody(r.URL.Path, body)
		if !ok {
			writeError(w, http.StatusBadRequest, ErrInvalidInput, "a generation request body must be one JSON object")
			return
		}
		body = clamped
	}
	upstreamURL := inferenceURL + r.URL.RequestURI()
	proxyReq, err := http.NewRequestWithContext(r.Context(), r.Method, upstreamURL, bytes.NewReader(body))
	if err != nil {
		writeError(w, http.StatusInternalServerError, ErrInternal, err.Error())
		return
	}
	proxyReq.Header = r.Header.Clone()
	resp, err := http.DefaultClient.Do(proxyReq)
	if err != nil {
		writeError(w, http.StatusBadGateway, ErrDependencyDown, err.Error())
		return
	}
	defer resp.Body.Close()
	for k, v := range resp.Header {
		for _, vv := range v {
			w.Header().Add(k, vv)
		}
	}
	w.WriteHeader(resp.StatusCode)
	io.Copy(w, resp.Body)
}

// openShadowCapture opens the private shadow capture an operator names in
// ATLAS_SHADOW_CAPTURE, inside ATLAS_DIAGNOSTIC_DIR, or returns nil when none is
// named. What the capture is and why it exists is in internal/shadowcapture.
func openShadowCapture() (*shadowcapture.Sink, error) {
	return shadowcapture.Open(envOr("ATLAS_DIAGNOSTIC_DIR", "/data/diagnostics"),
		envOr("ATLAS_SHADOW_CAPTURE", ""))
}

// --- Bounded graceful shutdown ----------------------------------------------
//
// main() blocked in ListenAndServe and died on log.Fatalf, so a SIGTERM cut the
// process where it stood: an agent request lost its turn mid-write, the TUI's
// permanent /events subscriber had no coordinated close, and ordered cleanup
// had nowhere to run. Anything that must flush before exit -- a diagnostic
// capture, a drained buffer -- needs that landing site to exist first.
//
// The budget is derived, not chosen. An agent request is already bounded by its
// own session context, so the drain window is exactly that session total: a
// signal arriving late in a session does not grant it a fresh 600 seconds, it
// only means the server will wait up to that long for whatever remains. On top
// sits a small margin for the close hooks.
const shutdownHookMargin = 10 * time.Second

// defaultShutdownGraceSec is what the compose file of the 3.x stack allowed
// (stop_grace_period: 650s). No compose file runs this program since #1146. It is an
// operator DECLARATION of the grace the environment will give this process --
// the proxy cannot read an orchestrator's real termination budget, so the two
// are pinned together and validated against the session configuration instead.
const defaultShutdownGraceSec = 650

type shutdownBudgetValues struct {
	drain      time.Duration
	hookMargin time.Duration
}

// shutdownBudget derives the drain window and validates it against the grace
// the operator says the environment allows.
//
// Strict: the required window must be LESS than the declared grace, so there is
// real headroom between the process finishing and the environment killing it.
// A session raised beyond what the declared grace supports refuses to serve
// rather than quietly running with a shutdown that cannot complete -- and
// rather than quietly shortening the session the operator asked for.
func shutdownBudget() (shutdownBudgetValues, error) {
	total, _ := sessionBudget() // the 600s total already contains its reserve
	need := total + shutdownHookMargin

	graceSec := defaultShutdownGraceSec
	if raw := strings.TrimSpace(os.Getenv("ATLAS_SHUTDOWN_GRACE_SEC")); raw != "" {
		n, err := strconv.Atoi(raw)
		if err != nil || n <= 0 {
			return shutdownBudgetValues{}, fmt.Errorf(
				"ATLAS_SHUTDOWN_GRACE_SEC=%q is not a positive number of seconds", raw)
		}
		graceSec = n
	}
	grace := time.Duration(graceSec) * time.Second
	if need >= grace {
		return shutdownBudgetValues{}, fmt.Errorf(
			"shutdown budget does not fit: session total %v + hook margin %v = %v, "+
				"which is not less than ATLAS_SHUTDOWN_GRACE_SEC=%v. Raise "+
				"ATLAS_SHUTDOWN_GRACE_SEC and the container/orchestrator grace period "+
				"together, or lower ATLAS_AGENT_SESSION_TIMEOUT_SEC",
			total, shutdownHookMargin, need, grace)
	}
	return shutdownBudgetValues{drain: total, hookMargin: shutdownHookMargin}, nil
}

// closeHook is ordered cleanup that runs once, after the listener has stopped
// and request draining has been classified. A hook cannot extend shutdown and
// cannot turn a completed request into a failure.
type closeHook struct {
	name string
	fn   func(context.Context) error
}

// shutdownResult says what actually happened, so a forced close is never
// mistaken for a clean one -- or for a listener failure.
type shutdownResult struct {
	signalled  bool
	forced     bool // the drain deadline expired with requests still running
	hooksRan   bool
	hookErrors []string
}

// runServer serves until the listener fails or a signal arrives, then drains
// within the budget and runs the hooks. Separated from Run so a test can drive
// a real listener, a real in-flight request and a real signal.
func runServer(srv *http.Server, ln net.Listener, signals <-chan os.Signal,
	hooks []closeHook, budget shutdownBudgetValues) (shutdownResult, error) {
	var res shutdownResult
	serveErr := make(chan error, 1)
	go func() { serveErr <- srv.Serve(ln) }()

	select {
	case err := <-serveErr:
		// A listener that never started must not sit waiting for a signal.
		if err != nil && !errors.Is(err, http.ErrServerClosed) {
			return res, err
		}
		return res, nil
	case <-signals:
		res.signalled = true
	}

	// New connections stop here. Active handlers keep their own deadlines --
	// an agent request is bounded by its session context, not by this.
	log.Printf("[lifecycle] shutdown signal received — draining for up to %v", budget.drain)

	// The infrastructure stream would otherwise hold the drain open for its
	// whole budget: nothing ends /events but the client leaving.
	events.Default.Drain()

	drainCtx, cancelDrain := context.WithTimeout(context.Background(), budget.drain)
	defer cancelDrain()
	if err := srv.Shutdown(drainCtx); err != nil {
		// Requests outlived the window. Say so as its own outcome.
		res.forced = true
		log.Printf("[lifecycle] drain deadline reached with requests still active — forcing close")
		_ = srv.Close()
	}

	res.hooksRan = true
	res.hookErrors = runCloseHooks(hooks, budget.hookMargin)
	// Drain whatever Serve reports after Shutdown; ErrServerClosed is normal.
	select {
	case err := <-serveErr:
		if err != nil && !errors.Is(err, http.ErrServerClosed) {
			return res, err
		}
	case <-time.After(time.Second):
	}
	return res, nil
}

// runCloseHooks runs the hooks in turn within one shared margin and returns
// their errors, each with its hook's name. A hook still running when the margin
// ends is reported and left behind.
func runCloseHooks(hooks []closeHook, margin time.Duration) []string {
	hookCtx, cancelHooks := context.WithTimeout(context.Background(), margin)
	defer cancelHooks()
	var hookErrors []string
	for _, h := range hooks {
		done := make(chan error, 1)
		go func(h closeHook) { done <- h.fn(hookCtx) }(h)
		select {
		case err := <-done:
			if err != nil {
				hookErrors = append(hookErrors, h.name+": "+err.Error())
			}
		case <-hookCtx.Done():
			hookErrors = append(hookErrors, h.name+": "+hookCtx.Err().Error())
		}
	}
	for _, e := range hookErrors {
		log.Printf("[lifecycle] close hook failed: %s", e)
	}
	return hookErrors
}

func Run() {
	log.SetFlags(log.Ltime | log.Lmicroseconds)
	// Private-value filtering: every log line passes through the
	// filter before it reaches stderr (logsafe.Writer).
	// In json mode the filtered line is then wrapped into a JSON
	// record; the record stamps its own ts, so the log package's
	// time prefix is dropped to keep it out of msg.
	out := io.Writer(os.Stderr)
	if logJSON {
		log.SetFlags(0)
		out = jsonLineWriter{w: os.Stderr}
	}
	log.SetOutput(logsafe.Writer{W: out})

	addr := ":" + proxyPort
	log.Printf("ATLAS Proxy v3.1.8 starting on %s", addr)
	log.Printf("  Inference: %s", inferenceURL)
	log.Printf("  Geometric Lens: %s", lensURL)
	log.Printf("  Sandbox: %s", sandboxURL)
	log.Printf("  Pipeline: agent loop (/v1/agent) + V3 candidate pipeline in v3-service for T2/T3 writes")
	// Host execution runs every command with the shell found at start.
	if resolveVerifyTarget("") == "host" {
		if hostShellErr != nil {
			log.Fatalf("configuration: %v", hostShellErr)
		}
		log.Printf("  Host shell: %s", hostShell)
	}

	installTokenTransport()

	// Probe geometric-lens and ASA calibration so operators see the same
	// verdict the TUI's header badge will render, as one calibration view (Lens
	// and ASA lines) at startup.
	logCalibrationStatusAtStartup()
	memoryenvelope.LogOverruns(declaredMemoryEnvelope())

	if envOr("ATLAS_KEEP_LLAMA_WARM", "1") != "0" {
		go keepLlamaWarm()
		log.Printf("  Keep-warm: pinging %s every 45s (set ATLAS_KEEP_LLAMA_WARM=0 to disable)", inferenceURL)
	}

	// Validated before the listener opens: a shutdown that cannot finish
	// inside the environment's grace is a configuration error, not something
	// to discover during a deploy.
	budget, err := shutdownBudget()
	if err != nil {
		log.Fatalf("configuration: %v", err)
	}
	log.Printf("  Shutdown: drain up to %v, then %v for close hooks", budget.drain, budget.hookMargin)

	server := &http.Server{
		Addr:              addr,
		Handler:           newServerHandler(),
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       30 * time.Second,
		IdleTimeout:       90 * time.Second,
	}
	// Opened before the listener: a capture that cannot be created is a
	// configuration error to discover now, not mid-acquisition.
	sink, err := openShadowCapture()
	if err != nil {
		log.Fatalf("configuration: %v", err)
	}
	var hooks []closeHook
	if sink != nil {
		shadowcapture.SetActive(sink)
		log.Printf("  Shadow capture: enabled (%s)", os.Getenv("ATLAS_SHADOW_CAPTURE"))
		hooks = append(hooks, closeHook{
			name: "shadow-capture",
			fn: func(hctx context.Context) error {
				return sink.Close(hctx, budget.hookMargin)
			},
		})
	}

	ln, err := net.Listen("tcp", addr)
	if err != nil {
		log.Fatalf("listen %s: %v", addr, err)
	}
	signals := make(chan os.Signal, 2)
	signal.Notify(signals, syscall.SIGINT, syscall.SIGTERM)
	defer signal.Stop(signals)

	// hooks is empty unless a diagnostic capture is configured, which is the
	// ordinary production path and costs nothing.
	res, serveErr := runServer(server, ln, signals, hooks, budget)
	if serveErr != nil {
		log.Printf("server error: %v", serveErr)
		os.Exit(1)
	}
	switch {
	case res.forced:
		log.Printf("[lifecycle] shutdown complete (forced: requests outlived the drain window)")
	case res.signalled:
		log.Printf("[lifecycle] shutdown complete")
	}
}

// keepLlamaWarm pings llama-server with a 1-token completion every 45s. Keeps
// the model loaded in VRAM, the slot's prompt cache live, and the TCP keepalive
// fresh — avoiding the cold-start path that fires after 1-2 min idle.
// Disable with ATLAS_KEEP_LLAMA_WARM=0.
func keepLlamaWarm() {
	const interval = 45 * time.Second
	// Wait for llama-server to come up before starting the loop.
	time.Sleep(15 * time.Second)
	body, _ := json.Marshal(map[string]any{
		"messages":    []map[string]string{{"role": "user", "content": "."}},
		"max_tokens":  1,
		"temperature": 0.0,
	})
	client := &http.Client{Timeout: 60 * time.Second}
	for {
		req, err := http.NewRequest("POST", inferenceURL+"/v1/chat/completions", bytes.NewReader(body))
		if err == nil {
			req.Header.Set("Content-Type", "application/json")
			resp, err := client.Do(req)
			if err == nil {
				resp.Body.Close()
			}
		}
		time.Sleep(interval)
	}
}

// ---------------------------------------------------------------------------
// Request and file tiers (classified by turnpolicy.ClassifyAgentTier and
// turnpolicy.ClassifyFileTier)
// ---------------------------------------------------------------------------

// The type Tier and its values are in the package turnpolicy. The loop keeps
// these names, because 92 of its files use them and release 4.0 deletes the
// loop.
type Tier = turnpolicy.Tier

const (
	Tier0Conversational = turnpolicy.Tier0Conversational
	Tier1Simple         = turnpolicy.Tier1Simple
	Tier2Medium         = turnpolicy.Tier2Medium
	Tier3Hard           = turnpolicy.Tier3Hard
)

var classifyFileTier = turnpolicy.ClassifyFileTier

// Correlation IDs + structured logging.
//
// Every inbound request gets an X-ATLAS-Request-ID (read from the client
// or generated), echoed in the response and stored in the request
// context. Outbound calls to llama/v3/lens/sandbox forward the same ID
// (tokenTransport reads it from the request context), so one turn is
// traceable across services.
//
// Log format is line-oriented by default; ATLAS_LOG_FORMAT=json emits
// one JSON object per line with stable fields. Both paths still pass
// through the private-value filter (Run() wraps the log writer).

type ctxKey string

const requestIDKey ctxKey = "atlas-request-id"

func newRequestID() string {
	b := make([]byte, 8)
	if _, err := rand.Read(b); err != nil {
		return "req-unknown"
	}
	return "req-" + hex.EncodeToString(b)
}

func requestIDFromContext(ctx context.Context) string {
	if v, ok := ctx.Value(requestIDKey).(string); ok {
		return v
	}
	return ""
}

// newServerHandler is the proxy's handler as the server runs it: the routes,
// which take only requests of the form the clients send, behind the check of
// the service token, each request with its id, and no body over
// maxRequestBodyBytes.
func newServerHandler() http.Handler {
	routes := acceptOnlyJSONFromClients(newProxyMux())
	return http.MaxBytesHandler(withRequestID(requireServiceToken(routes)), maxRequestBodyBytes)
}

// withRequestID wraps a handler so every request carries a correlation
// ID (client-provided or generated), echoed back and put in the context.
func withRequestID(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		id := strings.TrimSpace(r.Header.Get(wire.RequestIDHeader))
		if id == "" {
			id = newRequestID()
		}
		w.Header().Set(wire.RequestIDHeader, id)
		ctx := context.WithValue(r.Context(), requestIDKey, id)
		next.ServeHTTP(w, r.WithContext(ctx))
	})
}

// --- structured logging --------------------------------------------------

var logJSON = strings.EqualFold(os.Getenv("ATLAS_LOG_FORMAT"), "json")

// logEvent emits one structured record. In json mode it's a JSON object
// with stable fields; otherwise a readable line. request_id is included
// when present. Fields beyond the standard set are passed as kv pairs.
func logEvent(level, msg, requestID string, kv map[string]interface{}) {
	if logJSON {
		rec := map[string]interface{}{
			"ts":      time.Now().UTC().Format(time.RFC3339Nano),
			"level":   level,
			"service": "atlas-proxy",
			"version": APIVersion,
			"msg":     msg,
		}
		if requestID != "" {
			rec["request_id"] = requestID
		}
		for k, v := range kv {
			rec[k] = v
		}
		b, err := json.Marshal(rec)
		if err != nil {
			log.Printf("%s: %s", level, msg)
			return
		}
		log.Printf("%s", b)
		return
	}
	// line mode
	if requestID != "" {
		log.Printf("[%s] [%s] %s", level, requestID, msg)
	} else {
		log.Printf("[%s] %s", level, msg)
	}
}

// jsonLineWriter converts each (already private-value-filtered) log line
// into the same JSON record shape logEvent emits, so ATLAS_LOG_FORMAT=json
// covers every log call in the process, not only logEvent call sites.
// Lines that are already JSON objects (logEvent's json-mode output) pass
// through unchanged.
type jsonLineWriter struct {
	w io.Writer
}

func (j jsonLineWriter) Write(p []byte) (int, error) {
	line := bytes.TrimRight(p, "\n")
	if len(line) > 0 && line[0] == '{' && json.Valid(line) {
		return j.w.Write(p)
	}
	rec := map[string]interface{}{
		"ts":      time.Now().UTC().Format(time.RFC3339Nano),
		"level":   "info",
		"service": "atlas-proxy",
		"version": APIVersion,
		"msg":     string(line),
	}
	b, err := json.Marshal(rec)
	if err != nil {
		return j.w.Write(p)
	}
	b = append(b, '\n')
	if _, err := j.w.Write(b); err != nil {
		return 0, err
	}
	return len(p), nil
}

// Internal service authentication (per-installation token).
//
// One random token, generated by `atlas init` into
// secrets/service-token (0600) and mounted read-only into every
// container at /run/atlas-secrets/service-token, authenticates
// internal and client requests as `Authorization: Bearer <token>`.
//
// Enforcement is enabled iff a token file is configured and readable:
// an install that never ran `atlas init` stays open on localhost, and
// `atlas doctor` flags it. /health, /ready and /version stay
// unauthenticated (compose/K8s probes are headerless curl).
//
// The token value must never be logged, placed in argv, or echoed in
// error bodies.

// serviceToken is loaded once at startup. Rotation = rewrite the file
// (atlas init --rotate-token) + restart the stack.
var serviceToken = loadServiceToken()

func loadServiceToken() string {
	path := os.Getenv("ATLAS_SERVICE_TOKEN_FILE")
	if path == "" {
		path = "/run/atlas-secrets/service-token"
	}
	token, err := readServiceToken(path)
	if err != nil {
		log.Fatal(err)
	}
	return token
}

// readServiceToken reads the token file. A file that is not there is no
// token: auth disabled (doctor warns). A file that is there but cannot be
// read is an error: without a token the proxy would check nothing, so it
// stops and says why.
func readServiceToken(path string) (string, error) {
	data, err := os.ReadFile(path)
	if errors.Is(err, fs.ErrNotExist) {
		return "", nil
	}
	if err != nil {
		return "", fmt.Errorf("the service token file %s cannot be read (%w), so the proxy stops rather than "+
			"run with no check. It runs as user %d: make the file readable for that user", path, err, os.Getuid())
	}
	return strings.TrimSpace(string(data)), nil
}

// authOpenPaths never require the token: health probes are headerless
// curl in compose/K8s, and /ready gates orchestration.
func authOpenPath(path string) bool {
	return path == healthPath || path == "/ready" || path == "/version"
}

func bearerToken(r *http.Request) string {
	h := r.Header.Get("Authorization")
	const prefix = "Bearer "
	if strings.HasPrefix(h, prefix) {
		return h[len(prefix):]
	}
	return ""
}

// requireServiceToken wraps a handler with token enforcement.
func requireServiceToken(next http.Handler) http.Handler {
	if serviceToken == "" {
		return next
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if authOpenPath(r.URL.Path) {
			next.ServeHTTP(w, r)
			return
		}
		got := bearerToken(r)
		if subtle.ConstantTimeCompare([]byte(got), []byte(serviceToken)) != 1 {
			// No token material in the response or the log line.
			writeError(w, http.StatusUnauthorized, ErrUnauthorized,
				"internal service auth is enabled; send Authorization: "+
					"Bearer <service-token> (secrets/service-token)")
			return
		}
		next.ServeHTTP(w, r)
	})
}

// tokenTransport injects the service token into outbound requests to the
// stack's own services (proxy -> llama/v3/lens/sandbox, see isStackAddress)
// unless the caller already set an Authorization header (e.g. the /v1/chat
// passthrough forwarding a client's own header).
type tokenTransport struct {
	base http.RoundTripper
}

func (t *tokenTransport) RoundTrip(req *http.Request) (*http.Response, error) {
	// Forward the correlation ID (if the request carries one in context)
	// so downstream service logs join the same trace.
	if id := requestIDFromContext(req.Context()); id != "" &&
		req.Header.Get(wire.RequestIDHeader) == "" {
		req = req.Clone(req.Context())
		req.Header.Set(wire.RequestIDHeader, id)
	}
	if serviceToken != "" && req.Header.Get("Authorization") == "" && isStackAddress(req.URL) {
		req = req.Clone(req.Context())
		req.Header.Set("Authorization", "Bearer "+serviceToken)
	}
	base := t.base
	if base == nil {
		base = http.DefaultTransport
	}
	return base.RoundTrip(req)
}

// isStackAddress says whether a request goes to one of the services that the
// proxy is configured to call: same scheme, host and port. Only those get the
// service token. The transport sees each step of a redirect as a request of
// its own, so a redirect to any other address gets no token either.
func isStackAddress(u *url.URL) bool {
	stack := []string{inferenceURL, lensURL, sandboxURL, v3URL, envOr("ATLAS_LLAMA_URL", inferenceURL)}
	for _, address := range stack {
		configured, err := url.Parse(address)
		if err == nil && strings.EqualFold(configured.Scheme, u.Scheme) &&
			strings.EqualFold(configured.Hostname(), u.Hostname()) && portOf(configured) == portOf(u) {
			return true
		}
	}
	return false
}

// portOf is the port of an address, also when the address leaves it out.
func portOf(u *url.URL) string {
	if port := u.Port(); port != "" {
		return port
	}
	if strings.EqualFold(u.Scheme, "https") {
		return "443"
	}
	return "80"
}

// installTokenTransport wires outbound injection through the two
// transport choke points: the process default (covers every client
// with a nil Transport — http.DefaultClient, &http.Client{} literals,
// http.Post) and the dedicated LLM streaming client.
// The transport is installed even when auth is unconfigured: RoundTrip
// guards token injection on serviceToken, and correlation-ID forwarding
// must work on open-localhost installs too.
func installTokenTransport() {
	http.DefaultTransport = &tokenTransport{base: http.DefaultTransport}
	llmStreamClient.Transport = &tokenTransport{base: llmStreamClient.Transport}
	if serviceToken != "" {
		log.Printf("  Internal auth: enabled (token file configured)")
	}
}

// API / protocol versioning and a stable error-code taxonomy.
//
// APIVersion is the contract version for the proxy's HTTP + SSE surface.
// Clients read it from GET /version (and it rides on error envelopes) so
// a breaking change is a visible version bump, not a silent shape change.
//
// ErrorCode is a CLOSED set of machine-readable codes. Clients switch on
// the code, never on the human message — the message can change freely;
// the code is the contract. New failure modes get a new code; existing
// codes keep their meaning.

// APIVersion follows semver; bump minor for additive, major for breaking.
const APIVersion = "1.0.0"

// ProtocolVersion is the SSE event-envelope contract version (see
// internal/wire/events.go / atlas.events).
const ProtocolVersion = 1

type ErrorCode string

const (
	ErrUnauthorized   ErrorCode = "unauthorized"
	ErrInvalidInput   ErrorCode = "invalid_input"
	ErrUnsupported    ErrorCode = "unsupported_operation"
	ErrDependencyDown ErrorCode = "dependency_unavailable"
	ErrResourceLimit  ErrorCode = "resource_limit"
	ErrInternal       ErrorCode = "internal_error"
)

// AllErrorCodes is the canonical closed set (asserted by the contract
// test against the documented taxonomy). Every code here is emitted by
// a live writeError call.
var AllErrorCodes = []ErrorCode{
	ErrUnauthorized, ErrInvalidInput, ErrUnsupported,
	ErrDependencyDown, ErrResourceLimit, ErrInternal,
}

// ErrorEnvelope is the stable error shape: a code (switch on this), a
// human message, and the API version.
type ErrorEnvelope struct {
	Error      string `json:"error"`  // the ErrorCode
	Detail     string `json:"detail"` // human message (may change)
	APIVersion string `json:"api_version"`
}

func writeError(w http.ResponseWriter, status int, code ErrorCode,
	detail string) {
	writeJSON(w, status, ErrorEnvelope{
		Error:      string(code),
		Detail:     detail,
		APIVersion: APIVersion,
	})
}

// writeJSON answers with v as JSON, with the given status.
func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func handleVersion(w http.ResponseWriter, r *http.Request) {
	total, _ := sessionBudget()
	writeJSON(w, http.StatusOK, map[string]interface{}{
		"api_version":      APIVersion,
		"protocol_version": ProtocolVersion,
		"error_codes":      AllErrorCodes,
		// The tool-call grammar mode this process applies. A run records
		// it: two installs of one model can differ here and behave
		// differently.
		"grammar_mode": effectiveGrammarMode(),
		// The session limit a measurement's budget has to equal.
		"session_timeout_s": int(total / time.Second),
	})
}

// containerMarkers are files a container runtime creates in every
// container: Docker writes /.dockerenv, Podman writes /run/.containerenv.
// A var so tests can point it at temp paths.
var containerMarkers = []string{"/.dockerenv", "/run/.containerenv"}

// isContainerized reports whether this process runs in a container.
// ATLAS_WORKSPACE_DIR is no signal: a proxy that runs on the host can set
// it too (see .github/CONTRIBUTING.md). Kubernetes, and so K3s, sets
// KUBERNETES_SERVICE_HOST in every pod, where containerd creates neither
// marker file.
func isContainerized() bool {
	if os.Getenv("KUBERNETES_SERVICE_HOST") != "" {
		return true
	}
	for _, m := range containerMarkers {
		if _, err := os.Stat(m); err == nil {
			return true
		}
	}
	return false
}

func handleWorkspace(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		writeError(w, http.StatusMethodNotAllowed,
			ErrUnsupported, "method not allowed")
		return
	}
	hostPath := os.Getenv("ATLAS_PROJECT_DIR")
	containerPath := os.Getenv("ATLAS_WORKSPACE_DIR")
	containerized := isContainerized()
	if !filepath.IsAbs(hostPath) {
		hostPath = ""
	}
	writeJSON(w, http.StatusOK, map[string]interface{}{
		"project_dir":   hostPath,
		"working_dir":   containerPath,
		"containerized": containerized,
	})
}
