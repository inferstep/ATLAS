package session

import (
	"context"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"slices"
	"strconv"
	"time"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/transcript"
)

type messageRecord struct {
	Hash        string         `json:"hash"` // Identifies this occurrence on its path.
	Parent      string         `json:"parent"`
	ContentHash string         `json:"content_hash"`
	Message     openai.Message `json:"message"`
	// A one-based position in the assistant message survives regenerated call IDs.
	CallSlot int `json:"call_slot,omitempty"`
	// A reply selects the events of the attempt that generated it.
	ReplyAttempt int `json:"reply_attempt,omitempty"`
	// Only a completed reply to a summary request can verify a compaction.
	Summary bool `json:"summary,omitempty"`
}

func isReply(row messageRecord) bool { return row.Message.Role == "assistant" }

type EventKind string

const (
	TurnStarted   EventKind = "turn_started"
	Repair        EventKind = "repair"
	TurnFinished  EventKind = "turn_finished"
	ModelSelected EventKind = "model_selected"
	ModelChanged  EventKind = "model_changed"
	// The caller records the facts of its path. A verified compaction carries them to the new path.
	PinnedRequest EventKind = "pinned_request"
	Correction    EventKind = "correction"
	LedgerFact    EventKind = "ledger_fact"
	Compacted     EventKind = "compacted"
	// Plan has a plan of the model in Text. Task counts the typed messages and Request counts the steps before the plan.
	// It belongs to the messages and not to a reply, so each attempt from the same messages has it.
	Plan EventKind = "plan"
)

// The caller supplies task and turn boundaries. A tool result can continue the same turn.
type Event struct {
	Kind          EventKind     `json:"kind"`
	Head          string        `json:"head"`
	Attempt       int           `json:"attempt,omitempty"`
	Task          int           `json:"task"`
	Turn          int           `json:"turn"`
	Request       int           `json:"request"`
	At            time.Time     `json:"at"`
	Repair        string        `json:"repair,omitempty"`
	Model         string        `json:"model,omitempty"`
	PreviousModel string        `json:"previous_model,omitempty"`
	Usage         *openai.Usage `json:"usage,omitempty"`
	Text          string        `json:"text,omitempty"` // A pinned request, a correction, a ledger fact or a plan.
	Carried       []PathFact    `json:"carried,omitempty"`
}

type RequestKind = transcript.RequestKind

const (
	AgentTurn = transcript.AgentTurn
	SideCall  = transcript.SideCall
)

type RetryKind string

const (
	UnansweredRetry RetryKind = "unanswered"
	AnsweredRetry   RetryKind = "answered"
)

// Turn belongs to one caller until Close. Messages always come from the incoming transcript.
type Turn struct {
	Messages    []openai.Message
	Events      []Event
	Status      string
	Retry       RetryKind
	RepairCount int
	Facts       []Fact
	Carried     []PathFact // From before the compaction that started this path.
	Profile     json.RawMessage

	store         *Store
	dir           string
	head          string
	replies       map[string]bool
	attempt       int
	summary       bool
	previousModel string
	repairTask    int
	repairTurn    int
	release       func()
}

// Begin waits for an agent turn with a cancellable context. Side calls use only their transcript.
func (s *Store) Begin(ctx context.Context, kind RequestKind, key Key, messages []openai.Message) (*Turn, error) {
	return s.BeginRequest(ctx, kind, key, openai.Request{Messages: messages})
}

// BeginRequest selects the requested model's profile, including when storage is off.
func (s *Store) BeginRequest(ctx context.Context, kind RequestKind, key Key, request openai.Request) (*Turn, error) {
	for {
		if err := ctx.Err(); err != nil {
			return nil, err
		}
		if kind == SideCall {
			turn := s.newTurn(request)
			turn.reconcile(nil)
			return turn, nil
		}
		turn, busy := s.TryBeginRequest(key, request)
		if turn != nil {
			return turn, nil
		}
		select {
		case <-ctx.Done():
			return nil, ctx.Err()
		case <-busy:
		}
	}
}

func (s *Store) newTurn(request openai.Request) *Turn {
	return &Turn{store: s, Messages: request.Messages, Profile: slices.Clone(s.profiles[request.Model]),
		summary: s.compaction.IsSummaryRequest(request.Messages)}
}

// TryBeginRequest opens an agent turn or returns the current owner's release signal.
func (s *Store) TryBeginRequest(key Key, request openai.Request) (*Turn, <-chan struct{}) {
	release, busy := s.claim(key)
	if release == nil {
		return nil, busy
	}
	turn := s.newTurn(request)
	turn.release = release
	if s.disabled || s.root == "" {
		turn.Status = StoreOff
		turn.reconcile(nil)
		return turn, nil
	}
	now := time.Now()
	s.sweepIfDue(now)
	turn.dir = filepath.Join(s.root, key.String())
	if err := turn.open(now); err != nil {
		turn.storageFailed()
		turn.RepairCount = 0
		turn.reconcile(nil)
	} else {
		// Clear the earlier failure before selectModel can record a new one.
		s.failed.Store(false)
		if request.Model != "" {
			turn.selectModel(request.Model)
		}
	}
	return turn, nil
}

