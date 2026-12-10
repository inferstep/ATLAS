package session

import (
	"context"
	"errors"
	"io/fs"
	"os"
	"path/filepath"
	"testing"
	"time"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

func TestIdleSessionExpiresAtTheRetentionLimit(t *testing.T) {
	for _, tc := range []struct {
		name             string
		retention, limit time.Duration
	}{
		{"default", 0, 14 * 24 * time.Hour},
		{"configured", 48 * time.Hour, 48 * time.Hour},
	} {
		store := NewStore(Options{DataDir: t.TempDir(), Retention: tc.retention})
		key := Identify("", nil, nil)
		turn := beginAgent(t, store, key, nil)
		turn.Close()
		dir := filepath.Join(store.root, key.String())
		info, err := os.Stat(dir)
		if err != nil {
			t.Fatal(err)
		}
		expires := info.ModTime().Add(tc.limit)
		if err := store.Prune(expires.Add(-time.Second)); err != nil {
			t.Fatal(err)
		}
		if _, err := os.Stat(dir); err != nil {
			t.Fatalf("%s: lost the session before expiry: %v", tc.name, err)
		}
		if err := store.Prune(expires); err != nil {
			t.Fatal(err)
		}
		if _, err := os.Stat(dir); !errors.Is(err, fs.ErrNotExist) {
			t.Fatalf("%s: check for expired directory: %v", tc.name, err)
		}
	}
}

func TestActiveTurnSurvivesRetention(t *testing.T) {
	store := NewStore(Options{DataDir: t.TempDir()})
	key := Identify("", nil, nil)
	turn := beginAgent(t, store, key, nil)
	if err := store.Prune(time.Now().Add(15 * 24 * time.Hour)); err != nil {
		t.Fatal(err)
	}
	turn.Record(Event{Kind: TurnFinished})
	events := readRecords[Event](t, filepath.Join(store.root, key.String(), "events"))
	if len(events) != 1 || events[0].Kind != TurnFinished {
		t.Fatalf("active turn lost its event: %v", events)
	}
}

func TestExpiredSessionStartsFreshOnAccess(t *testing.T) {
	store := NewStore(Options{DataDir: t.TempDir()})
	messages := []openai.Message{textMessage("user", "returning user")}
	key := Identify("", nil, messages)
	turn := beginAgent(t, store, key, messages)
	turn.Record(Event{Kind: TurnStarted})
	turn.Close()
	old := time.Now().Add(-15 * 24 * time.Hour)
	if err := os.Chtimes(filepath.Join(store.root, key.String()), old, old); err != nil {
		t.Fatal(err)
	}
	again := beginAgent(t, store, key, messages)
	if again.Status != "" || len(again.Events) != 0 {
		t.Fatalf("expired history reopened: status %q, events %v", again.Status, again.Events)
	}
}

func TestWaitingAgentAllowsKeepalivesSideCallsAndOtherSessions(t *testing.T) {
	store := NewStore(Options{DataDir: t.TempDir()})
	key := Identify("", nil, []openai.Message{textMessage("user", "busy session")})
	first := beginAgent(t, store, key, nil)
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	started := make(chan struct{})
	result := make(chan error, 1)
	go func() {
		close(started)
		second, err := store.Begin(ctx, AgentTurn, key, nil)
		if err == nil {
			second.Close()
		}
		result <- err
	}()
	<-started
	select {
	case err := <-result:
		t.Fatalf("second agent finished before release: %v", err)
	case <-time.After(10 * time.Millisecond):
		// The handler can send a keepalive here while Begin waits.
	}

	side, err := store.Begin(ctx, SideCall, key, []openai.Message{textMessage("user", "title")})
	if err != nil {
		t.Fatal(err)
	}
	side.Record(Event{Kind: TurnFinished})
	side.Close()
	other := beginAgent(t, store, Identify("", nil, nil), nil)
	other.Close()
	first.Close()
	if err := <-result; err != nil {
		t.Fatalf("second agent failed after release: %v", err)
	}
	rows := readRecords[messageRecord](t, filepath.Join(store.root, key.String(), "messages"))
	events := readRecords[Event](t, filepath.Join(store.root, key.String(), "events"))
	if len(rows) != 0 || len(events) != 0 {
		t.Fatal("the side call changed the agent history")
	}
}

func TestCancelledWaitLeavesTheOwnerAndNextWaiterIntact(t *testing.T) {
	store := NewStore(Options{DataDir: t.TempDir(), Disabled: true})
	key := Identify("", nil, nil)
	first := beginAgent(t, store, key, nil)
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Millisecond)
	defer cancel()
	_, err := store.Begin(ctx, AgentTurn, key, nil)
	if !errors.Is(err, context.DeadlineExceeded) {
		t.Fatalf("wait returned %v, want context deadline", err)
	}
	if release, _ := store.claim(key); release != nil {
		t.Fatal("cancelled waiter released the active turn")
	}
	first.Close()
	after := beginAgent(t, store, key, nil)
	after.Close()
}
