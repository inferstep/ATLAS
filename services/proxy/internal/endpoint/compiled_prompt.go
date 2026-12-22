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
	"github.com/itigges22/atlas-proxy/internal/relevance"
	"github.com/itigges22/atlas-proxy/internal/session"
)

// The compiled prompt replaces the messages before the newest steps with one message, the packet.
// The rules are in docs/reports/4.0/compiled-prompt.md.
const compiledPromptTokens = 16384 // The largest complete request with a packet.

// The limits of the old regions in the packet. The rules are in docs/reports/4.0/session-index.md.
const (
	packetTokens = 8096 // The largest packet that gets a region.
	regionsTried = 64   // Only the best regions of the rank can enter.
	regionCounts = 24   // The largest number of token counts for the regions of one request.
)

// unmaskedRequest is the request before masking. It has the short tool view, the cut reasoning and the work state block,
// also when masking left one of them out for its budget.
type unmaskedRequest struct {
	body   []byte
	tokens int // With zero, the request gets no packet.
	budget int // Prompt tokens that fit in the window after the output allowance.
}

type packetReport struct {
	outcome string
	sent    int // Engine prompt tokens of the request with the packet.
	copies  int // File copies in the packet.
	leftOut int // File copies that did not fit.
	regions regionReport
}

type regionReport struct {
	sent     int
	leftOut  int // Regions with a word of the query that are not in the packet.
	rankTime time.Duration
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
	sent, report := h.compilePrompt(ctx, fields, request, from)
	counts := []any{"request_id", id, "stage", "compiled_prompt", "duration_ms", time.Since(started).Milliseconds(),
		"outcome", report.outcome, "sent", report.sent, "copies", report.copies, "copies_left_out", report.leftOut}
	if h.SessionRank {
		counts = append(counts, "regions", report.regions.sent, "regions_left_out", report.regions.leftOut,
			"rank_us", report.regions.rankTime.Microseconds())
	}
	h.Logger.Info("chat request", counts...)
	if report.outcome != "sent" {
		return masked
	}
	return sent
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

// compilePrompt makes the request with the packet and with as many file copies as fit.
func (h ChatCompletions) compilePrompt(ctx context.Context, fields *chatFields, request chatBody, from int) ([]byte, packetReport) {
	packet := compiler.Packet{
		Ledger:   ledger.Read(fields.Messages, profiles.Tools, profiles.Compaction),
		Carried:  fields.carried,
		KeptFrom: from,
	}
	for _, message := range fields.Messages[:from] {
		if message.Role != "user" {
			continue
		}
		if !onlyText(message.Content) {
			return nil, packetReport{outcome: "not_text"}
		}
		text := textOf(message.Content)
		if checkpoint := profiles.Compaction.Checkpoint; checkpoint != "" && strings.HasPrefix(strings.TrimSpace(text), checkpoint) {
			packet.Checkpoints = append(packet.Checkpoints, text)
		}
	}

	report := packetReport{outcome: "too_large"}
	copies := len(packet.Copies())
	limit := min(compiledPromptTokens, fields.unmasked.budget)
	var sent []byte
	// Find the most copies that fit. One more copy never gives fewer tokens.
	for low, high := 0, copies; low <= high; {
		shown := (low + high + 1) / 2
		request.fields["messages"] = encodeJSON(request.replaceOldMessages(from, packet.Text(shown)))
		body := encodeJSON(request.fields)
		count, err := h.countTokens(ctx, body)
		if err != nil {
			return nil, packetReport{outcome: countFault(err)}
		}
		if count > limit {
			high = shown - 1
			continue
		}
		sent, report = body, packetReport{outcome: "sent", sent: count, copies: shown, leftOut: copies - shown}
		low = shown + 1
	}
	if h.SessionRank && report.outcome == "sent" {
		return h.addRegions(ctx, fields, request, packet, sent, report)
	}
	return sent, report
}

// addRegions puts old regions of the session in the packet, the best of the rank first, while they fit.
// It gives the request in sent unchanged when no region fits and when a token count fails.
func (h ChatCompletions) addRegions(ctx context.Context, fields *chatFields, request chatBody, packet compiler.Packet,
	sent []byte, report packetReport) ([]byte, packetReport) {
	started := time.Now()
	calls := relevance.Calls(fields.Messages, profiles.Tools, profiles.Compaction)
	copies := packet.Copies()
	regions := relevance.Regions(calls, packet.KeptFrom, copies[len(copies)-report.copies:])
	order := relevance.Rank(regions, relevance.Query(packet.Request(), calls))
	report.regions = regionReport{leftOut: len(order), rankTime: time.Since(started)}

	textWith := func(chosen []int) string {
		packet.Regions = nil
		for _, i := range slices.Sorted(slices.Values(chosen)) {
			packet.Regions = append(packet.Regions, regions[i])
		}
		return packet.Text(report.copies)
	}
	countPacket := func(chosen []int) (int, error) {
		messages := []map[string]string{{"role": "user", "content": textWith(chosen)}}
		return h.countTokens(ctx, encodeJSON(map[string]any{"messages": messages}))
	}
	limit := min(compiledPromptTokens, fields.unmasked.budget)
	alone, err := countPacket(nil)
	if err != nil {
		return sent, report
	}
	room := min(packetTokens, alone+limit-report.sent)
	chosen, err := fittingRegions(order[:min(len(order), regionsTried)], func(chosen []int) (bool, error) {
		count, err := countPacket(chosen)
		return count <= room, err
	})
	if err != nil || len(chosen) == 0 {
		return sent, report
	}

	request.fields["messages"] = encodeJSON(request.replaceOldMessages(packet.KeptFrom, textWith(chosen)))
	body := encodeJSON(request.fields)
	count, err := h.countTokens(ctx, body)
	if err != nil || count > limit {
		return sent, report
	}
	report.sent = count
	report.regions.sent, report.regions.leftOut = len(chosen), len(order)-len(chosen)
	return body, report
}

// fittingRegions takes the regions in the given order. It leaves out a region that does not fit and tries the next one.
// It stops when the token counts of the request are used up.
func fittingRegions(order []int, fits func(chosen []int) (bool, error)) ([]int, error) {
	counts := regionCounts - 2 // addRegions counts the packet alone and the complete request.
	// Find the longest start of the order that fits. One more region never gives fewer tokens.
	first, firstOut := 0, len(order)+1
	for firstOut-first > 1 {
		middle := (first + firstOut) / 2
		ok, err := fits(order[:middle])
		if err != nil {
			return nil, err
		}
		counts--
		if ok {
			first = middle
		} else {
			firstOut = middle
		}
	}
	// The region at the index first does not fit. Try each region after it alone.
	chosen := slices.Clone(order[:first])
	for _, region := range order[min(first+1, len(order)):] {
		if counts == 0 {
			break
		}
		ok, err := fits(append(chosen, region))
		if err != nil {
			return nil, err
		}
		counts--
		if ok {
			chosen = append(chosen, region)
		}
	}
	return chosen, nil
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
