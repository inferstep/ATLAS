// Package endpoint serves the Chat Completions API.
package endpoint

import (
	"bytes"
	"context"
	"crypto/rand"
	"crypto/subtle"
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"slices"
	"strings"
	"time"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/events"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/internal/wire"
)

const (
	chatPath   = "/v1/chat/completions"
	modelsPath = "/v1/models"
)
const headerContentType = "Content-Type"
const contentTypeJSON = "application/json"

type ChatCompletions struct {
	ClientKey         func() string // Returns the current client key, or an empty string if unavailable.
	EngineURL         string        // Base URL of the engine.
	EngineKey         string
	Transport         http.RoundTripper // nil uses http.DefaultTransport.
	Sessions          *session.Store    // Shared by all agent turns on this route.
	Logger            *slog.Logger      // nil uses the default request log.
	FormChecks        bool              // Enable tool form checks and up to two private repairs.
	LoopChecks        bool              // Stop repeated output and repeated tool calls, and repair them on the same path.
	SessionHeader     string            // Empty uses the session header of the client profile.
	TitleSystemPrompt string            // Exact title prompt from the active profile. Empty disables the rule.
	EngineSlots       int               // Configured engine slot count. Defaults to one.
	AgentSlot         bool              // Ask for an engine slot for each engine call of an agent turn, when the engine has a second slot.
	SessionSlots      bool              // With AgentSlot: give each session a slot of its own. Off, all agent turns ask for slot 0.
	// Masking replaces old tool result bodies in agent turns and compaction calls (Level 1).
	Masking bool
	// MaskingTuned makes Masking keep the newest steps in full, as many as the client profile names, and not the 3 newest
	// results (#1183). It has no effect without Masking or for a client that no profile recognizes. Off by default.
	MaskingTuned bool
	// ReturnCutReasoning appends the cut reasoning of trailing output-limit pairs to the engine request body. Off by default.
	ReturnCutReasoning bool
	// ShortToolView replaces the known tool texts of the client by the short texts of its profile in the engine request.
	// Unknown texts stay unchanged. Off by default.
	ShortToolView bool
	// EvidenceChain adds the work state block to the last message of an agent turn, and it sends a code change after a
	// failed check to the V3 service for a repair (#1769). The block needs Masking, which counts the tokens of the request.
	// The repair needs FormChecks, V3URL and V3Limits. It also adds the completion note to the final reply of a turn with
	// an applied change, and it removes a returned note from the request. A research switch, off by default.
	EvidenceChain bool
	// TextGates asks the model one time for a new reply when a final reply promises work and stops (#1193).
	// It needs FormChecks, and it never blocks a reply. A research switch, off by default.
	TextGates bool
	// ApplyGate asks the model one time to correct an edit that the client cannot apply to the known text of its file (#1187).
	// It needs FormChecks, and it never blocks a call. A research switch, off by default.
	ApplyGate bool
	// CompiledPrompt replaces the messages before the newest steps of a long agent turn with one message that the ledger
	// makes (#1184). It needs Masking and a client that a profile recognizes. A research switch, off by default.
	CompiledPrompt bool
	// SessionScope adds a card for each earlier task and the session rules of the user to the message of CompiledPrompt,
	// which it needs (#1188). A research switch, off by default.
	SessionScope bool
	// SessionRuleGate asks the model one time to select the next step again when a tool call goes against a rule that the
	// user typed, such as "Never change a.py." (#1188). It needs FormChecks, and it never blocks a call. A research switch,
	// off by default.
	SessionRuleGate bool
	// SessionRowRepair asks the model one time to select the next step again when a write or an edit defines a Python name
	// that the session already defined in another file (#1188). It needs FormChecks, and it never blocks a call.
	// A research switch, off by default.
	SessionRowRepair bool
	// PlanElement asks the model for a short plan with one active step and writes it at the end of the packet (#1185).
	// It needs CompiledPrompt and the session store. A research switch, off by default.
	PlanElement bool
	// SessionRank adds old regions of the session to a compiled prompt, the best text match with the current request
	// first (#1195). It acts only while the current request follows the packet. With no compiled prompt it does nothing.
	// A research switch, off by default.
	SessionRank bool
	// SessionRecall brings back the best old region with a name that the newest model output has and the request does not
	// show (#1188). It needs SessionRank and acts only where that switch acts. A research switch, off by default.
	SessionRecall bool
	// SyntaxCheck asks the model one time to correct a written code file that the V3 service cannot parse (#1187).
	// It needs FormChecks and V3URL, and it never blocks a call. A research switch, off by default.
	SyntaxCheck bool
	// SavedStart restores Part 1 of a new session, the system text and the tool definitions, from a file of the engine
	// (docs/reports/4.0/saved-start-repair.md). It needs SessionSlots, and SavedStartFolder that the engine also uses.
	SavedStart        bool
	SavedStartFolder  string   // The slot folder of the engine. Empty: no saved starts.
	ContextTokens     int      // Prompt and output tokens of one engine slot. With zero, masking reads the slot size from the engine for each request.
	OutputTokens      int      // Output allowance that masking reserves when a request names no limit.
	CompactionPrompts []string // Starts of the summary instructions from the active profile.
	// Debug switch, off by default: keep each engine request body in the file "requests" of the session.
	// The bodies hold the code of the user.
	SaveEngineRequests bool
	// Candidates sends each code write or edit of a checked reply to the V3 service (#1151). Off by default.
	Candidates  bool
	V3URL       string          // Base URL of the V3 service.
	V3Key       string          // Internal service token sent to the V3 service. Empty sends no Authorization header.
	V3Limits    wire.V3Limits   // The counts that bound the V3 work of one chat request.
	V3StagesOff map[string]bool // V3 stages to switch off for each request, each as false. Empty keeps each stage on.
	// Score gives the score of the turn verifier for a reply and the deliver threshold, each nil when not known.
	// nil means no turn verifier: the endpoint has none yet, so only tests set it.
	Score func(openai.AssistantReply) (score, threshold *float64)

	slots     *slotTable     // Register sets it when SessionSlots applies. nil: all agent turns use slot 0.
	record    *requestRecord // serve sets it on its own copy of the handler, so it belongs to one request.
	keptSteps int            // engineBody sets it on its own copy when MaskingTuned applies. 0: keep the 3 newest results.
}

