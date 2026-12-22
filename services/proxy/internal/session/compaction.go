package session

import (
	"path/filepath"
	"slices"
	"strings"
	"time"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/transcript"
)

// CompactionRules come from the client profile. The zero value recognizes no compaction.
type CompactionRules struct {
	// The last user message of a summary request starts with one of these prompts.
	SummaryPrompts []string `json:"summary_prompts"`
	// The first user message after a summary starts with Checkpoint.
	// The summary is the text between SummaryStart and the next SummaryEnd.
	Checkpoint   string `json:"checkpoint"`
	SummaryStart string `json:"summary_start"`
	SummaryEnd   string `json:"summary_end"`
	// RecentStart opens the part of the checkpoint after SummaryEnd that holds the messages after the summary.
	RecentStart string `json:"recent_start"`
	// RecentEnd closes that part.
	RecentEnd string `json:"recent_end"`
	// UserEntry starts a line of the part that holds a message that the user typed.
	UserEntry string `json:"user_entry"`
	// EntryMarkers start each entry line of the part: a typed message, a reply, a tool call or a tool result.
	EntryMarkers []string `json:"entry_markers"`
	// A user row that starts with one of ClientRows is a row that the client wrote itself, not the user.
	// The first one starts the row that the client writes after a reply that hit the output limit.
	ClientRows []string `json:"client_rows"`
}

// FromBeforeCompaction marks a fact that a verified compaction carried from the summarized path.
const FromBeforeCompaction FactSource = "from before compaction"

// PathFact is a pinned task request, a user correction or a ledger fact.
type PathFact struct {
	Kind   EventKind  `json:"kind"`
	Text   string     `json:"text"`
	Source FactSource `json:"source"`
}

func messageText(message openai.Message) string {
	form, text := contentIdentity(message.Content)
	if form != "text" {
		return ""
	}
	return strings.TrimSpace(text)
}

// IsSummaryRequest tells if the last row is a user row that starts with a summary prompt of the client profile.
func (s *Store) IsSummaryRequest(messages []openai.Message) bool {
	return s.compaction.IsSummaryRequest(messages)
}

// ClientRows gives the starts of the user rows that the client writes itself, from the compaction rules of the store.
func (s *Store) ClientRows() []string {
	return s.compaction.ClientRows
}

// IsSummaryRequest tells if the last row is a user row that starts with a summary prompt.
func (r CompactionRules) IsSummaryRequest(messages []openai.Message) bool {
	if len(messages) == 0 || messages[len(messages)-1].Role != "user" {
		return false
	}
	text := messageText(messages[len(messages)-1])
	return slices.ContainsFunc(r.SummaryPrompts, func(prompt string) bool {
		return prompt != "" && strings.HasPrefix(text, prompt)
	})
}

// WrittenByClient tells if the client wrote the user row: a summary prompt, a checkpoint or a row of ClientRows.
func (r CompactionRules) WrittenByClient(message openai.Message) bool {
	return transcript.ClientWritten(message, r.ClientRows) || r.IsSummaryRequest([]openai.Message{message}) ||
		(r.Checkpoint != "" && strings.HasPrefix(messageText(message), r.Checkpoint))
}

// RecordUserFacts records the first user row of the path as the pinned request and each later user row as a correction.
// A summary request gives no fact, and neither does a row that the client wrote itself.
// A typed message in the part of the checkpoint after the summary is a correction.
// A fact that the path holds already is not recorded again.
func (t *Turn) RecordUserFacts() {
	if t.summary {
		return
	}
	first := slices.IndexFunc(t.Messages, func(m openai.Message) bool { return m.Role == "user" })
	if first >= 0 {
		for _, text := range t.store.compaction.recentUserTexts(t.Messages[first]) {
			if !t.holdsUserFact(text) {
				t.Record(Event{Kind: Correction, Text: text})
			}
		}
	}
	kind := PinnedRequest
	for _, message := range t.Messages {
		if message.Role != "user" {
			continue
		}
		fact := Event{Kind: kind, Text: messageText(message)}
		kind = Correction
		held := slices.ContainsFunc(t.Events, func(e Event) bool { return e.Kind == fact.Kind && e.Text == fact.Text })
		if fact.Text != "" && !held && !t.store.compaction.WrittenByClient(message) {
			t.Record(fact)
		}
	}
}

// holdsUserFact tells if the path or the carried facts hold the text as a pinned request or a correction.
func (t *Turn) holdsUserFact(text string) bool {
	return slices.ContainsFunc(t.Events, func(e Event) bool { return (e.Kind == PinnedRequest || e.Kind == Correction) && e.Text == text }) ||
		slices.ContainsFunc(t.Carried, func(f PathFact) bool { return f.Text == text })
}

// recentUserTexts gives the typed messages in the part of a checkpoint row that follows the summary.
func (r CompactionRules) recentUserTexts(message openai.Message) []string {
	part, ok := r.recentPart(message)
	if !ok {
		return nil
	}
	return r.userEntries(part)
}

// conversationUserTexts gives the user entries of a row that holds the conversation as text.
// The client sends this row in a summary request after a context error. The row starts with an entry marker.
func (r CompactionRules) conversationUserTexts(message openai.Message) []string {
	text := messageText(message)
	if message.Role != "user" || !r.startsEntry(text) {
		return nil
	}
	return r.userEntries(text)
}

