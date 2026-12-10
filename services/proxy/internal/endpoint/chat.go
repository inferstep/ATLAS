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

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

const chatPath = "/v1/chat/completions"

type ChatCompletions struct {
	ClientKey     func() string // Returns the current client key, or an empty string if unavailable.
	EngineURL     string        // Base URL of the engine.
	EngineKey     string
	Transport     http.RoundTripper // nil uses http.DefaultTransport.
	Sessions      *session.Store    // Shared by all agent turns on this route.
	Logger        *slog.Logger      // nil uses the default request log.
	SessionHeader string            // The client profile can name one header for session identity.
}

func (h ChatCompletions) Register(mux *http.ServeMux) {
	if h.Sessions == nil {
		h.Sessions = session.NewStore(session.Options{})
	}
	if h.Logger == nil {
		h.Logger = slog.Default()
	}
	mux.HandleFunc("POST "+chatPath, h.serve)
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
	if len(fields.Tools) > 0 {
		key := session.Identify(h.SessionHeader, r.Header, fields.Messages)
		wait := time.Now()
		request := openai.Request{Model: fields.Model, Messages: fields.Messages}
		turn, err := h.Sessions.BeginRequest(r.Context(), session.AgentTurn, key, request)
		if err != nil {
			h.recordStage(id, "session_wait", wait, "client_gone")
			return
		}
		defer turn.Close()
		h.recordStage(id, "session_wait", wait, "acquired")
	}
	h.forward(r.Context(), w, id, &fields, body)
}

func (h ChatCompletions) forward(ctx context.Context, w http.ResponseWriter, id string, fields *chatFields, body []byte) {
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
	if resp.StatusCode == http.StatusServiceUnavailable {
		_ = resp.Body.Close()
		engineUnavailable(w)
		return
	}
	outcome = "complete"
	if fields.Stream && resp.StatusCode >= 200 && resp.StatusCode < 300 {
		stream := openai.Stream{ID: id, Model: fields.Model, Created: started.Unix(), Options: fields.StreamOptions}
		err := stream.Forward(ctx, w, resp.Body)
		switch {
		case errors.Is(err, context.Canceled), errors.Is(err, openai.ErrClientWrite):
			outcome = "client_gone"
		case err != nil:
			outcome = "engine_error"
		}
		return
	}
	defer func() { _ = resp.Body.Close() }()
	if resp.StatusCode >= 300 {
		outcome = "engine_rejected"
	}
	if err := copyComplete(w, resp); err != nil {
		outcome = "engine_error"
		if ctx.Err() != nil {
			outcome = "client_gone"
		}
		panic(http.ErrAbortHandler) // End an incomplete reply after its headers have been sent.
	}
}

func (h ChatCompletions) recordStage(id, stage string, started time.Time, outcome string) {
	h.Logger.Info("chat request", "request_id", id, "stage", stage, "duration_ms", time.Since(started).Milliseconds(), "outcome", outcome)
}

func (h ChatCompletions) callEngine(ctx context.Context, body []byte) (*http.Response, error) {
	engineURL := strings.TrimRight(h.EngineURL, "/") + chatPath
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, engineURL, bytes.NewReader(body))
	if err != nil {
		return nil, err
	}
	req.Header.Set("Content-Type", "application/json")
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

func copyComplete(w http.ResponseWriter, resp *http.Response) error {
	w.Header()["Content-Type"] = resp.Header.Values("Content-Type")
	if encoding := resp.Header.Get("Content-Encoding"); encoding != "" {
		w.Header().Set("Content-Encoding", encoding)
	}
	w.WriteHeader(resp.StatusCode)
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
