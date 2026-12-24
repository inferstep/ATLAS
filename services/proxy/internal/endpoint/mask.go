package endpoint

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"strings"
	"time"
	"unicode"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
)

// Level 1 masking replaces the bodies of old tool results with one line before the request goes to the engine.
// The client and the session store keep the full history.
const (
	keptResults    = 3     // The newest tool results stay in full.
	maskFromTokens = 16384 // In budget, mask from this original prompt size.
)

type maskReport struct {
	outcome  string
	original int    // Engine prompt tokens of the original request.
	sent     int    // Engine prompt tokens of the changed request, when ATLAS counted them again.
	budget   int    // Prompt tokens that fit in the window after the output allowance.
	masked   int    // Tool results replaced by one line.
	removed  int    // Lines removed from the middle of one result.
	unmasked []byte // The request before masking, with each addition. Set when original has a count.
	// The number of newest steps that masking kept in full by the rule of MaskingTuned. 0: that rule did not apply.
	keptSteps int
}

// engineBody returns the body for the engine. It is the original body unless the agent slot rule,
// the short tool view, cut reasoning return, the work state block or masking applies.
// When masking cannot count the tokens, the request goes down to Level 0: engineBody returns the original body and false.
// When the engine is unavailable during a count, engineBody returns the body before cut reasoning and masking, and true.
func (h ChatCompletions) engineBody(ctx context.Context, id string, fields *chatFields, body []byte) ([]byte, bool) {
	sent, ok := h.prepareBody(ctx, id, fields, body)
	if !ok {
		h.levelDown(id, "mask", 1)
	}
	return sent, ok
}

// prepareBody does the work of engineBody and records no level change. When it returns false, the caller decides the level.
func (h ChatCompletions) prepareBody(ctx context.Context, id string, fields *chatFields, body []byte) ([]byte, bool) {
	fields.unmasked = unmaskedRequest{}
	if fields.passThrough {
		return body, true
	}
	client := h.agentSlot(fields, body)
	base := h.withShortTools(id, fields, client)
	body, cut := h.withCutReasoning(fields.Messages, base)
	compaction := h.compaction(fields.Messages)
	if !h.Masking || (len(fields.Tools) == 0 && !compaction) {
		h.logCutReasoning(id, cut)
		return body, true
	}
	if h.MaskingTuned && fields.recognized {
		h.keptSteps = profiles.Client.MaskKeptSteps
	}
	started := time.Now()
	sent, report := h.maskWithWorkState(ctx, id, fields.Messages, base, body, cut)
	h.Logger.Info("chat request", "request_id", id, "stage", "mask", "duration_ms", time.Since(started).Milliseconds(),
		"outcome", report.outcome, "compaction", compaction, "original", report.original,
		"sent", report.sent, "budget", report.budget, "masked_results", report.masked, "removed_lines", report.removed,
		"kept_steps", report.keptSteps)
	// A normal run (unchanged or masked) sends no event: each stage_end outcome other than acquired or complete reads as a failure.
	// An unavailable engine is no fault of masking. The engine call that follows reports it, so masking sends no event.
	if report.outcome != "unchanged" && report.outcome != "masked" && report.outcome != "engine_unavailable" {
		h.emitStage(id, "mask", started, report.outcome)
	}
	if report.outcome == "count_failed" {
		return client, false // Level 0 has the tool texts of the client.
	}
	if report.outcome == "engine_unavailable" {
		return base, true // The fit is not complete, so the engine gets the body without masking.
	}
	if h.CompiledPrompt && fields.recognized && !compaction { // A title request has no tools, so it ends above.
		fields.unmasked = unmaskedRequest{body: report.unmasked, tokens: report.original, budget: report.budget}
	}
	return sent, true
}

func (h ChatCompletions) mask(ctx context.Context, messages []openai.Message, body []byte) ([]byte, maskReport) {
	report := maskReport{outcome: "unchanged"}
	var results []int
	for i, message := range messages {
		if message.Role == "tool" {
			results = append(results, i)
		}
	}
	if len(results) == 0 {
		return body, report
	}
	request, err := decodeChat(body)
	if err != nil {
		return body, report
	}
	slotTokens := h.ContextTokens
	if slotTokens == 0 {
		// A failed read of the slot size is a failed count: masking cannot tell whether the request fits.
		if slotTokens, err = h.slotTokens(ctx); err != nil {
			report.outcome = countFault(err)
			return body, report
		}
	}
	report.budget = slotTokens - h.outputAllowance(request.fields)
	report.unmasked = body
	report.original, err = h.countTokens(ctx, body)
	if err != nil {
		report.outcome = countFault(err)
		return body, report
	}
	over := report.original > report.budget
	older := results[:max(len(results)-keptResults, 0)]
	if h.keptSteps > 0 {
		older = resultsBeforeSteps(messages, results, h.keptSteps)
	}
	if !over && (report.original < maskFromTokens || len(older) == 0) {
		return body, report
	}
	report.keptSteps = h.keptSteps
	request.maskResults(messages, older)
	report.masked = len(older)
	if !over {
		report.outcome = "masked"
		return request.encode(), report
	}
	return h.fitOverflow(ctx, messages, request, results, report)
}

