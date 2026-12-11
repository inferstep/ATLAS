package session

import (
	"slices"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

type FactSource string

const (
	FromRequest FactSource = "from the request"
	FromStore   FactSource = "from the store"
)

// CallMessage and CallIndex locate the call in the incoming request. Both start at zero.
type Fact struct {
	CallMessage int
	CallIndex   int
	Text        string
	Source      FactSource
}

type resultBatch struct {
	calls    []openai.ToolCall
	results  []openai.Message
	slots    []int
	hashes   []string
	position map[int]int // Call slot to incoming result index.
	bound    bool
}

func callSlot(calls []openai.ToolCall, id string) int {
	slot := -1
	for i, call := range calls {
		if id == "" || call.ID != id {
			continue
		}
		if slot != -1 {
			return -1
		}
		slot = i + 1
	}
	return slot
}

func newResultBatch(calls []openai.ToolCall, results []openai.Message) resultBatch {
	b := resultBatch{calls: calls, results: results, position: make(map[int]int), bound: true}
	for i, message := range results {
		slot := callSlot(calls, message.ToolCallID)
		if _, duplicate := b.position[slot]; duplicate || slot < 1 {
			b.bound = false
		}
		b.slots = append(b.slots, slot)
		b.hashes = append(b.hashes, contentHash(message))
		b.position[slot] = i
	}
	return b
}

func (b resultBatch) appendFacts(facts []Fact, callMessage int, saved []messageRecord, extract func(openai.FunctionCall, openai.Message) []string) []Fact {
	if extract == nil {
		return facts
	}
	visible := make(map[int][]string)
	for i, result := range b.results {
		slot := b.slots[i]
		if slot < 1 {
			continue
		}
		texts := extract(b.calls[slot-1].Function, result)
		visible[slot] = texts
		for _, text := range texts {
			facts = append(facts, Fact{callMessage, slot - 1, text, FromRequest})
		}
	}
	for _, row := range saved {
		slot := row.CallSlot
		if i, ok := b.position[slot]; ok && b.hashes[i] == row.ContentHash {
			continue
		}
		for _, text := range extract(b.calls[slot-1].Function, row.Message) {
			if !slices.Contains(visible[slot], text) {
				facts = append(facts, Fact{callMessage, slot - 1, text, FromStore})
			}
		}
	}
	return facts
}

// The assistant hash already matched the call names, canonical arguments and parent.
// A result must also match the slot in that specific assistant message.
func (b resultBatch) compatible(row messageRecord, hasLaterMessage bool) bool {
	i, present := b.position[row.CallSlot]
	if !present {
		return true
	}
	incoming := b.results[i]
	if b.hashes[i] == row.ContentHash {
		return true
	}
	// A changed final result may come from a fresh tool run.
	if !hasLaterMessage {
		return false
	}
	form, short := contentIdentity(incoming.Content)
	storedForm, full := contentIdentity(row.Message.Content)
	if form != "text" || storedForm != "text" || len(short) >= len(full) {
		return false
	}
	// Clients can keep a prefix or a block of complete lines. A word inside
	// another word can reverse the meaning of a result, such as "unchanged".
	return strings.HasPrefix(full, short) || strings.HasSuffix(full, "\n"+short) || strings.Contains(full, "\n"+short+"\n")
}

// Walk only consecutive results of this call batch. A known continuation can
// distinguish sibling results with the same prefix. Ties supply no evidence.
func (h *history) matchResults(b resultBatch, rest []openai.Message) []messageRecord {
	next := ""
	if len(rest) != 0 {
		next = contentHash(rest[0])
	}
	match := resultMatch{score: -1, next: next}
	h.walkResults(h.head, b, nil, make([]bool, len(b.calls)), true, &match)
	return match.rows
}

type resultMatch struct {
	next  string
	score int
	rows  []messageRecord
}

func (h *history) walkResults(parent string, b resultBatch, path []messageRecord, used []bool, singlePath bool, match *resultMatch) {
	children := h.children[parent]
	singlePath = singlePath && len(children) <= 1
	end := len(children) == 0
	continuation := false
	for _, child := range children {
		if child.Message.Role != "tool" {
			end = true
			continuation = continuation || child.ContentHash == match.next
			continue
		}
		slot := child.CallSlot
		if slot < 1 || slot > len(used) || used[slot-1] || !b.compatible(child, match.next != "") {
			continue
		}
		used[slot-1] = true
		h.walkResults(child.Hash, b, append(path, child), used, singlePath, match)
		used[slot-1] = false
	}
	if end {
		match.consider(path, b, continuation, singlePath)
	}
}

func (m *resultMatch) consider(path []messageRecord, b resultBatch, continuation, singlePath bool) {
	// A matched result must keep its position relative to other visible results.
	// New results can extend the stored sequence after the last match.
	matched := 0
	for _, row := range path {
		if i, present := b.position[row.CallSlot]; present {
			if i != matched {
				return
			}
			matched++
		}
	}
	// An unseen result may extend a single path. At a fork it could conflict
	// with the same call on a sibling, so require every incoming result to match.
	if matched < len(b.results) && !singlePath {
		return
	}
	score := 0
	if continuation && matched == len(b.results) {
		score++
	}
	// Prefer the result text the client actually sent over any longer sibling.
	if len(path) != 0 && len(path) == len(b.results) && b.exact(path) {
		score += 2
	}
	if score == m.score {
		m.rows = nil
	}
	if score > m.score {
		m.score = score
		m.rows = slices.Clone(path)
	}
}

func (b resultBatch) exact(path []messageRecord) bool {
	for i, row := range path {
		if row.CallSlot != b.slots[i] || row.ContentHash != b.hashes[i] {
			return false
		}
	}
	return true
}
