package session

import (
	"context"
	"os"
	"path/filepath"
	"time"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

type messageRecord struct {
	Hash        string         `json:"hash"` // Identifies this occurrence on its path.
	Parent      string         `json:"parent"`
	ContentHash string         `json:"content_hash"`
	Message     openai.Message `json:"message"`
}

type EventKind string

const (
	TurnStarted  EventKind = "turn_started"
	Repair       EventKind = "repair"
	TurnFinished EventKind = "turn_finished"
)

// The caller supplies task and turn boundaries. A tool result can continue the same turn.
type Event struct {
	Kind    EventKind     `json:"kind"`
	Head    string        `json:"head"`
	Task    int           `json:"task"`
	Turn    int           `json:"turn"`
	Request int           `json:"request"`
	At      time.Time     `json:"at"`
	Repair  string        `json:"repair,omitempty"`
	Usage   *openai.Usage `json:"usage,omitempty"`
}

type RequestKind int

const (
	AgentTurn RequestKind = iota
	SideCall
)

// Turn belongs to one caller until Close. Messages always come from the incoming transcript.
type Turn struct {
	Messages []openai.Message
	Events   []Event
	Status   string

	store   *Store
	dir     string
	head    string
	release func()
}

// Begin waits for an agent turn with a cancellable context. Side calls use only their transcript.
func (s *Store) Begin(ctx context.Context, kind RequestKind, key Key, messages []openai.Message) (*Turn, error) {
	turn := &Turn{store: s, Messages: messages}
	if kind == SideCall {
		if err := ctx.Err(); err != nil {
			return nil, err
		}
		return turn, nil
	}
	release, err := s.acquire(ctx, key)
	if err != nil {
		return nil, err
	}
	turn.release = release
	if s.disabled || s.root == "" {
		turn.Status = StoreOff
		return turn, nil
	}
	now := time.Now()
	s.sweepIfDue(now)
	turn.dir = filepath.Join(s.root, key.String())
	if err := turn.open(now); err != nil {
		turn.storageFailed()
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
	// Index only the hashes. Tool output can be large and is already in the request.
	stored, err := readLog[struct{ Hash string }](messageFile)
	if err != nil {
		return err
	}
	events, err := readLog[Event](filepath.Join(t.dir, "events"))
	if err != nil {
		return err
	}
	known := make(map[string]bool, len(stored))
	for _, record := range stored {
		known[record.Hash] = true
	}
	path := make(map[string]bool, len(t.Messages))
	path[""] = len(t.Messages) == 0
	var suffix []messageRecord
	for _, message := range t.Messages {
		content := contentHash(message)
		hash := digest([]string{t.head, content}).String()
		if !known[hash] {
			suffix = append(suffix, messageRecord{hash, t.head, content, message})
		}
		path[hash] = true
		t.head = hash
	}
	if err := appendRecords(messageFile, suffix); err != nil {
		return err
	}
	for _, event := range events {
		if path[event.Head] {
			t.Events = append(t.Events, event)
		}
	}
	return os.Chtimes(t.dir, now, now)
}

func (t *Turn) storageFailed() {
	t.store.failed.Store(true)
	t.Status = StoreOff
	t.dir = ""
	t.Events = nil
}

// Record binds the event to the current request. A write failure leaves the incoming messages available.
func (t *Turn) Record(event Event) {
	if t.dir == "" {
		return
	}
	event.Head = t.head
	if event.At.IsZero() {
		event.At = time.Now().UTC()
	}
	if err := appendRecords(filepath.Join(t.dir, "events"), []Event{event}); err != nil {
		t.storageFailed()
		return
	}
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
