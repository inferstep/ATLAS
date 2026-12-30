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
// The rules are in docs/reports/4.0/compiled-prompt.md, and in session-scope.md for the task cards and the session rules.
const compiledPromptTokens = 16384 // The largest complete request with a packet.

// The limits of the old regions in the packet. The rules are in docs/reports/4.0/session-index.md.
const (
	packetTokens = 8096 // The largest packet that gets a region.
	regionsTried = 64   // Only the best regions of the rank can enter.
	regionCounts = 24   // The largest number of token counts for one choice of the regions. A recall makes a second choice.
)

// unmaskedRequest is the request before masking. It has the cut reasoning and the work state block,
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
	held    int // Steps after the messages of the packet.
	scope   scopeReport
	regions regionReport
}

// scopeReport has the parts that SessionScope added.
type scopeReport struct {
	cards, cardsLeftOut, rules int
	leftOut                    bool // The packet has none of these parts, because it did not fit with them.
}

type regionReport struct {
	sent     int
	leftOut  int // Regions with a word of the query that are not in the packet.
	rankTime time.Duration
	missing  int // Names that the first choice of the regions does not show. Only SessionRecall looks for them.
	recalled int // Regions in the packet for these names.
}

// regionChoice is a request with old regions in its packet.
type regionChoice struct {
	request packetRequest
	regions []int // The indexes of the regions in the packet, the best first. It is empty when no region fits.
	leftOut int   // Regions of the order that are not in the packet.
	sent    int   // The tokens of the request.
}