// Register adds the routes of the public interface (ADR 0022) to mux.
func (h ChatCompletions) Register(mux *http.ServeMux) {
	if h.Sessions == nil {
		h.Sessions = session.NewStore(session.Options{Compaction: profiles.Compaction})
	}
	if h.SessionHeader == "" {
		h.SessionHeader = profiles.SessionHeader
	}
	if h.Logger == nil {
		h.Logger = slog.Default()
	}
	if h.SessionSlots && h.AgentSlot && h.EngineSlots > 1 {
		h.slots = &slotTable{slots: make([]slotUse, h.EngineSlots)}
	}
	mux.HandleFunc("POST "+chatPath, h.logged(chatPath, h.keyed(h.serve)))
	mux.HandleFunc("GET "+modelsPath, h.logged(modelsPath, h.keyed(h.models)))
	mux.HandleFunc("GET /events", h.keyed(serveEvents))
	mux.HandleFunc("GET /health", h.health)
	mux.HandleFunc("GET /ready", h.ready)
	version := events.FormatVersion()
	mux.HandleFunc("GET /version", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set(headerContentType, contentTypeJSON)
		_ = json.NewEncoder(w).Encode(map[string]int{"format_version": version})
	})
}

func (h ChatCompletions) authorized(r *http.Request) bool {
	headers := r.Header.Values("Authorization")
	if h.ClientKey == nil || len(headers) != 1 {
		return false
	}
	scheme, token, _ := strings.Cut(headers[0], " ")
	key := h.ClientKey()
	return key != "" && strings.EqualFold(scheme, "Bearer") &&
		subtle.ConstantTimeCompare([]byte(strings.TrimLeft(token, " ")), []byte(key)) == 1
}

// The engine owns all fields except those needed to route the request and report progress.
type chatFields struct {
	Model         string                `json:"model"`
	Messages      []openai.Message      `json:"messages"`
	Tools         []json.RawMessage     `json:"tools"`
	Stream        bool                  `json:"stream"`
	StreamOptions *openai.StreamOptions `json:"stream_options"`
	title         bool
	slot          int  // The engine slot of an agent turn or summary request, also for its repair calls.
	newSession    bool // The session has no slot yet and the request has no reply of the model.
	passThrough   bool // Level 0 (plain chat and fallbacks): no engineBody rewrites and no completion note.
	recognized    bool // A client profile has the version of the client. The candidate step needs it.
	// toolView is the short tool view. The first engine call makes it, and the repair calls use it again.
	toolView *toolView
	unmasked unmaskedRequest // engineBody sets it when a packet can replace the old messages.
	carried  []string        // The typed user messages from before a compaction, when the request has its session.
	turn     *session.Turn   // The turn of the session that holds the plan, when the request has its session.
	planned  bool            // The request made its one plan call.
}