func (t *Turn) open(now time.Time) error {
	if err := privateDirectory(t.store.root); err != nil {
		return err
	}
	if err := t.store.expire(t.dir, now); err != nil {
		return err
	}
	if err := privateDirectory(t.dir); err != nil {
		return err
	}
	messageFile := filepath.Join(t.dir, "messages")
	stored, err := readLog[messageRecord](messageFile)
	if err != nil {
		return err
	}
	events, err := readLog[Event](filepath.Join(t.dir, "events"))
	if err != nil {
		return err
	}

	history := newHistory(stored)
	t.reconcile(history)
	// The transfer comes first. After a failed message write, the start stays new and the next request records it again.
	transfer, err := t.recordCompaction(history, events)
	if err != nil {
		return err
	}
	if err := appendRecords(messageFile, history.added); err != nil {
		return err
	}
	t.selectRetry(history, len(stored) != 0 || len(events) != 0)
	events = append(events, transfer...)
	t.restoreEvents(history, events)
	t.restoreCarry(history, events)
	return os.Chtimes(t.dir, now, now)
}

func (t *Turn) selectRetry(history *history, hadHistory bool) {
	t.head = history.head
	t.replies = make(map[string]bool)
	for _, child := range history.children[t.head] {
		if isReply(child) {
			t.replies[child.Hash] = true
			t.attempt = max(t.attempt, child.ReplyAttempt+1)
		}
	}
	if len(t.replies) != 0 {
		t.Retry = AnsweredRetry
	} else if len(history.added) == 0 && hadHistory {
		t.Retry = UnansweredRetry
	}
}

func (t *Turn) restoreEvents(history *history, events []Event) {
	for _, event := range events {
		if event.Kind == Compacted || !history.selects(event) {
			continue
		}
		if event.Kind == ModelSelected || event.Kind == ModelChanged {
			t.previousModel = event.Model
		}
		if t.isAnswered(event) {
			t.attempt = max(t.attempt, event.Attempt+1)
			if event.Kind != Plan {
				continue
			}
		}
		t.Events = append(t.Events, event)
		if t.Retry == UnansweredRetry && event.Head == t.head {
			t.observeRepair(event)
		}
	}
}

// isAnswered tells that the event belongs to an earlier attempt of this request, and that the client got a reply.
func (t *Turn) isAnswered(event Event) bool {
	return event.Head == t.head && t.Retry == AnsweredRetry
}

// RecordReply stores the completed assistant message as delivered to the client, after any output changes.
func (t *Turn) RecordReply(reply openai.Message) error {
	if reply.Role != "assistant" {
		return errors.New("session: a reply must be an assistant message")
	}
	if t.dir == "" {
		return nil
	}
	row := childRecord(t.head, reply, 0)
	row.ReplyAttempt = t.attempt
	row.Summary = t.summary && len(reply.ToolCalls) == 0
	// Identical replies from different attempts can have different continuations.
	if t.attempt > 0 {
		row.Hash = digest([]string{row.Hash, strconv.Itoa(t.attempt)}).String()
	}
	if t.replies[row.Hash] {
		return nil
	}
	if err := appendRecords(filepath.Join(t.dir, "messages"), []messageRecord{row}); err != nil {
		t.storageFailed()
		return err
	}
	t.store.failed.Store(false)
	t.replies[row.Hash] = true
	return nil
}

func (t *Turn) selectModel(model string) {
	if t.previousModel != "" && model != t.previousModel {
		t.Record(Event{Kind: ModelChanged, PreviousModel: t.previousModel, Model: model})
		return
	}
	// A fresh attempt can inherit its model from the common prefix.
	for _, event := range slices.Backward(t.Events) {
		if event.Kind == ModelSelected || event.Kind == ModelChanged {
			if event.Model == model {
				return
			}
			break
		}
	}
	t.Record(Event{Kind: ModelSelected, Model: model})
}

func (t *Turn) storageFailed() {
	t.store.failed.Store(true)
	t.Status = StoreOff
	t.dir = ""
	t.Events = nil
	t.Retry = ""
	t.Carried = nil
	t.Facts = slices.DeleteFunc(t.Facts, func(f Fact) bool { return f.Source == FromStore })
}

// Numbered boundaries distinguish two turns that worked from the same request.
func (t *Turn) observeRepair(event Event) {
	if event.Kind != TurnStarted && event.Kind != Repair {
		return
	}
	if event.Turn != 0 && (event.Turn != t.repairTurn || event.Task != t.repairTask) {
		t.RepairCount = 0
		t.repairTask, t.repairTurn = event.Task, event.Turn
	}
	if event.Kind == Repair {
		t.RepairCount++
	}
}

// Record binds the event to the current request. A write failure leaves the incoming messages available.
func (t *Turn) Record(event Event) {
	if t.release != nil {
		t.observeRepair(event)
	}
	if t.dir == "" {
		return
	}
	event.Head = t.head
	event.Attempt = t.attempt
	if event.At.IsZero() {
		event.At = time.Now().UTC()
	}
	if err := appendRecords(filepath.Join(t.dir, "events"), []Event{event}); err != nil {
		t.storageFailed()
		return
	}
	t.store.failed.Store(false)
	t.Events = append(t.Events, event)
}

// Close releases ownership, including after cancellation. Only the caller can record a completed turn.
func (t *Turn) Close() {
	if t.release == nil {
		return
	}
	if t.dir != "" {
		now := time.Now()
		if err := os.Chtimes(t.dir, now, now); err != nil {
			t.storageFailed()
		}
	}
	t.dir = ""
	t.release()
	t.release = nil
}
