package endpoint

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"time"

	"github.com/itigges22/atlas-proxy/internal/events"
	"github.com/itigges22/atlas-proxy/internal/session"
)

// The routes beside the chat route, from the public interface of ADR 0022.

// keyed lets a request through to next only when it carries the client key.
func (h ChatCompletions) keyed(next http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if !h.authorized(r) {
			w.Header().Set("WWW-Authenticate", "Bearer")
			writeError(w, http.StatusUnauthorized, "authentication_error", "The API key is missing or wrong. Run `atlas key` to see the key.")
			return
		}
		next(w, r)
	}
}

// models gives the model of the engine and the context window of one engine slot.
// Why this window: docs/reports/4.0/client-compaction.md, section "Result: the context limit to name".
func (h ChatCompletions) models(w http.ResponseWriter, r *http.Request) {
	var list struct {
		Data []struct {
			ID string `json:"id"`
		} `json:"data"`
	}
	slotTokens, err := h.slotTokens(r.Context())
	if err != nil || h.engineGet(r.Context(), "/v1/models", &list) != nil || len(list.Data) == 0 || list.Data[0].ID == "" {
		if r.Context().Err() != nil {
			return // The client left, so the engine is not the cause.
		}
		engineUnavailable(w)
		return
	}
	w.Header().Set(headerContentType, contentTypeJSON)
	_ = json.NewEncoder(w).Encode(map[string]any{
		"object": "list",
		"data": []map[string]any{{
			"id": list.Data[0].ID, "object": "model", "owned_by": "atlas",
			"meta": map[string]int{"n_ctx": slotTokens},
		}},
	})
}

// slotTokens reads the prompt and output tokens of one engine slot from the engine.
// It keeps no cache: an engine can start again with another slot size.
func (h ChatCompletions) slotTokens(ctx context.Context) (int, error) {
	var props struct {
		Settings struct {
			NCtx int `json:"n_ctx"`
		} `json:"default_generation_settings"`
	}
	if err := h.engineGet(ctx, "/props", &props); err != nil {
		return 0, err
	}
	if props.Settings.NCtx <= 0 {
		return 0, errors.New("engine /props: no slot size")
	}
	return props.Settings.NCtx, nil
}

// engineGet decodes the JSON reply of the engine to GET path. A status other than 200 is an error.
// As for enginePost, a transport error or status 503 means that the engine is unavailable.
func (h ChatCompletions) engineGet(ctx context.Context, path string, reply any) error {
	ctx, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()
	resp, err := h.engineRequest(ctx, http.MethodGet, path, nil)
	if err != nil {
		return errEngineUnavailable
	}
	defer func() { _ = resp.Body.Close() }()
	if resp.StatusCode == http.StatusServiceUnavailable {
		return errEngineUnavailable
	}
	if resp.StatusCode != http.StatusOK {
		return fmt.Errorf("engine %s: %s", path, resp.Status)
	}
	return json.NewDecoder(io.LimitReader(resp.Body, 1<<20)).Decode(reply)
}

func serveEvents(w http.ResponseWriter, r *http.Request) {
	if !events.Serve(w, r) {
		writeError(w, http.StatusInternalServerError, "server_error", "The connection cannot carry an event stream.")
	}
}

// health answers 200 while the process runs, also with the session store off: the endpoint serves without it.
// The body gives the state of the session store from memory (ok, disabled or store_off), and no path or request text.
func (h ChatCompletions) health(w http.ResponseWriter, _ *http.Request) {
	reply := map[string]string{"status": "ok", "session_store": "ok"}
	switch {
	case h.Sessions.Disabled(): // A choice of the user, not a failure.
		reply["session_store"] = "disabled"
	case h.Sessions.Status() == session.StoreOff:
		reply = map[string]string{"status": "degraded", "session_store": session.StoreOff}
	}
	w.Header().Set(headerContentType, contentTypeJSON)
	_ = json.NewEncoder(w).Encode(reply)
}

// ready answers 200 only when the engine answers its own health check with 200.
func (h ChatCompletions) ready(w http.ResponseWriter, r *http.Request) {
	if h.readiness(r.Context()) != http.StatusOK {
		w.WriteHeader(http.StatusServiceUnavailable)
		return
	}
	w.WriteHeader(http.StatusOK)
}
