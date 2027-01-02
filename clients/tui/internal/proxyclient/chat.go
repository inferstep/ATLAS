// Package proxyclient is the TUI's client for the ATLAS 4.0 endpoint. It uses
// three routes, each with the client key of the endpoint:
//
//	/events              — typed Envelope stream (streamEvents, below)
//	/v1/models           — the model that the demo names (FirstModelID)
//	/v1/chat/completions — the one streamed request of the demo (SendRawChat)
package proxyclient

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"strings"
	"time"

	"github.com/itigges22/atlas-tui/internal/debuglog"
)

// The proxy's HTTP API: a request body is JSON, the chat and event streams are
// server-sent events, and a stream ends with a [DONE] data line.
const (
	headerContentType = "Content-Type"
	jsonType          = "application/json"
	eventStreamType   = "text/event-stream"
	streamDone        = "[DONE]"
)

// ChatEvent is one step of the demo's request that SendRawChat reports: the
// start, the first token, each token, the end and the whole reply.
type ChatEvent struct {
	Type string          `json:"type"`
	Data json.RawMessage `json:"data"`
}

type rawChatRequest struct {
	Model              string              `json:"model"`
	Messages           []map[string]string `json:"messages"`
	Temperature        float64             `json:"temperature"`
	MaxTokens          int                 `json:"max_tokens"`
	Stream             bool                `json:"stream"`
	StreamOptions      map[string]bool     `json:"stream_options"`
	ChatTemplateKwargs map[string]bool     `json:"chat_template_kwargs"`
}

// newRawChatRequest builds the streamed /v1/chat/completions request that
// sends message to the model, with the proxy's credential on it.
func newRawChatRequest(ctx context.Context, proxyURL, modelID, message string) (*http.Request, error) {
	body, err := json.Marshal(rawChatRequest{
		Model:              modelID,
		Messages:           []map[string]string{{"role": "user", "content": message}},
		Temperature:        0.3,
		MaxTokens:          8192,
		Stream:             true,
		StreamOptions:      map[string]bool{"include_usage": true},
		ChatTemplateKwargs: map[string]bool{"enable_thinking": false},
	})
	if err != nil {
		return nil, fmt.Errorf("encode raw request: %w", err)
	}

	req, err := http.NewRequestWithContext(ctx, http.MethodPost,
		strings.TrimRight(proxyURL, "/")+"/v1/chat/completions", bytes.NewReader(body))
	if err != nil {
		return nil, fmt.Errorf("build raw request: %w", err)
	}
	req.Header.Set(headerContentType, jsonType)
	req.Header.Set("Accept", eventStreamType)
	SetKey(req)
	return req, nil
}

// SendRawChat makes one streamed OpenAI-compatible model request.
func SendRawChat(ctx context.Context, proxyURL, modelID, message string,
	out chan<- ChatEvent) error {
	if strings.TrimSpace(modelID) == "" {
		modelID = "local-model"
	}
	promptTokens := len(message) / 4
	out <- makeChatEvent("llm_call_start", map[string]int{"prompt_tokens": promptTokens})

	req, err := newRawChatRequest(ctx, proxyURL, modelID, message)
	if err != nil {
		return err
	}

	started := time.Now()
	resp, err := (&http.Client{Transport: &http.Transport{
		ResponseHeaderTimeout: 60 * time.Second,
	}}).Do(req)
	if err != nil {
		return fmt.Errorf("raw model request: %w", err)
	}
	defer func() { _ = resp.Body.Close() }()
	if resp.StatusCode != http.StatusOK {
		responseBody, _ := io.ReadAll(io.LimitReader(resp.Body, 4096))
		return fmt.Errorf("raw model returned %d: %s", resp.StatusCode,
			strings.TrimSpace(string(responseBody)))
	}

	var content strings.Builder
	var reasoning strings.Builder
	totalTokens, completionTokens, err := relayRawChatStream(resp, started, &content, &reasoning, out)
	if err != nil {
		return err
	}
	if content.Len() == 0 && reasoning.Len() > 0 {
		content.WriteString(reasoning.String())
	}
	if completionTokens == 0 {
		completionTokens = len(content.String()) / 4
	}
	if totalTokens == 0 {
		totalTokens = promptTokens + completionTokens
	}
	out <- makeChatEvent("llm_call_end", map[string]interface{}{
		"tokens":       totalTokens,
		"total_tokens": totalTokens,
		"chars":        content.Len(),
		"ms":           time.Since(started).Milliseconds(),
	})
	if content.Len() > 0 {
		out <- makeChatEvent("text", map[string]string{"content": content.String()})
	}
	return nil
}