func (h ChatCompletions) serve(w http.ResponseWriter, r *http.Request) {
	body, err := io.ReadAll(r.Body)
	if err != nil {
		writeError(w, http.StatusBadRequest, "invalid_request_error", "Could not read the request.")
		return
	}
	var fields chatFields
	var typeErr *json.UnmarshalTypeError
	// A wrong field type skips only that field, so the fields that decoded are kept.
	if err := json.Unmarshal(body, &fields); err != nil && !errors.As(err, &typeErr) {
		// Let the engine return its own response to an unrecognized request.
		fields = chatFields{}
	}
	fields.recognized = profiles.Client.Sent(r.UserAgent())
	if h.EvidenceChain {
		// Before the paths divide, so that no path gives a returned note to the engine or the session store.
		body = editHistory(fields.Messages, body, removeNote)
	}
	id := "chatcmpl-" + rand.Text()
	w.Header().Set("X-Request-ID", id)
	ctx := r.Context()
	// A summary request without tools is the recovery after a context error. It opens a turn, so that its reply is recorded.
	if len(fields.Tools) == 0 && !h.Sessions.IsSummaryRequest(fields.Messages) {
		fields.passThrough = !h.compaction(fields.Messages)
		h.forward(ctx, w, id, &fields, body, nil)
		return
	}
	if len(fields.Tools) > 0 {
		h.record = newRequestRecord(id, fields.Messages, h.Sessions.ClientRows())
	}
	key := session.Identify(h.SessionHeader, r.Header, fields.Messages)
	request := openai.Request{Model: fields.Model, Messages: fields.Messages}
	wait := time.Now()
	if ctx.Err() != nil {
		h.endWithoutSession(id, key, wait, "client_gone")
		return
	}
	if h.slots != nil {
		slot, held := h.slots.take(key)
		fields.slot = slot
		fields.newSession = !held && !slices.ContainsFunc(fields.Messages, func(m openai.Message) bool { return m.Role == "assistant" })
	}
	if len(fields.Tools) > 0 && (h.FormChecks || h.LoopChecks) {
		h.serveChecked(ctx, w, id, key, request, &fields, body, wait)
		return
	}
	h.forwardSession(ctx, w, id, key, request, &fields, body, wait)
}

func (h ChatCompletions) forwardSession(ctx context.Context, w http.ResponseWriter, id string, key session.Key,
	request openai.Request, fields *chatFields, body []byte, wait time.Time) {
	turn, _ := h.Sessions.TryBeginRequest(key, request)
	if turn == nil && fields.Stream {
		switch h.readiness(ctx) {
		case http.StatusOK:
			stream := openai.Stream{ID: id, Model: fields.Model, Created: wait.Unix(), Options: fields.StreamOptions}
			stream.Observe = h.record.observe
			h.forwardQueued(ctx, w, stream, key, request, fields, body, wait)
			return
		case http.StatusNotFound, http.StatusMethodNotAllowed:
			// Engines without /health use the chat status before committing the response.
		default:
			if ctx.Err() != nil {
				h.endWithoutSession(id, key, wait, "client_gone")
				return
			}
			h.endWithoutSession(id, key, wait, "engine_unavailable")
			engineUnavailable(w)
			return
		}
	}
	if turn == nil {
		var err error
		turn, err = h.Sessions.BeginRequest(ctx, session.AgentTurn, key, request)
		if err != nil {
			h.endWithoutSession(id, key, wait, "client_gone")
			return
		}
	}
	defer turn.Close()
	defer h.endTurn(id, wait, turn) // Also after the abort of an incomplete reply.
	h.recordStage(id, "session_wait", wait, "acquired", nil)
	turn.RecordUserFacts()
	fields.carried, fields.turn = carriedMessages(turn), turn
	h.forward(ctx, w, id, fields, body, h.summaryReply(turn, request))
}

