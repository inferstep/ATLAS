package session

import (
	"slices"
	"strconv"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

// The index lasts for one request. Only the selected path supplies events and facts.
type history struct {
	children      map[string][]messageRecord
	path          map[string]bool
	replyAttempts map[string]int
	head          string
	added         []messageRecord
}

func newHistory(rows []messageRecord) *history {
	h := &history{children: make(map[string][]messageRecord), path: make(map[string]bool), replyAttempts: make(map[string]int)}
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
		h.children[row.Parent] = append(h.children[row.Parent], row)
	}
	return h
}

func childRecord(parent string, m openai.Message, slot int) messageRecord {
	content := contentHash(m)
	parts := []string{parent, content}
	if slot != 0 {
		parts = append(parts, strconv.Itoa(slot))
	}
	return messageRecord{Hash: digest(parts).String(), Parent: parent, ContentHash: content, Message: m, CallSlot: slot}
}

func (h *history) visit(row messageRecord) {
	if row.Message.Role == "assistant" {
		h.replyAttempts[row.Parent] = row.ReplyAttempt
	}
	h.head = row.Hash
	h.path[row.Hash] = true
}

func (h *history) follow(m openai.Message, slot int) {
	if h == nil {
		return
	}
	if m.Role == "tool" && slot == 0 {
		slot = -1
	}
	row := childRecord(h.head, m, slot)
	for _, child := range h.children[h.head] {
		if child.ContentHash == row.ContentHash && child.CallSlot == slot {
			h.visit(child)
			return
		}
	}
	// A client-edited answer has no generation events of its own.
	if m.Role == "assistant" && slices.ContainsFunc(h.children[h.head], isReply) {
		row.ReplyAttempt = -1
	}
	h.added = append(h.added, row)
	h.visit(row)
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
		h.follow(message, 0)
		if message.Role != "assistant" || len(message.ToolCalls) == 0 {
			continue
		}
		end := i + 1
		for end < len(t.Messages) && t.Messages[end].Role == "tool" {
			end++
		}
		batch := newResultBatch(message.ToolCalls, t.Messages[i+1:end])
		saved := h.followResults(batch, t.Messages[end:])
		t.Facts = batch.appendFacts(t.Facts, i, saved, t.store.resultFacts)
		i = end - 1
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
			h.follow(message, slot)
		}
	}
	return saved
}
