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
	"strings"
	"time"

	"github.com/itigges22/atlas-proxy/internal/events"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/internal/wire"
)

const chatPath = "/v1/chat/completions"

type ChatCompletions struct {
	ClientKey         func() string // Returns the current client key, or an empty string if unavailable.
	EngineURL         string        // Base URL of the engine.
	EngineKey         string
	Transport         http.RoundTripper // nil uses http.DefaultTransport.
	Sessions          *session.Store    // Shared by all agent turns on this route.
	Logger            *slog.Logger      // nil uses the default request log.
	FormChecks        bool              // Enable tool form checks and up to two private repairs.
	LoopChecks        bool              // Stop repeated output and repeated tool calls, and repair them on the same path.
	SessionHeader     string            // The client profile can name one header for session identity.
	TitleSystemPrompt string            // Exact title prompt from the active profile. Empty disables the rule.
	EngineSlots       int               // Configured engine slot count. Defaults to one.
	// Masking replaces old tool result bodies in agent turns and compaction calls (Level 1).
	// The form and loop checks do not mask yet.
	Masking           bool
	ContextTokens     int      // Prompt and output tokens of one engine slot. Zero turns off the overflow rule of masking.
	OutputTokens      int      // Output allowance that masking reserves when a request names no limit.
	CompactionPrompts []string // Starts of the summary instructions from the active profile.
}

func (h ChatCompletions) Register(mux *http.ServeMux) {
	if h.Sessions == nil {
		h.Sessions = session.NewStore(session.Options{})
	}
	if h.Logger == nil {
		h.Logger = slog.Default()
	}
	mux.HandleFunc("POST "+chatPath, h.serve)
	version := events.FormatVersion()
	mux.HandleFunc("GET /version", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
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
}

func (h ChatCompletions) serve(w http.ResponseWriter, r *http.Request) {
	if !h.authorized(r) {
		w.Header().Set("WWW-Authenticate", "Bearer")
		writeError(w, http.StatusUnauthorized, "authentication_error", "The API key is missing or wrong. Run `atlas key` to see the key.")
		return
	}

	body, err := io.ReadAll(r.Body)
	if err != nil {
		writeError(w, http.StatusBadRequest, "invalid_request_error", "Could not read the request.")
		return
	}
	var fields chatFields
	if err := json.Unmarshal(body, &fields); err != nil {
		// Let the engine return its own response to an unrecognized request.
		fields = chatFields{}
	}
	id := "chatcmpl-" + rand.Text()
	w.Header().Set("X-Request-ID", id)
	ctx := r.Context()
	if len(fields.Tools) == 0 {
		h.forward(ctx, w, id, &fields, body)
		return
	}
	key := session.Identify(h.SessionHeader, r.Header, fields.Messages)
	request := openai.Request{Model: fields.Model, Messages: fields.Messages}
	wait := time.Now()
	if ctx.Err() != nil {
		h.recordStage(id, "session_wait", wait, "client_gone")
		return
	}
	if h.FormChecks || h.LoopChecks {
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
			h.forwardQueued(ctx, w, stream, key, request, fields, body, wait)
			return
		case http.StatusNotFound, http.StatusMethodNotAllowed:
			// Engines without /health use the chat status before committing the response.
		default:
			if ctx.Err() != nil {
				h.recordStage(id, "session_wait", wait, "client_gone")
				return
			}
			h.recordStage(id, "session_wait", wait, "engine_unavailable")
			engineUnavailable(w)
			return
		}
	}
	if turn == nil {
		var err error
		turn, err = h.Sessions.BeginRequest(ctx, session.AgentTurn, key, request)
		if err != nil {
			h.recordStage(id, "session_wait", wait, "client_gone")
			return
		}
	}
	defer turn.Close()
	h.recordStage(id, "session_wait", wait, "acquired")
	h.forward(ctx, w, id, fields, body)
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
	err := stream.ForwardQueued(ctx, w, func(ctx context.Context) error {
		var err error
		turn, err = h.Sessions.BeginRequest(ctx, session.AgentTurn, key, request)
		if err == nil {
			started = time.Now()
			h.recordStage(stream.ID, "session_wait", wait, "acquired")
		}
		return err
	}, func(ctx context.Context) (*http.Response, error) {
		return h.callEngine(ctx, h.engineBody(ctx, stream.ID, fields, body))
	})
	if turn == nil {
		h.recordStage(stream.ID, "session_wait", wait, "client_gone")
		return
	}
	h.recordStage(stream.ID, "engine", started, streamOutcome(err))
}

func (h ChatCompletions) forward(ctx context.Context, w http.ResponseWriter, id string, fields *chatFields, body []byte) {
	body, err := h.routeTitle(id, fields, body)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "server_error", "Could not prepare the title request.")
		return
	}
	body = h.engineBody(ctx, id, fields, body)
	started := time.Now()
	outcome := "engine_unavailable"
	defer func() { h.recordStage(id, "engine", started, outcome) }()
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
	var recordTimings func(json.RawMessage)
	if fields.title && resp.StatusCode >= 200 && resp.StatusCode < 300 {
		recordTimings = func(raw json.RawMessage) { h.recordTitleCache(id, raw) }
	}
	if fields.Stream && resp.StatusCode >= 200 && resp.StatusCode < 300 {
		stream := openai.Stream{ID: id, Model: fields.Model, Created: started.Unix(), Options: fields.StreamOptions}
		stream.RecordTimings = recordTimings
		outcome = streamOutcome(stream.Forward(ctx, w, resp.Body))
		return
	}
	defer func() { _ = resp.Body.Close() }()
	if resp.StatusCode >= 300 {
		outcome = "engine_rejected"
	}
	if err := copyComplete(w, resp, recordTimings); err != nil {
		outcome = "engine_error"
		if ctx.Err() != nil {
			outcome = "client_gone"
		}
		panic(http.ErrAbortHandler) // End an incomplete reply after its headers have been sent.
	}
}

func (h ChatCompletions) recordStage(id, stage string, started time.Time, outcome string) {
	duration := time.Since(started).Milliseconds()
	h.Logger.Info("chat request", "request_id", id, "stage", stage, "duration_ms", duration, "outcome", outcome)
	event := wire.NewEnvelope(wire.EvtStageEnd, stage, nil)
	event.DurationMS = duration
	event.Payload["record_type"] = "stage"
	event.Payload["outcome"] = outcome
	event.Payload["span"] = map[string]any{
		"id": id + "/" + stage, "parent_id": id,
		"started_at": float64(started.UnixNano()) / 1e9, "ended_at": event.Timestamp,
	}
	events.Emit(event)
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
	resp, err := h.engineRequest(ctx, http.MethodPost, chatPath, bytes.NewReader(body))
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
		req.Header.Set("Content-Type", "application/json")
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

func copyComplete(w http.ResponseWriter, resp *http.Response, recordTimings func(json.RawMessage)) error {
	w.Header()["Content-Type"] = resp.Header.Values("Content-Type")
	if encoding := resp.Header.Get("Content-Encoding"); encoding != "" {
		w.Header().Set("Content-Encoding", encoding)
	}
	w.WriteHeader(resp.StatusCode)
	if recordTimings != nil {
		return copyTitleReply(w, resp.Body, recordTimings)
	}
	_, err := io.Copy(w, resp.Body)
	return err
}

func engineUnavailable(w http.ResponseWriter) {
	writeError(w, http.StatusBadGateway, "server_error", "The engine is unavailable.")
}

func writeError(w http.ResponseWriter, status int, kind, message string) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(openai.ErrorResponse{Error: openai.ErrorDetail{Type: kind, Message: message}})
}