func (h ChatCompletions) forwardQueued(ctx context.Context, w http.ResponseWriter, stream openai.Stream,
	key session.Key, request openai.Request, fields *chatFields, body []byte, wait time.Time,
) {
	var turn *session.Turn
	// ForwardQueued joins the producer before the handler releases the session.
	defer func() {
		if turn != nil {
			turn.Close()
		}
	}()
	var started time.Time
	var summary *summaryReply
	err := stream.ForwardQueued(ctx, w, func(ctx context.Context) error {
		var err error
		turn, err = h.Sessions.BeginRequest(ctx, session.AgentTurn, key, request)
		if err == nil {
			started = time.Now()
			h.recordStage(stream.ID, "session_wait", wait, "acquired", nil)
			turn.RecordUserFacts()
			fields.carried, fields.turn = carriedMessages(turn), turn
			summary = h.summaryReply(turn, request)
		}
		return err
	}, func(ctx context.Context) (*http.Response, error) {
		sent, _ := h.engineBody(ctx, stream.ID, fields, body)
		resp, err := h.callEngine(ctx, h.firstBody(ctx, stream.ID, fields, sent))
		if err == nil {
			resp.Body = summary.copy(resp.Body)
		}
		return resp, err
	})
	if turn == nil {
		h.endWithoutSession(stream.ID, key, wait, "client_gone")
		return
	}
	summary.record(err)
	h.recordStage(stream.ID, "engine", started, streamOutcome(err), err)
	h.endTurn(stream.ID, wait, turn)
}

// endWithoutSession records a request that ended before it held its session. It saves the request as a turn
// of its own and does not wait for the session, so that the reply is not delayed.
func (h ChatCompletions) endWithoutSession(id string, key session.Key, wait time.Time, outcome string) {
	h.recordStage(id, "session_wait", wait, outcome, nil)
	h.record.setOutcome(outcome)
	h.record.saveWithoutSession(h.Sessions, key)
}

// summary is nil unless the request is a summary request of an agent turn.
func (h ChatCompletions) forward(ctx context.Context, w http.ResponseWriter, id string, fields *chatFields, body []byte,
	summary *summaryReply) {
	body, err := h.routeTitle(id, fields, body)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "server_error", "Could not prepare the title request.")
		return
	}
	body, _ = h.engineBody(ctx, id, fields, body) // A masking fault leaves the client body (Level 0).
	body = h.firstBody(ctx, id, fields, body)
	started := time.Now()
	outcome := "engine_unavailable"
	var streamErr error
	defer func() { h.recordStage(id, "engine", started, outcome, streamErr) }()
	resp, err := h.callEngine(ctx, body)
	if err != nil {
		if ctx.Err() != nil {
			outcome = "client_gone"
			return
		}
		engineUnavailable(w)
		return
	}
	outcome = "complete"
	var observe func(map[string]json.RawMessage)
	if fields.title && resp.StatusCode >= 200 && resp.StatusCode < 300 {
		observe = func(fields map[string]json.RawMessage) { h.recordTitleCache(id, fields["timings"]) }
	} else if h.record != nil {
		observe = h.record.observe
	}
	if fields.Stream && resp.StatusCode >= 200 && resp.StatusCode < 300 {
		stream := openai.Stream{ID: id, Model: fields.Model, Created: started.Unix(), Options: fields.StreamOptions}
		stream.Observe = observe
		streamErr = stream.Forward(ctx, w, summary.copy(resp.Body))
		summary.record(streamErr)
		outcome = streamOutcome(streamErr)
		return
	}
	// shortcut: a summary reply that is not streamed is not recorded, so its checkpoint carries nothing;
	// the client streams its summary requests. Record it here when a client sends one without a stream.
	defer func() { _ = resp.Body.Close() }()
	if resp.StatusCode >= 300 {
		outcome = "engine_rejected"
	}
	if err := copyComplete(w, resp, observe); err != nil {
		outcome = "engine_error"
		if ctx.Err() != nil {
			outcome = "client_gone"
		}
		panic(http.ErrAbortHandler) // End an incomplete reply after its headers have been sent.
	}
}

func (h ChatCompletions) recordStage(id, stage string, started time.Time, outcome string, err error) {
	duration := time.Since(started).Milliseconds()
	attrs := []any{"request_id", id, "stage", stage, "duration_ms", duration, "outcome", outcome}
	if err != nil {
		attrs = append(attrs, "error", err.Error())
	}
	h.Logger.Info("chat request", attrs...)
	h.emitStage(id, stage, started, outcome)
	if stage == "engine" {
		h.record.setOutcome(outcome)
	}
}

// emitStage sends a stage_end event to /events and adds it to the request record. The event holds no request text.
func (h ChatCompletions) emitStage(id, stage string, started time.Time, outcome string) {
	event := wire.NewEnvelope(wire.EvtStageEnd, stage, nil)
	event.DurationMS = time.Since(started).Milliseconds()
	event.Payload["record_type"] = "stage"
	event.Payload["outcome"] = outcome
	event.Payload["span"] = map[string]any{
		"id": id + "/" + stage, "parent_id": id,
		"started_at": float64(started.UnixNano()) / 1e9, "ended_at": event.Timestamp,
	}
	events.Emit(event)
	h.record.add(event)
}