// userEntries gives the text of each user entry.
// A user entry starts at a line that begins with UserEntry and ends before the next entry line or at the end of the text.
// An entry that the client wrote itself gives no text.
func (r CompactionRules) userEntries(text string) []string {
	if r.UserEntry == "" {
		return nil
	}
	// shortcut: a typed line that starts with an entry marker ends the text early, because the client writes no escape.
	// Upgrade when a client profile names an escape.
	var entries []string
	inUserEntry := false
	for line := range strings.Lines(text) {
		if r.startsEntry(line) {
			inUserEntry = strings.HasPrefix(line, r.UserEntry)
			if inUserEntry {
				entries = append(entries, strings.TrimPrefix(line, r.UserEntry))
			}
		} else if inUserEntry {
			entries[len(entries)-1] += line
		}
	}
	var texts []string
	for _, entry := range entries {
		if entry = strings.TrimSpace(entry); entry != "" && !r.startsClientRow(entry) {
			texts = append(texts, entry)
		}
	}
	return texts
}

// recentPart gives the text between RecentStart and the next RecentEnd, after the summary of a checkpoint row.
func (r CompactionRules) recentPart(message openai.Message) (string, bool) {
	if r.Checkpoint == "" || r.SummaryEnd == "" || r.RecentStart == "" || r.RecentEnd == "" {
		return "", false
	}
	rest, ok := strings.CutPrefix(messageText(message), r.Checkpoint)
	if !ok {
		return "", false
	}
	if _, rest, ok = strings.Cut(rest, r.SummaryEnd); !ok {
		return "", false
	}
	if _, rest, ok = strings.Cut(rest, r.RecentStart); !ok {
		return "", false
	}
	part, _, ok := strings.Cut(rest, r.RecentEnd)
	return part, ok
}

func (r CompactionRules) startsEntry(line string) bool {
	return strings.HasPrefix(line, r.UserEntry) ||
		slices.ContainsFunc(r.EntryMarkers, func(marker string) bool { return marker != "" && strings.HasPrefix(line, marker) })
}

func (r CompactionRules) startsClientRow(text string) bool {
	return slices.ContainsFunc(r.ClientRows, func(start string) bool { return start != "" && strings.HasPrefix(text, start) })
}

// checkpointSummary reads the summary in the client's checkpoint. Only a completed summary reply can verify it.
func (r CompactionRules) checkpointSummary(message openai.Message) (string, bool) {
	if r.Checkpoint == "" || r.SummaryStart == "" || r.SummaryEnd == "" {
		return "", false
	}
	rest, ok := strings.CutPrefix(messageText(message), r.Checkpoint)
	if !ok {
		return "", false
	}
	if _, rest, ok = strings.Cut(rest, r.SummaryStart); !ok {
		return "", false
	}
	summary, _, ok := strings.Cut(rest, r.SummaryEnd)
	summary = strings.TrimSpace(summary)
	return summary, ok && summary != ""
}

// recordCompaction carries the facts of the summarized path to a new start, once.
// The start must hold the client's checkpoint, and its summary must equal one completed summary reply of this session.
func (t *Turn) recordCompaction(h *history, events []Event) ([]Event, error) {
	if _, seen := h.rows[h.start]; seen || h.start == "" {
		return nil, nil
	}
	first := slices.IndexFunc(t.Messages, func(m openai.Message) bool { return m.Role == "user" })
	summary, ok := t.store.compaction.checkpointSummary(t.Messages[first])
	if !ok {
		return nil, nil
	}
	var replies []messageRecord
	for _, row := range h.rows {
		if row.Summary && messageText(row.Message) == summary {
			replies = append(replies, row)
		}
	}
	// Two paths with the same summary leave the source unknown.
	if len(replies) != 1 {
		return nil, nil
	}
	transfer := Event{Kind: Compacted, Head: h.start, At: time.Now().UTC(), Carried: h.carry(replies[0], events, t.store.compaction)}
	return []Event{transfer}, appendRecords(filepath.Join(t.dir, "events"), []Event{transfer})
}

// carry collects the facts of the path that ends in the summary reply, including facts that an earlier compaction carried.
// A summary request can hold the conversation as one row. Its path then holds no saved user message,
// so a saved user message whose text is equal to a user entry of that row is carried too.
// An entry with no equal saved message carries nothing, because the client also writes its own rows as user entries.
// Each fact occurs once.
func (h *history) carry(reply messageRecord, events []Event, rules CompactionRules) []PathFact {
	source := h.pathTo(reply)
	var conversation []string
	for hash := range source.path {
		conversation = append(conversation, rules.conversationUserTexts(h.rows[hash].Message)...)
	}
	var facts []PathFact
	for _, event := range events {
		switch event.Kind {
		case Compacted:
			if source.path[event.Head] {
				facts = append(facts, event.Carried...)
			}
		case PinnedRequest, Correction, LedgerFact:
			inConversation := event.Kind != LedgerFact && slices.Contains(conversation, event.Text)
			if inConversation || source.selects(event) {
				facts = append(facts, PathFact{Kind: event.Kind, Text: event.Text})
			}
		}
	}
	var carried []PathFact
	for _, fact := range facts {
		fact.Source = FromBeforeCompaction
		if !slices.Contains(carried, fact) {
			carried = append(carried, fact)
		}
	}
	return carried
}

// pathTo marks the rows from the start to the row, as visit does for an incoming path.
func (h *history) pathTo(row messageRecord) *history {
	path := &history{path: make(map[string]bool), replyAttempts: make(map[string]int)}
	for found := true; found; row, found = h.rows[row.Parent] {
		path.visit(row)
	}
	return path
}

// The carried facts belong to the new start, whatever attempt answered it.
func (t *Turn) restoreCarry(history *history, events []Event) {
	for _, event := range events {
		if event.Kind == Compacted && history.path[event.Head] {
			t.Carried = event.Carried
		}
	}
}
