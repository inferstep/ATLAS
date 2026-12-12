package endpoint

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"time"

	"github.com/itigges22/atlas-proxy/internal/events"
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
	var props struct {
		Settings struct {
			NCtx int `json:"n_ctx"`
		} `json:"default_generation_settings"`
	}
	if h.engineGet(r.Context(), "/v1/models", &list) != nil || len(list.Data) == 0 || list.Data[0].ID == "" ||
		h.engineGet(r.Context(), "/props", &props) != nil || props.Settings.NCtx <= 0 {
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
			"meta": map[string]int{"n_ctx": props.Settings.NCtx},
		}},
	})
}

// engineGet decodes the JSON reply of the engine to GET path. A status other than 200 is an error.
func (h ChatCompletions) engineGet(ctx context.Context, path string, reply any) error {
	ctx, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()
	resp, err := h.engineRequest(ctx, http.MethodGet, path, nil)
	if err != nil {
		return err
	}
	defer func() { _ = resp.Body.Close() }()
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

// health answers while the process runs.
func health(w http.ResponseWriter, _ *http.Request) {
	w.WriteHeader(http.StatusOK)
}

// ready answers 200 only when the engine answers its own health check with 200.
func (h ChatCompletions) ready(w http.ResponseWriter, r *http.Request) {
	if h.readiness(r.Context()) != http.StatusOK {
		w.WriteHeader(http.StatusServiceUnavailable)
		return
	}
	w.WriteHeader(http.StatusOK)
}
