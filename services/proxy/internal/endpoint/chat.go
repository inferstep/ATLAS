// Package endpoint serves the Chat Completions API.
package endpoint

import (
	"crypto/subtle"
	"encoding/json"
	"io"
	"net/http"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

const chatPath = "/v1/chat/completions"

type ChatCompletions struct {
	ClientKey func() string // Returns the current client key, or an empty string if unavailable.
	EngineURL string        // Base URL of the engine.
	EngineKey string
	Transport http.RoundTripper // nil uses http.DefaultTransport.
}

func (h ChatCompletions) Register(mux *http.ServeMux) {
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

func (h ChatCompletions) serve(w http.ResponseWriter, r *http.Request) {
	if !h.authorized(r) {
		w.Header().Set("WWW-Authenticate", "Bearer")
		writeError(w, http.StatusUnauthorized, "authentication_error", "The API key is missing or wrong. Run `atlas key` to see the key.")
		return
	}

	engineURL := strings.TrimRight(h.EngineURL, "/") + chatPath
	req, err := http.NewRequestWithContext(r.Context(), http.MethodPost, engineURL, r.Body)
	if err != nil {
		engineUnavailable(w)
		return
	}
	// Finish the inbound read before returning, even if the engine replies early.
	defer func() { _ = req.Body.Close() }()
	req.ContentLength = r.ContentLength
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
	resp, err := transport.RoundTrip(req)
	if err != nil {
		engineUnavailable(w)
		return
	}
	defer func() { _ = resp.Body.Close() }()
	if resp.StatusCode == http.StatusServiceUnavailable {
		engineUnavailable(w)
		return
	}

	w.Header()["Content-Type"] = resp.Header.Values("Content-Type")
	if encoding := resp.Header.Get("Content-Encoding"); encoding != "" {
		w.Header().Set("Content-Encoding", encoding)
	}
	w.WriteHeader(resp.StatusCode)
	if _, err := io.Copy(w, resp.Body); err != nil {
		panic(http.ErrAbortHandler) // End an incomplete reply after its headers have been sent.
	}
}

func engineUnavailable(w http.ResponseWriter) {
	writeError(w, http.StatusBadGateway, "server_error", "The engine is unavailable.")
}

func writeError(w http.ResponseWriter, status int, kind, message string) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(openai.ErrorResponse{Error: openai.ErrorDetail{Type: kind, Message: message}})
}
