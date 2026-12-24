package endpoint

import (
	"context"
	"encoding/json"
	"log/slog"
	"strings"
	"unicode/utf8"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
)

// cutReasoningLine introduces the returned reasoning inside an output-limit user row.
// docs/reports/4.0/cut-reasoning-return.md registers this exact line.
const cutReasoningLine = "Reasoning of the cut reply (continue from where it stopped):"

type cutReasoningReport struct {
	pairs      int
	addedChars int
}

// withCutReasoning adds the cut reasoning of trailing output-limit pairs to body when the switch is on.
// With the switch off or with no trailing pair, it returns body unchanged.
func (h ChatCompletions) withCutReasoning(messages []openai.Message, body []byte) ([]byte, cutReasoningReport) {
	if !h.ReturnCutReasoning {
		return body, cutReasoningReport{}
	}
	return addCutReasoning(messages, body)
}

// addCutReasoning returns a copy of body where each trailing output-limit pair
// gets the cut reasoning of its assistant message appended to its user row.
// It never modifies messages.
func addCutReasoning(messages []openai.Message, body []byte) ([]byte, cutReasoningReport) {
	pairs := trailingCutReasoningPairs(messages, outputLimitRowPrefix())
	if len(pairs) == 0 {
		return body, cutReasoningReport{}
	}
	request, err := decodeChat(body)
	if err != nil || len(request.messages) < len(messages) {
		return body, cutReasoningReport{}
	}
	var report cutReasoningReport
	for _, userIndex := range pairs {
		suffix := "\n\n" + cutReasoningLine + "\n" + messages[userIndex-1].ReasoningContent
		if appendMessageText(request, userIndex, suffix) {
			report.pairs++
			report.addedChars += utf8.RuneCountInString(suffix)
		}
	}
	if report.pairs == 0 {
		return body, report
	}
	return request.encode(), report
}

// maskWithCutReasoning runs masking on body. When cut reasoning was added and the masked request
// still does not fit the mask budget, it drops the added text and masks base instead.
func (h ChatCompletions) maskWithCutReasoning(ctx context.Context, id string, messages []openai.Message,
	base, body []byte, cut cutReasoningReport) ([]byte, maskReport) {
	sent, report := h.mask(ctx, messages, body)
	if cut.pairs == 0 {
		return sent, report
	}
	if !h.cutReasoningFits(ctx, sent, report) {
		sent, report = h.mask(ctx, messages, base)
		report.unmasked = body // A request with a packet can have room for the reasoning.
		return sent, report
	}
	if report.outcome != "count_failed" && report.outcome != "engine_unavailable" {
		h.logCutReasoning(id, cut)
	}
	return sent, report
}

// cutReasoningFits reports whether a request with returned cut reasoning fits the mask budget.
// When masking had no tool results to count (budget 0, outcome unchanged), it counts the request directly.
func (h ChatCompletions) cutReasoningFits(ctx context.Context, body []byte, report maskReport) bool {
	if report.outcome == "overflow_unfitted" {
		return false
	}
	if report.outcome != "unchanged" || report.budget != 0 {
		return true
	}
	request, err := decodeChat(body)
	if err != nil {
		return false
	}
	slotTokens := h.ContextTokens
	if slotTokens == 0 {
		if slotTokens, err = h.slotTokens(ctx); err != nil {
			return false
		}
	}
	budget := slotTokens - h.outputAllowance(request.fields)
	count, err := h.countTokens(ctx, body)
	return err == nil && count <= budget
}

func (h ChatCompletions) logCutReasoning(id string, cut cutReasoningReport) {
	if cut.pairs == 0 {
		return
	}
	logger := h.Logger
	if logger == nil {
		logger = slog.Default()
	}
	logger.Info("chat request", "request_id", id, "stage", "cut_reasoning",
		"pairs", cut.pairs, "added_chars", cut.addedChars)
}

func outputLimitRowPrefix() string {
	if len(profiles.Compaction.ClientRows) == 0 {
		return ""
	}
	return profiles.Compaction.ClientRows[0]
}

// trailingCutReasoningPairs returns the user-message indices of consecutive output-limit pairs at the end of messages.
func trailingCutReasoningPairs(messages []openai.Message, prefix string) []int {
	var pairs []int
	for i := len(messages) - 1; i >= 1; i -= 2 {
		if !isCutReasoningPair(messages[i-1], messages[i], prefix) {
			break
		}
		pairs = append(pairs, i)
	}
	return pairs
}

func isCutReasoningPair(assistant, user openai.Message, prefix string) bool {
	if prefix == "" || assistant.Role != "assistant" || user.Role != "user" {
		return false
	}
	if strings.TrimSpace(assistant.ReasoningContent) == "" || len(assistant.ToolCalls) != 0 {
		return false
	}
	if textOf(assistant.Content) != "" {
		return false
	}
	return strings.HasPrefix(textOf(user.Content), prefix)
}

// appendMessageText appends suffix to a string content or to the last text part of a parts array.
func appendMessageText(request chatBody, i int, suffix string) bool {
	raw := request.messages[i]["content"]
	var text string
	if json.Unmarshal(raw, &text) == nil {
		request.setText(i, text+suffix)
		return true
	}
	var parts []map[string]json.RawMessage
	if json.Unmarshal(raw, &parts) != nil {
		return false
	}
	for j := len(parts) - 1; j >= 0; j-- {
		var partText string
		if rawText, ok := parts[j]["text"]; ok && json.Unmarshal(rawText, &partText) == nil {
			parts[j]["text"] = encodeJSON(partText + suffix)
			request.messages[i]["content"] = encodeJSON(parts)
			return true
		}
	}
	return false
}