// relayRawChatStream reads the model's stream from resp until [DONE]. It sends
// each reasoning and reply token to out as it arrives and adds it to reasoning
// or content. An error frame ends the stream too, and the function returns the
// message of that frame as the error. It returns the total and completion token
// counts the server reported, or zeros when it reported none.
func relayRawChatStream(resp *http.Response, started time.Time, content, reasoning *strings.Builder,
	out chan<- ChatEvent) (int, int, error) {
	firstToken := true
	totalTokens := 0
	completionTokens := 0
	scanner := bufio.NewScanner(resp.Body)
	scanner.Buffer(make([]byte, 64*1024), 1024*1024)
	for scanner.Scan() {
		line := strings.TrimSpace(scanner.Text())
		if line == "" || !strings.HasPrefix(line, "data:") {
			continue
		}
		payload := strings.TrimSpace(strings.TrimPrefix(line, "data:"))
		if payload == streamDone {
			break
		}
		var chunk struct {
			Choices []struct {
				Delta rawChatDelta `json:"delta"`
			} `json:"choices"`
			Usage struct {
				CompletionTokens int `json:"completion_tokens"`
				TotalTokens      int `json:"total_tokens"`
			} `json:"usage"`
			// The endpoint ends a failed stream with an error frame and no [DONE].
			Error *struct {
				Message string `json:"message"`
			} `json:"error"`
		}
		if json.Unmarshal([]byte(payload), &chunk) != nil {
			continue
		}
		if chunk.Error != nil {
			return 0, 0, errors.New(chunk.Error.Message)
		}
		if chunk.Usage.TotalTokens > 0 {
			totalTokens = chunk.Usage.TotalTokens
			completionTokens = chunk.Usage.CompletionTokens
		}
		if len(chunk.Choices) == 0 {
			continue
		}
		delta := chunk.Choices[0].Delta
		firstToken = relayRawChatDelta(delta, firstToken, started, content, reasoning, out)
	}
	if err := scanner.Err(); err != nil {
		return 0, 0, fmt.Errorf("read raw model stream: %w", err)
	}
	return totalTokens, completionTokens, nil
}

// rawChatDelta is the new text that one chunk of the model's stream carries.
type rawChatDelta struct {
	Content          string `json:"content"`
	ReasoningContent string `json:"reasoning_content"`
}

// relayRawChatDelta sends the reasoning and reply text of one delta to out and
// adds it to reasoning and content. The first delta with text also sends
// llm_first_token. It returns firstToken, which is false from that delta on.
func relayRawChatDelta(delta rawChatDelta, firstToken bool, started time.Time,
	content, reasoning *strings.Builder, out chan<- ChatEvent) bool {
	if firstToken && (delta.Content != "" || delta.ReasoningContent != "") {
		firstToken = false
		out <- makeChatEvent("llm_first_token", map[string]int64{
			"prompt_ms": time.Since(started).Milliseconds(),
		})
	}
	if delta.ReasoningContent != "" {
		reasoning.WriteString(delta.ReasoningContent)
		out <- makeChatEvent("reasoning_token", map[string]string{"text": delta.ReasoningContent})
	}
	if delta.Content != "" {
		content.WriteString(delta.Content)
		out <- makeChatEvent("llm_token", map[string]string{"text": delta.Content})
	}
	return firstToken
}

func makeChatEvent(eventType string, payload interface{}) ChatEvent {
	data, _ := json.Marshal(payload)
	return ChatEvent{Type: eventType, Data: data}
}