// resultsBeforeSteps gives the tool results that are older than the newest steps.
// A step is one assistant message with tool calls and all its results.
func resultsBeforeSteps(messages []openai.Message, results []int, steps int) []int {
	older := results
	for ; steps > 0 && len(older) > 0; steps-- {
		call := older[len(older)-1]
		for call >= 0 && len(messages[call].ToolCalls) == 0 {
			call--
		}
		for len(older) > 0 && older[len(older)-1] > call {
			older = older[:len(older)-1]
		}
	}
	return older
}

// fitOverflow brings an oversized request below the budget. If it cannot, it sends the masked request,
// and the engine returns its context error to the client.
func (h ChatCompletions) fitOverflow(ctx context.Context, messages []openai.Message, request chatBody, results []int,
	report maskReport) ([]byte, maskReport) {
	sent := request.encode()
	if report.masked > 0 {
		count, err := h.countTokens(ctx, sent)
		if err != nil {
			report.outcome = countFault(err)
			return sent, report
		}
		report.sent = count
		if count <= report.budget {
			report.outcome = "overflow_masked"
			return sent, report
		}
	}
	if h.keptSteps > 0 {
		// The kept steps do not fit, so the rule of the 3 newest results applies.
		h.keptSteps, report.keptSteps = 0, 0
		older := results[:max(len(results)-keptResults, 0)]
		request.maskResults(messages, older)
		report.masked = len(older)
		return h.fitOverflow(ctx, messages, request, results, report)
	}
	// shortcut: only the largest result is cut; cut more results if one cut is often not enough.
	largest := results[0]
	for _, i := range results {
		if len(request.messages[i]["content"]) > len(request.messages[largest]["content"]) {
			largest = i
		}
	}
	lines := splitLines(textOf(request.messages[largest]["content"]))
	report.outcome = "overflow_unfitted"
	// Find the fewest removed lines that fit. A larger cut never gives more tokens.
	low, high := 1, len(lines)-2
	for low <= high {
		removed := (low + high) / 2
		request.setText(largest, cutMiddle(lines, removed))
		cut := request.encode()
		count, err := h.countTokens(ctx, cut)
		if err != nil {
			report.outcome = countFault(err)
			return sent, report
		}
		if count <= report.budget {
			sent, report.sent, report.removed, report.outcome = cut, count, removed, "overflow_cut"
			high = removed - 1
		} else {
			low = removed + 1
		}
	}
	return sent, report
}

// outputAllowance is the largest output limit of the request, or the configured limit if the request has none.
func (h ChatCompletions) outputAllowance(fields map[string]json.RawMessage) int {
	allowance := 0
	for _, key := range [...]string{"max_tokens", "max_completion_tokens", "n_predict"} {
		var n float64
		if json.Unmarshal(fields[key], &n) == nil && n >= 1 {
			allowance = max(allowance, int(n))
		}
	}
	if allowance == 0 {
		return h.OutputTokens
	}
	return allowance
}

// countFault names the outcome of a failed token count.
func countFault(err error) string {
	if errors.Is(err, errEngineUnavailable) {
		return "engine_unavailable"
	}
	return "count_failed"
}

// countTokens returns the number of prompt tokens that the engine makes from a chat request.
func (h ChatCompletions) countTokens(ctx context.Context, body []byte) (int, error) {
	tokens, err := h.promptTokens(ctx, body)
	return len(tokens), err
}

// promptTokens gives the tokens of the prompt that the engine makes from the body.
func (h ChatCompletions) promptTokens(ctx context.Context, body []byte) ([]int, error) {
	var template struct {
		Prompt string `json:"prompt"`
	}
	if err := h.engineJSON(ctx, "/apply-template", body, &template); err != nil {
		return nil, err
	}
	tokenize, err := json.Marshal(map[string]any{"content": template.Prompt, "add_special": true, "parse_special": true})
	if err != nil {
		return nil, err
	}
	var tokens struct {
		Tokens []int `json:"tokens"`
	}
	if err := h.engineJSON(ctx, "/tokenize", tokenize, &tokens); err != nil {
		return nil, err
	}
	return tokens.Tokens, nil
}

func (h ChatCompletions) engineJSON(ctx context.Context, path string, body []byte, reply any) error {
	resp, err := h.enginePost(ctx, path, body)
	if err != nil {
		return err
	}
	defer func() { _ = resp.Body.Close() }()
	if resp.StatusCode != http.StatusOK {
		return fmt.Errorf("engine %s: status %d", path, resp.StatusCode)
	}
	return json.NewDecoder(resp.Body).Decode(reply)
}

