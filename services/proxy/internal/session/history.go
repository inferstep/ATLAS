package session

import (
	"cmp"
	"slices"
	"strconv"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

// The index lasts for one request. Only the selected path supplies events and facts.
type history struct {
	rows          map[string]messageRecord
	children      map[string][]messageRecord
	path          map[string]bool
	replyAttempts map[string]int
	head          string
	start         string // The first user message of the incoming path.
	added         []messageRecord
}

func newHistory(rows []messageRecord) *history {
	h := &history{rows: make(map[string]messageRecord), children: make(map[string][]messageRecord),
		path: make(map[string]bool), replyAttempts: make(map[string]int)}
	// Older records link a result to its call only through the original wire ID.
	calls := make(map[string][]openai.ToolCall)
	for _, row := range rows {
		switch row.Message.Role {
		case "assistant":
			calls[row.Hash] = row.Message.ToolCalls
		case "tool":
			calls[row.Hash] = calls[row.Parent]
			if row.CallSlot == 0 {
				row.CallSlot = callSlot(calls[row.Parent], row.Message.ToolCallID)
			}
		}
		h.rows[row.Hash] = row
		h.children[row.Parent] = append(h.children[row.Parent], row)
	}
	return h
}

func childRecord(parent string, m openai.Message, slot int) messageRecord {
	content := contentHash(m)
	parts := []string{parent, content}
	if m.Role == "tool" && slot == 0 {
		slot = -1
	}
	if slot != 0 {
		parts = append(parts, strconv.Itoa(slot))
	}
	return messageRecord{Hash: digest(parts).String(), Parent: parent, ContentHash: content, Message: m, CallSlot: slot}
}

func (h *history) visit(row messageRecord) {
	if row.Message.Role == "assistant" {
		h.replyAttempts[row.Parent] = row.ReplyAttempt
	}
	if h.start == "" && row.Message.Role == "user" {
		h.start = row.Hash
	}
	h.head = row.Hash
	h.path[row.Hash] = true
}

// selects keeps the events of this path. Where the path follows a reply, it keeps only that attempt's events and each plan.
func (h *history) selects(event Event) bool {
	attempt, hasReply := h.replyAttempts[event.Head]
	return h.path[event.Head] && (!hasReply || event.Attempt == attempt || event.Kind == Plan)
}

func (h *history) matchingChildren(row messageRecord) []messageRecord {
	var matches []messageRecord
	for _, child := range h.children[row.Parent] {
		if child.ContentHash == row.ContentHash && child.CallSlot == row.CallSlot {
			matches = append(matches, child)
		}
	}
	return matches
}

func (h *history) follow(m openai.Message, slot int, rest []openai.Message) {
	if h == nil {
		return
	}
	row := childRecord(h.head, m, slot)
	matches := h.matchingChildren(row)
	if len(matches) > 0 {
		h.visit(h.selectOccurrence(matches, m, rest))
		return
	}
	// A client-edited answer has no generation events of its own.
	if m.Role == "assistant" && slices.ContainsFunc(h.children[h.head], isReply) {
		row.ReplyAttempt = -1
	}
	h.added = append(h.added, row)
	h.visit(row)
}

// Prefer the longest saved continuation, then the one that needs fewer recovered results.
// The newest recorded attempt wins a tie.
func (h *history) selectOccurrence(matches []messageRecord, message openai.Message, rest []openai.Message) messageRecord {
	best := matches[0]
	if len(matches) == 1 {
		return best
	}
	bestMatch := h.matchContinuation(best.Hash, message, rest)
	for _, match := range matches[1:] {
		continuation := h.matchContinuation(match.Hash, message, rest)
		order := continuation.compare(bestMatch)
		if order > 0 || (order == 0 && match.ReplyAttempt > best.ReplyAttempt) {
			best, bestMatch = match, continuation
		}
	}
	return best
}

type continuationMatch struct {
	messages  int // Consecutive incoming messages on the saved path.
	recovered int // Saved tool results that the client shortened or omitted.
}

func (m continuationMatch) compare(other continuationMatch) int {
	return cmp.Or(cmp.Compare(m.messages, other.messages), cmp.Compare(other.recovered, m.recovered))
}

func (h *history) matchResultPrefix(parent string, batch resultBatch, rest []openai.Message) (string, continuationMatch) {
	// Use the result matcher on this candidate without visiting the real path.
	probe := history{children: h.children, head: parent, path: make(map[string]bool)}
	saved := probe.followResults(batch, rest)
	match := continuationMatch{messages: len(batch.results) - len(probe.added)}
	for _, row := range saved {
		if i, ok := batch.position[row.CallSlot]; !ok || batch.hashes[i] != row.ContentHash {
			match.recovered++
		}
	}
	return probe.head, match
}

func (h *history) matchContinuation(parent string, message openai.Message, rest []openai.Message) continuationMatch {
	var matched continuationMatch
	if len(rest) == 0 || len(h.children[parent]) == 0 {
		return matched
	}
	if message.Role == "assistant" && len(message.ToolCalls) != 0 {
		batch := incomingResults(message.ToolCalls, rest)
		rest = rest[len(batch.results):]
		parent, matched = h.matchResultPrefix(parent, batch, rest)
		if matched.messages < len(batch.results) {
			rest = nil
		}
	}
	var best continuationMatch
	if len(rest) != 0 {
		for _, child := range h.matchingChildren(childRecord(parent, rest[0], 0)) {
			next := h.matchContinuation(child.Hash, rest[0], rest[1:])
			next.messages++
			if next.compare(best) > 0 {
				best = next
			}
		}
	}
	if matched.messages+best.messages == 0 {
		return continuationMatch{}
	}
	return continuationMatch{matched.messages + best.messages, matched.recovered + best.recovered}
}

func incomingResults(calls []openai.ToolCall, rest []openai.Message) resultBatch {
	end := 0
	for end < len(rest) && rest[end].Role == "tool" {
		end++
	}
	return newResultBatch(calls, rest[:end])
}

func (t *Turn) reconcile(h *history) {
	t.Facts = nil
	if h == nil && t.store.resultFacts == nil {
		return
	}
	if h != nil {
		h.path[""] = len(t.Messages) == 0
	}
	for i := 0; i < len(t.Messages); i++ {
		message := t.Messages[i]
		rest := t.Messages[i+1:]
		h.follow(message, 0, rest)
		if message.Role != "assistant" || len(message.ToolCalls) == 0 {
			continue
		}
		batch := incomingResults(message.ToolCalls, rest)
		saved := h.followResults(batch, rest[len(batch.results):])
		t.Facts = batch.appendFacts(t.Facts, i, saved, t.store.resultFacts)
		i += len(batch.results)
	}
}

func (h *history) followResults(batch resultBatch, rest []openai.Message) []messageRecord {
	if h == nil {
		return nil
	}
	var saved []messageRecord
	if batch.bound {
		saved = h.matchResults(batch, rest)
	}
	matched := make(map[int]bool, len(saved))
	for _, row := range saved {
		h.visit(row)
		matched[row.CallSlot] = true
	}
	for i, message := range batch.results {
		slot := batch.slots[i]
		if !matched[slot] {
			h.follow(message, slot, nil)
		}
	}
	return saved
}