// sseData is the data of one SSE line, and whether it is a data: line with
// data. A blank line is a frame boundary and a line starting with ':' is a
// comment; other lines, such as named `event:` lines, are not data either.
func sseData(line string) (string, bool) {
	if line == "" || strings.HasPrefix(line, ":") {
		return "", false
	}
	if !strings.HasPrefix(line, "data:") {
		return "", false
	}
	data := strings.TrimSpace(strings.TrimPrefix(line, "data:"))
	return data, data != ""
}

// FirstModelID returns the id of the first model that /v1/models lists, or ""
// when the endpoint gives none. The demo shows it only as a label.
func FirstModelID(proxyURL string) string {
	req, err := http.NewRequest(http.MethodGet, strings.TrimRight(proxyURL, "/")+"/v1/models", nil)
	if err != nil {
		return ""
	}
	SetKey(req)
	resp, err := (&http.Client{Timeout: 3 * time.Second}).Do(req)
	if err != nil {
		return ""
	}
	defer func() { _ = resp.Body.Close() }()
	if resp.StatusCode != http.StatusOK {
		return ""
	}
	var payload struct {
		Data []struct {
			ID string `json:"id"`
		} `json:"data"`
	}
	if json.NewDecoder(resp.Body).Decode(&payload) != nil || len(payload.Data) == 0 {
		return ""
	}
	return strings.TrimSpace(payload.Data[0].ID)
}

// SetKey puts the client key of the endpoint on a request. The key is the
// value of ATLAS_API_KEY, which `atlas key` prints; main stops when it is empty.
func SetKey(req *http.Request) {
	req.Header.Set("Authorization", "Bearer "+os.Getenv("ATLAS_API_KEY")) //nolint:forbidigo // The client key, which docs/reference/CLI.md lists. main stops when it is empty, so it needs no default.
}

// PC-062: SSE event consumer for the TUI.
//
// Mirrors the Envelope struct in services/proxy/internal/wire/events.go and the Python
// dataclass in atlas/events.py. The schema contract is documented
// in docs/reference/API.md — any change here MUST be made in lockstep
// across all three implementations.
//
// The TUI receives Envelope events on a channel and feeds them into
// the Bubbletea model via tea.Cmd / tea.Msg. The connection is
// resumable: if /events drops, we reconnect with exponential backoff.

// Envelope is the wire-format event. Field tags MUST match
// atlas/events.py and services/proxy/internal/wire/events.go exactly.
type Envelope struct {
	EventID    string                 `json:"event_id"`
	Timestamp  float64                `json:"timestamp"`
	Type       string                 `json:"type"`
	Stage      string                 `json:"stage"`
	Payload    map[string]interface{} `json:"payload"`
	DurationMS int64                  `json:"duration_ms,omitempty"`
}

// Legal types — mirror atlas.events.EVENT_TYPES.
const (
	EvtStageStart = "stage_start"
	EvtStageEnd   = "stage_end"
	EvtToolCall   = "tool_call"
	EvtToolResult = "tool_result"
	EvtMetric     = "metric"
	EvtError      = "error"
	EvtDone       = "done"
)

// StageSucceeded tells whether a stage_end event reports a successful stage.
// The 4.0 endpoint marks its records with record_type and reports an outcome
// with no success flag; of its stage and request outcomes, only acquired and
// complete are successful. An older event has no record_type and reports the
// boolean success. Anything else, such as a record type this client does not
// know, reads as unsuccessful.
func (e Envelope) StageSucceeded() bool {
	recordType, isRecord := e.Payload["record_type"]
	if !isRecord {
		success, _ := e.Payload["success"].(bool)
		return success
	}
	if recordType != "stage" && recordType != "request" {
		return false
	}
	outcome, _ := e.Payload["outcome"].(string)
	return outcome == "acquired" || outcome == "complete"
}