// compaction reports whether the last message starts with a summary instruction of the client profile.
// A false match only lets masking change old tool results.
func (h ChatCompletions) compaction(messages []openai.Message) bool {
	if len(messages) == 0 || messages[len(messages)-1].Role != "user" {
		return false
	}
	text := textOf(messages[len(messages)-1].Content)
	for _, prompt := range h.CompactionPrompts {
		if prompt != "" && strings.HasPrefix(text, prompt) {
			return true
		}
	}
	return false
}

// chatBody keeps each request field and each message field as raw JSON, so unknown fields stay as they are.
type chatBody struct {
	fields   map[string]json.RawMessage
	messages []map[string]json.RawMessage
}

func decodeChat(body []byte) (chatBody, error) {
	var request chatBody
	if err := json.Unmarshal(body, &request.fields); err != nil {
		return request, err
	}
	return request, json.Unmarshal(request.fields["messages"], &request.messages)
}

func (r chatBody) setText(i int, text string) {
	r.messages[i]["content"] = encodeJSON(text)
}

// maskResults replaces the body of each given tool result with one line.
func (r chatBody) maskResults(messages []openai.Message, results []int) {
	for _, i := range results {
		r.setText(i, removedLine(messages, i))
	}
}

func (r chatBody) encode() []byte {
	r.fields["messages"] = encodeJSON(r.messages)
	return encodeJSON(r.fields)
}

// encodeJSON keeps "<", ">" and "&" in strings as they are.
func encodeJSON(value any) json.RawMessage {
	var out bytes.Buffer
	encoder := json.NewEncoder(&out)
	encoder.SetEscapeHTML(false)
	_ = encoder.Encode(value) // Strings and values decoded from JSON always encode.
	return bytes.TrimSuffix(out.Bytes(), []byte("\n"))
}

// removedLine describes the tool result at index i in one line, for example
// "[result removed: read of src/app.py, 120 lines]".
func removedLine(messages []openai.Message, i int) string {
	name, subject := "tool", ""
	if call, ok := pairedCall(messages, i); ok {
		if call.Function.Name != "" {
			name = oneLine(call.Function.Name)
		}
		subject = callSubject(call.Function.Arguments)
	}
	lines := len(splitLines(textOf(messages[i].Content)))
	if subject == "" {
		return fmt.Sprintf("[result removed: %s, %d lines]", name, lines)
	}
	return fmt.Sprintf("[result removed: %s of %s, %d lines]", name, subject, lines)
}

// pairedCall finds the nearest earlier tool call with the identifier of the tool result at index i.
func pairedCall(messages []openai.Message, i int) (openai.ToolCall, bool) {
	id := messages[i].ToolCallID
	for j := i - 1; j >= 0 && id != ""; j-- {
		for _, call := range messages[j].ToolCalls {
			if call.ID == id {
				return call, true
			}
		}
	}
	return openai.ToolCall{}, false
}

// callSubject returns the file, command, pattern or address of a tool call, or an empty string.
func callSubject(arguments string) string {
	var args map[string]any
	if json.Unmarshal([]byte(arguments), &args) != nil {
		return ""
	}
	for _, key := range [...]string{"filePath", "path", "command", "pattern", "url"} {
		if text, ok := args[key].(string); ok && text != "" {
			return oneLine(text)
		}
	}
	return ""
}

// oneLine keeps the first line of text without control characters and with at most 120 characters.
func oneLine(text string) string {
	first, rest, _ := strings.Cut(strings.ReplaceAll(text, "\r", "\n"), "\n")
	first = strings.Map(func(r rune) rune {
		if unicode.IsControl(r) {
			return -1
		}
		return r
	}, first)
	if runes := []rune(first); len(runes) > 120 {
		return string(runes[:120]) + " [...]"
	}
	if strings.TrimSpace(rest) != "" {
		return first + " [...]"
	}
	return first
}

// splitLines splits text after each "\n", "\r\n" or "\r" and keeps the line ends.
func splitLines(text string) []string {
	var lines []string
	for text != "" {
		end := strings.IndexAny(text, "\r\n") + 1
		if end == 0 {
			return append(lines, text)
		}
		if text[end-1] == '\r' && strings.HasPrefix(text[end:], "\n") {
			end++
		}
		lines = append(lines, text[:end])
		text = text[end:]
	}
	return lines
}

// cutMiddle keeps the first and last lines around "[N lines removed by ATLAS]". It needs 1 <= removed <= len(lines)-2.
func cutMiddle(lines []string, removed int) string {
	head := (len(lines) - removed + 1) / 2
	tail := len(lines) - removed - head
	return strings.Join(lines[:head], "") + fmt.Sprintf("[%d lines removed by ATLAS]\n", removed) +
		strings.Join(lines[len(lines)-tail:], "")
}

// textOf returns the text of a message content: a string, or the joined text parts of an array.
func textOf(content json.RawMessage) string {
	var text string
	if json.Unmarshal(content, &text) == nil {
		return text
	}
	var parts []struct {
		Text string `json:"text"`
	}
	if json.Unmarshal(content, &parts) != nil {
		return string(content)
	}
	var joined strings.Builder
	for _, part := range parts {
		joined.WriteString(part.Text)
	}
	return joined.String()
}
