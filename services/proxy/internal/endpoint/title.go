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
		h.Logger.Info("chat request", "request_id", id, "stage", "title_cache", "cached_prompt_tokens", *timings.Cached)
	}
}

// shortcut: a complete reply over 1 MiB is not observed, so its record has no finish reason and its turn ends;
// read the end of the reply when an engine sends such replies.
func copyObserved(w io.Writer, body io.Reader, observe func(map[string]json.RawMessage)) error {
	// Bound the diagnostic copy. A large engine extension must still reach the client in full.
	var sample bytes.Buffer
	_, err := io.CopyN(io.MultiWriter(w, &sample), body, 1<<20)
	if err == io.EOF {
		var fields map[string]json.RawMessage
		if json.Unmarshal(sample.Bytes(), &fields) == nil {
			observe(fields)
		}
		return nil
	}
	if err != nil {
		return err
	}
	_, err = io.Copy(w, body)
	return err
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
	slot := 0
	if h.EngineSlots > 1 {
		slot = 1
	}
	fields["id_slot"] = json.RawMessage(strconv.Itoa(slot))
	updated, err := json.Marshal(fields)
	if err != nil {
		return nil, err
	}
	request.title = true
	h.Logger.Info("chat request", "request_id", id, "stage", "title", "requested_slot", slot,
		"work_cache_displacement_possible", slot == 0) // The engine request body records the output limit.
	return updated, nil
}
