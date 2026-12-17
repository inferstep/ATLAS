package endpoint

import (
	"bytes"
	"encoding/json"
	"io"
	"strconv"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

func matchesTitle(messages []openai.Message, prompt string) bool {
	if prompt == "" || len(messages) == 0 || messages[0].Role != "system" {
		return false
	}
	var system string
	if json.Unmarshal(messages[0].Content, &system) != nil || system != prompt {
		return false
	}
	for _, message := range messages[1:] {
		if message.Role == "system" || message.Role == "developer" {
			return false
		}
	}
	return true
}

func (h ChatCompletions) recordTitleCache(id string, raw json.RawMessage) {
	var timings struct {
		Cached *int `json:"cache_n"`
	}
	if raw != nil && json.Unmarshal(raw, &timings) == nil && timings.Cached != nil && *timings.Cached >= 0 {
		h.Logger.Info("chat request", "request_id", id, "stage", "title_cache", "cache_n", *timings.Cached)
	}
}

// copyObserved forwards a complete reply and gives its top-level fields to observe.
// It keeps the whole reply, as the checked path does, so that a large reply keeps its finish reason and usage.
func copyObserved(w io.Writer, body io.Reader, observe func(map[string]json.RawMessage)) error {
	var reply bytes.Buffer
	if _, err := io.Copy(io.MultiWriter(w, &reply), body); err != nil {
		return err
	}
	var fields map[string]json.RawMessage
	if json.Unmarshal(reply.Bytes(), &fields) == nil {
		observe(fields)
	}
	return nil
}

// agentSlot asks the engine for the slot of the request, for an engine call of an agent turn or of a summary request.
// With SessionSlots it is the slot of the session, and slot 0 without it.
// A request that names a slot keeps it. All other requests keep their bytes.
func (h ChatCompletions) agentSlot(request *chatFields, body []byte) []byte {
	if !h.AgentSlot || h.EngineSlots < 2 || (len(request.Tools) == 0 && !h.Sessions.IsSummaryRequest(request.Messages)) {
		return body
	}
	var fields map[string]json.RawMessage
	if json.Unmarshal(body, &fields) != nil || fields["id_slot"] != nil {
		return body
	}
	fields["id_slot"] = json.RawMessage(strconv.Itoa(request.slot))
	updated, err := json.Marshal(fields)
	if err != nil {
		return body
	}
	return updated
}

func (h ChatCompletions) routeTitle(id string, request *chatFields, body []byte) ([]byte, error) {
	if len(request.Tools) != 0 || !matchesTitle(request.Messages, h.TitleSystemPrompt) {
		return body, nil
	}
	var fields map[string]json.RawMessage
	if err := json.Unmarshal(body, &fields); err != nil {
		return nil, err
	}

	limit := 1024
	// llama.cpp also accepts n_predict, which can override the Chat Completions limit.
	keys := [...]string{"max_tokens", "max_completion_tokens", "n_predict"}
	for _, key := range keys {
		var n float64
		if json.Unmarshal(fields[key], &n) == nil && n >= 1 && n < float64(limit) {
			limit = int(n) // The engine truncates a numeric limit to whole tokens.
		}
	}

	value := json.RawMessage(strconv.Itoa(limit))
	for _, key := range keys {
		if _, exists := fields[key]; exists {
			fields[key] = value
		}
	}
	if _, exists := fields["max_completion_tokens"]; !exists {
		fields["max_tokens"] = value
	}
	slot, held := 0, true // The only slot of the engine.
	if h.slots != nil {
		slot, held = h.slots.leastRecentlyUsed()
	} else if h.EngineSlots > 1 {
		slot, held = 1, false
	}
	fields["id_slot"] = json.RawMessage(strconv.Itoa(slot))
	updated, err := json.Marshal(fields)
	if err != nil {
		return nil, err
	}
	request.title = true
	h.Logger.Info("chat request", "request_id", id, "stage", "title", "requested_slot", slot,
		"work_cache_displacement_possible", held) // The engine request body records the output limit.
	return updated, nil
}