// levelDown reports that an internal error of a mechanism moved the request one level down: from is the
// level that the request leaves. The cause names the mechanism. The error itself can hold request text,
// so it stays out of the log.
func (h ChatCompletions) levelDown(id, cause string, from int) {
	h.Logger.Warn("level_down", "request_id", id, "from", from, "to", from-1, "cause", cause)
	h.emitStage(id, "level", time.Now(), "level_down")
}

// endTurn saves the request record. When the session store could not be written, it reports store_off.
// It reports nothing for a store that is turned off.
func (h ChatCompletions) endTurn(id string, started time.Time, turn *session.Turn) {
	h.record.save(turn)
	if turn.Status == session.StoreOff && !h.Sessions.Disabled() {
		h.Logger.Warn("store_off", "request_id", id)
		h.emitStage(id, "session_store", started, session.StoreOff)
	}
}

var errEngineUnavailable = errors.New("engine unavailable")

func streamOutcome(err error) string {
	switch {
	case err == nil:
		return "complete"
	case errors.Is(err, context.Canceled), errors.Is(err, context.DeadlineExceeded), errors.Is(err, openai.ErrClientWrite):
		return "client_gone"
	case errors.Is(err, errEngineUnavailable):
		return "engine_unavailable"
	case errors.Is(err, openai.ErrEngineRejected):
		return "engine_rejected"
	default:
		return "engine_error"
	}
}

func (h ChatCompletions) readiness(ctx context.Context) int {
	ctx, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()
	resp, err := h.engineRequest(ctx, http.MethodGet, "/health", nil)
	if err != nil {
		return 0
	}
	_ = resp.Body.Close() // Only the status is needed for readiness.
	return resp.StatusCode
}

func (h ChatCompletions) callEngine(ctx context.Context, body []byte) (*http.Response, error) {
	if h.SaveEngineRequests {
		h.record.captureEngineRequest(body)
	}
	return h.enginePost(ctx, chatPath, body)
}

// enginePost sends body to the engine route path. A transport error or status 503 means that the engine is unavailable.
func (h ChatCompletions) enginePost(ctx context.Context, path string, body []byte) (*http.Response, error) {
	resp, err := h.engineRequest(ctx, http.MethodPost, path, bytes.NewReader(body))
	if err != nil {
		return nil, errEngineUnavailable
	}
	if resp.StatusCode == http.StatusServiceUnavailable {
		_ = resp.Body.Close()
		return nil, errEngineUnavailable
	}
	return resp, nil
}

func (h ChatCompletions) engineRequest(ctx context.Context, method, path string, body io.Reader) (*http.Response, error) {
	req, err := http.NewRequestWithContext(ctx, method, strings.TrimRight(h.EngineURL, "/")+path, body)
	if err != nil {
		return nil, err
	}
	if body != nil {
		req.Header.Set(headerContentType, contentTypeJSON)
	}
	req.Header.Set("Accept-Encoding", "identity")
	if h.EngineKey != "" {
		req.Header.Set("Authorization", "Bearer "+h.EngineKey)
	}

	// RoundTrip contacts only the configured engine, even if it replies with a redirect.
	transport := h.Transport
	if transport == nil {
		transport = http.DefaultTransport
	}
	return transport.RoundTrip(req)
}

func copyComplete(w http.ResponseWriter, resp *http.Response, observe func(map[string]json.RawMessage)) error {
	w.Header()[headerContentType] = resp.Header.Values(headerContentType)
	if encoding := resp.Header.Get("Content-Encoding"); encoding != "" {
		w.Header().Set("Content-Encoding", encoding)
	}
	w.WriteHeader(resp.StatusCode)
	if observe != nil {
		return copyObserved(w, resp.Body, observe)
	}
	_, err := io.Copy(w, resp.Body)
	return err
}

func engineUnavailable(w http.ResponseWriter) {
	writeError(w, http.StatusBadGateway, "server_error", "The engine is unavailable.")
}

func writeError(w http.ResponseWriter, status int, kind, message string) {
	w.Header().Set(headerContentType, contentTypeJSON)
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(openai.ErrorResponse{Error: openai.ErrorDetail{Type: kind, Message: message}})
}