// withCompiledPrompt gives the request with the packet, or masked unchanged when the request gets no packet.
// It runs after engineBody, and only after the request has its session: the packet needs the carried user messages.
func (h ChatCompletions) withCompiledPrompt(ctx context.Context, id string, fields *chatFields, masked []byte) []byte {
	if fields.unmasked.tokens < maskFromTokens {
		return masked
	}
	request, err := decodeChat(fields.unmasked.body)
	if err != nil || keptFrom(fields.Messages, profiles.Client.MaskKeptSteps) == 0 {
		return masked
	}
	started := time.Now()
	compiled, report := h.compilePrompt(ctx, fields, request)
	counts := []any{"request_id", id, "stage", "compiled_prompt", "duration_ms", time.Since(started).Milliseconds(),
		"outcome", report.outcome, "sent", report.sent, "copies", report.copies, "copies_left_out", report.leftOut,
		"held_steps", report.held, "cards", report.scope.cards, "cards_left_out", report.scope.cardsLeftOut, "rules", report.scope.rules, "scope_left_out", report.scope.leftOut}
	if h.SessionRank {
		counts = append(counts, "regions", report.regions.sent, "regions_left_out", report.regions.leftOut,
			"rank_us", report.regions.rankTime.Microseconds())
	}
	if h.SessionRank && h.SessionRecall {
		counts = append(counts, "names_missing", report.regions.missing, "regions_recalled", report.regions.recalled)
	}
	h.Logger.Info("chat request", counts...)
	if report.outcome != "sent" {
		return masked
	}
	if h.PlanElement {
		return h.withPlan(ctx, id, fields, compiled)
	}
	return compiled.body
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

// packetEnd gives the end of the messages that the packet is made from. It is after the newest user message, or after the
// last complete step whose number since that message is a multiple of steps. So the packet stays the same between these steps.
func packetEnd(messages []openai.Message, steps int) int {
	end, complete, open := 0, 0, 0 // open has the calls of the newest step with no result yet.
	for i, message := range messages {
		switch {
		case message.Role == "user":
			end, complete, open = i+1, 0, 0
		case len(message.ToolCalls) > 0:
			open = len(message.ToolCalls)
		case message.Role == "tool":
			open--
			if open != 0 {
				continue
			}
			complete++
			if complete%steps == 0 {
				end = i + 1
			}
		}
	}
	return end
}

// compilePrompt makes the request with the packet of an earlier request, so that the engine can use its text again.
// When that gives no packet that fits, it makes the packet from all messages.
func (h ChatCompletions) compilePrompt(ctx context.Context, fields *chatFields, request chatBody) (packetRequest, packetReport) {
	if end := packetEnd(fields.Messages, profiles.Client.MaskKeptSteps); end < len(fields.Messages) {
		compiled, report := h.holdPacket(ctx, fields, request, end)
		switch report.outcome {
		case "sent", "count_failed", "engine_unavailable":
			return compiled, report
		}
	}
	return h.makePacket(ctx, fields, request, fields.Messages)
}

// holdPacket makes the packet from the messages before the index end only, and sends all later messages after it.
func (h ChatCompletions) holdPacket(ctx context.Context, fields *chatFields, request chatBody, end int) (packetRequest, packetReport) {
	earlier := chatBody{fields: request.fields, messages: request.messages[:end]}
	compiled, report := h.makePacket(ctx, fields, earlier, fields.Messages[:end])
	if report.outcome != "sent" {
		return compiled, report
	}
	compiled.client = request
	compiled.body = compiled.encode(compiled.copies)
	count, err := h.countTokens(ctx, compiled.body)
	if err != nil {
		return packetRequest{}, packetReport{outcome: countFault(err)}
	}
	if count > compiled.limit {
		return packetRequest{}, packetReport{outcome: "too_large"}
	}
	report.sent, report.held = count, countSteps(fields.Messages[end:])
	return compiled, report
}

// makePacket makes the request with a packet from the given messages. When the parts of SessionScope do not fit, the packet has none of them.
func (h ChatCompletions) makePacket(ctx context.Context, fields *chatFields, request chatBody, messages []openai.Message) (packetRequest, packetReport) {
	from := keptFrom(messages, profiles.Client.MaskKeptSteps)
	if from == 0 {
		return packetRequest{}, packetReport{outcome: "no_old_step"}
	}
	packet := compiler.Packet{
		Ledger:       ledger.Read(messages, profiles.Tools, profiles.Compaction),
		Carried:      fields.carried,
		KeptFrom:     from,
		SessionScope: h.SessionScope,
	}
	for _, message := range messages[:from] {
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
	// Regions beside the current request in the packet came with more long replies (docs/reports/4.0/session-index-request-place.md).
	if h.SessionRank && report.outcome == "sent" && packet.RequestFollows() {
		return h.addRegions(ctx, messages, compiled, report)
	}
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

// addRegions puts old regions of the session in the packet, the best of the rank first, while they fit.
// It gives the request unchanged when no region fits and when a token count fails.
func (h ChatCompletions) addRegions(ctx context.Context, messages []openai.Message, compiled packetRequest, report packetReport) (packetRequest, packetReport) {
	started := time.Now()
	calls := relevance.Calls(messages, profiles.Tools, profiles.Compaction)
	copies := compiled.packet.Copies()
	regions := relevance.Regions(calls, compiled.packet.KeptFrom, copies[len(copies)-compiled.copies:])
	query := relevance.Query(compiled.packet.Request(), calls)
	order := relevance.Rank(regions, query)
	report.regions = regionReport{leftOut: len(order), rankTime: time.Since(started)}

	alone, err := h.countTokens(ctx, compiled.packetAlone())
	if err != nil {
		return compiled, report
	}
	room := min(packetTokens, alone+compiled.limit-report.sent)
	choice, err := h.chooseRegions(ctx, compiled, regions, order, room)
	if err != nil {
		return compiled, report
	}

	if h.SessionRecall {
		started = time.Now()
		missing := missingFrom(choice, regions, messages, calls)
		recalled := relevance.Recall(regions, query, missing)
		report.regions.missing = len(missing.Names) + len(missing.Files)
		report.regions.rankTime += time.Since(started)
		if len(recalled) > 0 {
			rest := slices.DeleteFunc(order, func(region int) bool { return slices.Contains(recalled, region) })
			// After an error, the second choice has no region, and the first one stays.
			second, _ := h.chooseRegions(ctx, compiled, regions, slices.Concat(recalled, rest), room)
			for _, region := range recalled {
				if slices.Contains(second.regions, region) {
					choice = second
					report.regions.recalled++
				}
			}
		}
	}
	if len(choice.regions) == 0 {
		return compiled, report
	}
	report.sent, report.regions.sent, report.regions.leftOut = choice.sent, len(choice.regions), choice.leftOut
	return choice.request, report
}

// chooseRegions puts the regions in the packet in the given order, while the packet fits in the room and the request in its limit.
func (h ChatCompletions) chooseRegions(ctx context.Context, compiled packetRequest, regions []relevance.Region, order []int, room int) (regionChoice, error) {
	chosen, err := fittingRegions(order[:min(len(order), regionsTried)], func(chosen []int) (bool, error) {
		count, err := h.countTokens(ctx, compiled.withRegions(regions, chosen).packetAlone())
		return count <= room, err
	})
	if err != nil || len(chosen) == 0 {
		return regionChoice{request: compiled}, err
	}
	full := compiled.withRegions(regions, chosen)
	full.body = full.encode(full.copies)
	count, err := h.countTokens(ctx, full.body)
	if err != nil || count > compiled.limit {
		return regionChoice{request: compiled}, err
	}
	return regionChoice{request: full, regions: chosen, leftOut: len(order) - len(chosen), sent: count}, nil
}

// withRegions gives the request with the chosen regions in its packet, in the order of the session. It does not make the body.
func (r packetRequest) withRegions(regions []relevance.Region, chosen []int) packetRequest {
	r.packet.Regions = nil
	for _, i := range slices.Sorted(slices.Values(chosen)) {
		r.packet.Regions = append(r.packet.Regions, regions[i])
	}
	return r
}

// packetAlone gives a request that has only the packet, to count its tokens.
func (r packetRequest) packetAlone() []byte {
	messages := []map[string]string{{"role": "user", "content": r.packet.Text(r.copies)}}
	return encodeJSON(map[string]any{"messages": messages})
}

// fittingRegions takes the regions in the given order. It leaves out a region that does not fit and tries the next one.
// It stops when the token counts of one choice are used up.
func fittingRegions(order []int, fits func(chosen []int) (bool, error)) ([]int, error) {
	counts := regionCounts - 2 // addRegions counts the packet alone, and chooseRegions counts the complete request.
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