// streamEvents connects to the /events SSE endpoint and pushes parsed
// envelopes onto out. It sends "connected" to status when the endpoint
// accepts the stream. Returns when ctx is cancelled or the connection
// dies unrecoverably. The TUI's reconnect loop wraps this.
func streamEvents(ctx context.Context, eventsURL string, out chan<- Envelope, status chan<- string) error {
	req, err := http.NewRequestWithContext(ctx, "GET", eventsURL, nil)
	if err != nil {
		return fmt.Errorf("build request: %w", err)
	}
	req.Header.Set("Accept", eventStreamType)
	SetKey(req)

	client := &http.Client{
		// No timeout on the response body — SSE streams indefinitely.
		// Connect timeout is the only meaningful deadline.
		Transport: &http.Transport{
			ResponseHeaderTimeout: 5 * time.Second,
		},
	}
	resp, err := client.Do(req)
	if err != nil {
		return fmt.Errorf("connect: %w", err)
	}
	defer func() { _ = resp.Body.Close() }()
	if resp.StatusCode == http.StatusUnauthorized {
		return fmt.Errorf("the endpoint refused the key in ATLAS_API_KEY")
	}
	if resp.StatusCode != http.StatusOK {
		return fmt.Errorf("unexpected status %d", resp.StatusCode)
	}
	select {
	case status <- "connected":
	case <-ctx.Done():
	}

	return parseSSE(ctx, resp.Body, out)
}

// parseSSE reads SSE frames from r and pushes parsed envelopes onto out.
// Skips comment lines (`: connected`, `: heartbeat`) and anything that
// is not a `data:` line — see docs/reference/API.md "SSE control frames".
func parseSSE(ctx context.Context, r io.Reader, out chan<- Envelope) error {
	scanner := bufio.NewScanner(r)
	// SSE frames can contain large JSON blobs. The default 64KB buffer
	// is too small for tool_result payloads with embedded file diffs.
	scanner.Buffer(make([]byte, 0, 64*1024), 1*1024*1024)

	for scanner.Scan() {
		select {
		case <-ctx.Done():
			return ctx.Err()
		default:
		}

		data, ok := sseData(scanner.Text())
		if !ok || data == streamDone {
			continue
		}

		var ev Envelope
		if err := json.Unmarshal([]byte(data), &ev); err != nil {
			// Malformed envelope — skip rather than killing the stream.
			// Could be the legacy `{stage, detail}` shape from v3-service
			// emitting in dual-mode without our opt-in header. We just
			// don't render those.
			continue
		}
		if ev.Type == "" || ev.EventID == "" {
			continue // legacy or unrecognized
		}

		select {
		case out <- ev:
		case <-ctx.Done():
			return ctx.Err()
		}
	}
	return scanner.Err()
}

// StreamEventsWithReconnect wraps streamEvents with exponential backoff
// reconnection. Useful when the proxy restarts mid-session — TUI keeps
// running rather than dying on the first dropped connection. It sends the
// state of the stream to status: "connected", or why the stream stopped.
func StreamEventsWithReconnect(ctx context.Context, eventsURL string, out chan<- Envelope, status chan<- string) {
	const initialBackoff = 500 * time.Millisecond
	backoff := initialBackoff
	maxBackoff := 30 * time.Second
	for {
		connectedAt := time.Now()
		err := streamEvents(ctx, eventsURL, out, status)
		if ctx.Err() != nil {
			return // user quit / TUI shutdown
		}
		// A connection that survived a while was healthy — start the
		// backoff ladder over instead of carrying an escalated delay
		// from failures that happened long ago (e.g. proxy restarts
		// hours apart would otherwise each cost the max 30s).
		if time.Since(connectedAt) > time.Minute {
			backoff = initialBackoff
		}
		select {
		case status <- fmt.Sprintf("%v; next try in %s", err, backoff):
		case <-ctx.Done():
			return
		}
		// Connection died; back off and retry.
		debuglog.Log("conn", "events_disconnected", map[string]interface{}{
			"err": fmt.Sprintf("%v", err), "backoff_ms": backoff.Milliseconds(),
		})
		select {
		case <-time.After(backoff):
		case <-ctx.Done():
			return
		}
		backoff *= 2
		if backoff > maxBackoff {
			backoff = maxBackoff
		}
	}
}
