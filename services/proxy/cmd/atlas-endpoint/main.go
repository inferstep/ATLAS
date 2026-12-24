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
	"maps"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/signal"
	"slices"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/itigges22/atlas-proxy/internal/endpoint"
	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/events"
	"github.com/itigges22/atlas-proxy/internal/logsafe"
	"github.com/itigges22/atlas-proxy/internal/wire"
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
	candidates, err := candidateSettings()
	if err != nil {
		return err
	}
	handler := productHandler(keyFile, engineURL, serviceToken, engineSlots, candidates)
	if err := setSavedStart(&handler); err != nil {
		return err
	}
	if err := applyResearchSettings(&handler); err != nil {
		return err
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

// productHandler gives the handler of the product, with each switch of Part 6, section 6.6, step 7 in the position that its item measured.
func productHandler(keyFile, engineURL, serviceToken string, engineSlots int, candidates candidates) endpoint.ChatCompletions {
	return endpoint.ChatCompletions{
		ClientKey:          func() string { return readClientKey(keyFile, serviceToken) },
		EngineURL:          engineURL,
		EngineKey:          serviceToken,
		FormChecks:         true,  // #1141: the checks find each invalid tool call of the replay. An unrepaired call goes to the client.
		LoopChecks:         false, // #1142: the check failed its frozen rule.
		Masking:            true,  // #1140: the paired replay gave NO HARM (docs/reports/4.0/product-masking-replay-results.md).
		ReturnCutReasoning: true,  // #1152: its registered round gave Gain (docs/reports/4.0/cut-reasoning-return-results.md).
		OutputTokens:       4096,  // The output allowance of the replay. With no ContextTokens, masking reads the slot size from the engine.
		CompactionPrompts:  profiles.Compaction.SummaryPrompts,
		TitleSystemPrompt:  profiles.TitlePrompt,
		Candidates:         candidates.on, // #1151: off until its gain is measured.
		V3URL:              candidates.url,
		V3Key:              serviceToken,
		V3Limits:           candidates.limits,
		EngineSlots:        engineSlots,
		AgentSlot:          true, // GF-762: on, an agent turn names its slot and a title does not wait (docs/reports/4.0/agent-slot-choice.md).
		SessionSlots:       true, // GF-1205: on, each session keeps a slot of its own (docs/reports/4.0/session-slots.md).
		SavedStart:         true, // GF-1513: its registered test passed (docs/reports/4.0/saved-start-repair.md). ATLAS_SAVED_START turns it off.
	}
}

// setSavedStart reads the switch of the saved start, and the folder that the engine also uses.
func setSavedStart(handler *endpoint.ChatCompletions) error {
	on, err := strconv.ParseBool(setting("ATLAS_SAVED_START", "true"))
	if err != nil {
		return fmt.Errorf("ATLAS_SAVED_START must be true or false: %w", err)
	}
	handler.SavedStart = on
	handler.SavedStartFolder = setting("ATLAS_SAVED_START_FOLDER", "")
	return nil
}

// applyResearchSettings sets the switches that only a research setting turns on, and reads the V3 settings that they need.
func applyResearchSettings(handler *endpoint.ChatCompletions) error {
	evidenceChain, err := evidenceChainSetting(handler.Candidates)
	if err != nil {
		return err
	}
	handler.EvidenceChain = evidenceChain // #1769: a research switch, off until its gain is measured.
	contextMethod, err := contextMethodSetting(evidenceChain, handler.Candidates)
	if err != nil {
		return err
	}
	setContextMethod(handler, contextMethod)
	if err := setSwitchesOn(handler); err != nil {
		return err
	}
	if handler.PlanElement && contextMethod == "off" {
		return errors.New("PlanElement in ATLAS_SWITCHES_ON has no effect with ATLAS_CONTEXT_METHOD=off; use layer1 or full")
	}
	if evidenceChain || handler.SyntaxCheck { // The repair of the chain and the parse check use the V3 service.
		handler.V3URL, handler.V3Limits, err = serviceSettings()
		if err != nil {
			return err
		}
	}
	if handler.Candidates || evidenceChain {
		handler.V3StagesOff, err = v3StagesOff()
	}
	return err
}

// setting reads one setting from the environment, or gives its default.
func setting(name, fallback string) string {
	if value := os.Getenv(name); value != "" { //nolint:forbidigo // The settings of the endpoint command; the README lists each one.
		return value
	}
	return fallback
}

// candidates holds the settings of the V3 candidates.
type candidates struct {
	on     bool
	url    string
	limits wire.V3Limits
}

// candidateSettings reads the switch of the V3 candidates. With the switch off, it reads no other setting,
// so a wrong address or count does not stop the endpoint. With the switch on, each wrong setting is an error.
func candidateSettings() (candidates, error) {
	on, err := strconv.ParseBool(setting("ATLAS_CANDIDATES", "false"))
	if err != nil {
		return candidates{}, fmt.Errorf("ATLAS_CANDIDATES must be true or false: %w", err)
	}
	if !on {
		return candidates{}, nil
	}
	address, limits, err := serviceSettings()
	if err != nil {
		return candidates{}, err
	}
	return candidates{on: true, url: address, limits: limits}, nil
}

// serviceSettings reads the address of the V3 service and the counts that bound its work.
// The start values of the counts are those of the V3 service.
func serviceSettings() (string, wire.V3Limits, error) {
	address := setting("ATLAS_V3_URL", "http://localhost:8070")
	parsed, err := url.Parse(address)
	if err != nil || (parsed.Scheme != "http" && parsed.Scheme != "https") || parsed.Host == "" {
		return "", wire.V3Limits{}, errors.New("ATLAS_V3_URL must be an http or https address")
	}
	var limits wire.V3Limits
	for _, count := range []struct {
		name    string
		start   string
		minimum int
		value   *int
	}{
		{"ATLAS_V3_MODEL_CALLS", "40", 0, &limits.ModelCalls},
		{"ATLAS_V3_CANDIDATES", "6", 1, &limits.Candidates},
		{"ATLAS_V3_REPAIRS", "2", 0, &limits.Repairs},
	} {
		number, err := strconv.Atoi(setting(count.name, count.start))
		if err != nil || number < count.minimum {
			return "", wire.V3Limits{}, fmt.Errorf("%s must be a whole number, %d or more", count.name, count.minimum)
		}
		*count.value = number
	}
	return strings.TrimSuffix(address, "/"), limits, nil
}

// v3Stages is the list of the V3 stage names that a request can switch off.
// It must hold the same names as STAGES in services/v3-service/stage_telemetry.py.
// The test tests/contracts/test_v3_stage_names.py checks the two lists.
var v3Stages = []string{
	"probe", "budget_forcing", "self_tests", "early_exit", "allocation",
	"plansearch", "divsampling", "sandbox_selection", "pr_cot", "refinement",
}

// v3StagesOff reads ATLAS_V3_STAGES_OFF: a comma-separated list of V3 stage names.
// It gives false for each name. An empty setting gives an empty map, so each stage stays on.
// An unknown or empty name is an error that names the setting and the known stages.
func v3StagesOff() (map[string]bool, error) {
	value := setting("ATLAS_V3_STAGES_OFF", "")
	off := map[string]bool{}
	if strings.TrimSpace(value) == "" {
		return off, nil
	}
	for _, part := range strings.Split(value, ",") {
		name := strings.TrimSpace(part)
		if name == "" {
			return nil, fmt.Errorf("ATLAS_V3_STAGES_OFF has an empty stage name; known stages are %s",
				strings.Join(v3Stages, ","))
		}
		if !slices.Contains(v3Stages, name) {
			return nil, fmt.Errorf("ATLAS_V3_STAGES_OFF has the unknown stage %q; known stages are %s",
				name, strings.Join(v3Stages, ","))
		}
		off[name] = false
	}
	return off, nil
}

// evidenceChainSetting reads the research switch of the evidence chain. No measurement has the evidence chain
// and the V3 candidates together, so the endpoint does not start with both.
func evidenceChainSetting(candidatesOn bool) (bool, error) {
	on, err := strconv.ParseBool(setting("ATLAS_EVIDENCE_CHAIN", "false"))
	if err != nil {
		return false, fmt.Errorf("ATLAS_EVIDENCE_CHAIN must be true or false: %w", err)
	}
	if on && candidatesOn {
		return false, errors.New("ATLAS_EVIDENCE_CHAIN and ATLAS_CANDIDATES cannot both be true")
	}
	return on, nil
}

// contextMethodSetting reads the research setting of the context method: off, layer1 or full. No measurement has the context
// method together with the evidence chain or the V3 candidates, so the endpoint does not start with them.
func contextMethodSetting(evidenceChain, candidatesOn bool) (string, error) {
	method := setting("ATLAS_CONTEXT_METHOD", "off")
	switch {
	case method != "off" && method != "layer1" && method != "full":
		return "", fmt.Errorf("ATLAS_CONTEXT_METHOD must be off, layer1 or full, not %q", method)
	case method != "off" && evidenceChain:
		return "", errors.New("ATLAS_CONTEXT_METHOD must be off when ATLAS_EVIDENCE_CHAIN is true")
	case method != "off" && candidatesOn:
		return "", errors.New("ATLAS_CONTEXT_METHOD must be off when ATLAS_CANDIDATES is true")
	}
	return method, nil
}

// setContextMethod sets the four switches of the context method (#1195). They are off until their gain is measured.
func setContextMethod(handler *endpoint.ChatCompletions, method string) {
	handler.CompiledPrompt = method != "off"
	handler.SessionScope = method != "off"
	handler.SessionRank = method == "full"
	handler.SessionRecall = method == "full"
}

// setSwitchesOn reads the research setting ATLAS_SWITCHES_ON: a comma-separated list of switch names. It turns on each named switch.
// An unknown or empty name is an error that names the setting and the known switches.
func setSwitchesOn(handler *endpoint.ChatCompletions) error {
	switches := map[string]*bool{
		"ApplyGate":        &handler.ApplyGate,
		"LoopChecks":       &handler.LoopChecks,
		"MaskingTuned":     &handler.MaskingTuned,
		"PlanElement":      &handler.PlanElement,
		"SessionRowRepair": &handler.SessionRowRepair,
		"SessionRuleGate":  &handler.SessionRuleGate,
		"ShortToolView":    &handler.ShortToolView,
		"SyntaxCheck":      &handler.SyntaxCheck,
	}
	value := setting("ATLAS_SWITCHES_ON", "")
	if strings.TrimSpace(value) == "" {
		return nil
	}
	for _, part := range strings.Split(value, ",") {
		name := strings.TrimSpace(part)
		field, known := switches[name]
		if !known {
			return fmt.Errorf("ATLAS_SWITCHES_ON has the empty or unknown switch %q; known switches are %s",
				name, strings.Join(slices.Sorted(maps.Keys(switches)), ","))
		}
		*field = true
	}
	return nil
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
