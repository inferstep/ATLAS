package endpoint

import (
	"context"
	"encoding/json"
	"slices"
	"strings"
	"time"

	"github.com/itigges22/atlas-proxy/internal/compiler"
	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/ledger"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

// The compiled prompt replaces the messages before the newest steps with one message, the packet.
// The rules are in docs/reports/4.0/compiled-prompt.md, and in session-scope.md for the task cards and the session rules.
const compiledPromptTokens = 16384 // The largest complete request with a packet.

// unmaskedRequest is the request before masking. It has the short tool view, the cut reasoning and the work state block,
// also when masking left one of them out for its budget.
type unmaskedRequest struct {
	body   []byte
	tokens int // With zero, the request gets no packet.
	budget int // Prompt tokens that fit in the window after the output allowance.
}

// packetRequest is the request of the client with the packet in the place of the messages before its kept part.
type packetRequest struct {
	client chatBody
	packet compiler.Packet
	limit  int    // The largest number of prompt tokens of the request.
	copies int    // File copies in the packet.
	body   []byte // The request that fits, or nil.
}

type packetReport struct {
	outcome string
	sent    int // Engine prompt tokens of the request with the packet.
	copies  int // File copies in the packet.
	leftOut int // File copies that did not fit.
	scope   scopeReport
}

// scopeReport has the parts that SessionScope added.
type scopeReport struct {
	cards, cardsLeftOut, rules int
	leftOut                    bool // The packet has none of these parts, because it did not fit with them.
}

// withCompiledPrompt gives the request with the packet, or masked unchanged when the request gets no packet.
// It runs after engineBody, and only after the request has its session: the packet needs the carried user messages.
func (h ChatCompletions) withCompiledPrompt(ctx context.Context, id string, fields *chatFields, masked []byte) []byte {
	if fields.unmasked.tokens < maskFromTokens {
		return masked
	}
	from := keptFrom(fields.Messages, profiles.Client.MaskKeptSteps)
	request, err := decodeChat(fields.unmasked.body)
	if err != nil || from == 0 {
		return masked
	}
	started := time.Now()
	compiled, report := h.compilePrompt(ctx, fields, request, from)
	h.Logger.Info("chat request", "request_id", id, "stage", "compiled_prompt", "duration_ms", time.Since(started).Milliseconds(),
		"outcome", report.outcome, "sent", report.sent, "copies", report.copies, "copies_left_out", report.leftOut,
		"cards", report.scope.cards, "cards_left_out", report.scope.cardsLeftOut, "rules", report.scope.rules, "scope_left_out", report.scope.leftOut)
	if report.outcome != "sent" {
		return masked
	}
	if h.PlanElement {
		return h.withPlan(ctx, id, fields, compiled)
	}
	return compiled.body
}

// keptFrom gives the index of the first message of the newest steps, or 0 when no step is older than them.
func keptFrom(messages []openai.Message, steps int) int {
	var results []int
	for i, message := range messages {
		if message.Role == "tool" {
			results = append(results, i)
		}
	}
	older := resultsBeforeSteps(messages, results, steps)
	if len(older) == 0 || len(older) == len(results) {
		return 0
	}
	from := results[len(older)]
	for from > 0 && len(messages[from].ToolCalls) == 0 {
		from--
	}
	return from
}

// compilePrompt makes the request with the packet. When the parts of SessionScope do not fit, the packet has none of them.
func (h ChatCompletions) compilePrompt(ctx context.Context, fields *chatFields, request chatBody, from int) (packetRequest, packetReport) {
	packet := compiler.Packet{
		Ledger:       ledger.Read(fields.Messages, profiles.Tools, profiles.Compaction),
		Carried:      fields.carried,
		KeptFrom:     from,
		SessionScope: h.SessionScope,
	}
	for _, message := range fields.Messages[:from] {
		if message.Role != "user" {
			continue
		}
		if !onlyText(message.Content) {
			return packetRequest{}, packetReport{outcome: "not_text"}
		}
		text := textOf(message.Content)
		if checkpoint := profiles.Compaction.Checkpoint; checkpoint != "" && strings.HasPrefix(strings.TrimSpace(text), checkpoint) {
			packet.Checkpoints = append(packet.Checkpoints, text)
		}
	}

	limit := min(compiledPromptTokens, fields.unmasked.budget)
	cards, cardsLeftOut := packet.TaskCards()
	scope := scopeReport{cards: len(cards), cardsLeftOut: cardsLeftOut, rules: len(packet.SessionRules())}
	compiled, report := h.fitCopies(ctx, request, packet, limit)
	if report.outcome == "too_large" && scope != (scopeReport{}) {
		packet.SessionScope, scope = false, scopeReport{leftOut: true}
		compiled, report = h.fitCopies(ctx, request, packet, limit)
	}
	report.scope = scope
	return compiled, report
}

// fitCopies makes the request with the packet and with as many file copies as fit.
func (h ChatCompletions) fitCopies(ctx context.Context, request chatBody, packet compiler.Packet, limit int) (packetRequest, packetReport) {
	report := packetReport{outcome: "too_large"}
	copies := len(packet.Copies())
	compiled := packetRequest{client: request, packet: packet, limit: limit}
	// Find the most copies that fit. One more copy never gives fewer tokens.
	for low, high := 0, copies; low <= high; {
		shown := (low + high + 1) / 2
		body := compiled.encode(shown)
		count, err := h.countTokens(ctx, body)
		if err != nil {
			return packetRequest{}, packetReport{outcome: countFault(err)}
		}
		if count > compiled.limit {
			high = shown - 1
			continue
		}
		compiled.body, compiled.copies = body, shown
		report = packetReport{outcome: "sent", sent: count, copies: shown, leftOut: copies - shown}
		low = shown + 1
	}
	return compiled, report
}

// encode gives the request with the newest file copies in the packet, as many as the parameter tells.
func (r packetRequest) encode(copies int) []byte {
	r.client.fields["messages"] = encodeJSON(r.client.replaceOldMessages(r.packet.KeptFrom, r.packet.Text(copies)))
	return encodeJSON(r.client.fields)
}

// replaceOldMessages gives the messages with the packet: the system messages before the index from, the packet as one user
// message, and each message from that index on.
func (r chatBody) replaceOldMessages(from int, packet string) []map[string]json.RawMessage {
	var messages []map[string]json.RawMessage
	for _, message := range r.messages[:from] {
		if role := string(message["role"]); role == `"system"` || role == `"developer"` {
			messages = append(messages, message)
		}
	}
	messages = append(messages, map[string]json.RawMessage{"role": encodeJSON("user"), "content": encodeJSON(packet)})
	return append(messages, r.messages[from:]...)
}

// onlyText tells if a message content is a string or an array of text parts.
func onlyText(content json.RawMessage) bool {
	var text *string
	if json.Unmarshal(content, &text) == nil {
		return text != nil
	}
	var parts []struct{ Type string }
	if json.Unmarshal(content, &parts) != nil {
		return false
	}
	for _, part := range parts {
		if part.Type != "text" {
			return false
		}
	}
	return true
}

// carriedMessages gives the user messages that the session store carried over a compaction, each text one time.
func carriedMessages(turn *session.Turn) []string {
	var texts []string
	for _, fact := range turn.Carried {
		typed := fact.Kind == session.PinnedRequest || fact.Kind == session.Correction
		if typed && !slices.Contains(texts, fact.Text) {
			texts = append(texts, fact.Text)
		}
	}
	return texts
}
