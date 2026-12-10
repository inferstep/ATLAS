package session

import (
	"context"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io/fs"
	"os"
	"path/filepath"
	"sync"
	"sync/atomic"
	"time"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

const StoreOff = "store_off"

type Options struct {
	// DataDir is the user's ATLAS data directory. Sessions have their own subdirectory.
	DataDir   string
	Retention time.Duration
	Disabled  bool
	// The caller supplies the profiles and derives the facts in each tool result.
	ModelProfiles map[string]json.RawMessage
	ResultFacts   func(openai.FunctionCall, openai.Message) []string
}

// Use one Store for all requests served by the endpoint.
type Store struct {
	root        string
	retention   time.Duration
	disabled    bool
	profiles    map[string]json.RawMessage
	resultFacts func(openai.FunctionCall, openai.Message) []string
	failed      atomic.Bool

	mu        sync.Mutex
	owners    map[Key]chan struct{}
	nextSweep time.Time
}

func NewStore(options Options) *Store {
	store := &Store{
		disabled: options.Disabled, retention: options.Retention, owners: make(map[Key]chan struct{}),
		profiles: options.ModelProfiles, resultFacts: options.ResultFacts,
	}
	if store.disabled {
		return store
	}
	if store.retention <= 0 {
		store.retention = 14 * 24 * time.Hour
	}
	dataDir := options.DataDir
	if dataDir == "" {
		home, err := os.UserHomeDir()
		if err != nil {
			store.failed.Store(true)
			return store
		}
		dataDir = filepath.Join(home, ".local", "share", "atlas")
	}
	store.root = filepath.Join(dataDir, "sessions")
	store.sweepIfDue(time.Now())
	return store
}

// Status reports disabled storage or a storage failure since startup. It contains no request data.
func (s *Store) Status() string {
	if s.disabled || s.failed.Load() {
		return StoreOff
	}
	return ""
}

// claim returns the current owner's release signal when the key is busy.
func (s *Store) claim(key Key) (release func(), busy <-chan struct{}) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if done := s.owners[key]; done != nil {
		return nil, done
	}
	done := make(chan struct{})
	s.owners[key] = done
	return func() {
		s.mu.Lock()
		defer s.mu.Unlock()
		delete(s.owners, key)
		close(done)
	}, nil
}

func (s *Store) acquire(ctx context.Context, key Key) (func(), error) {
	for {
		if err := ctx.Err(); err != nil {
			return nil, err
		}
		release, busy := s.claim(key)
		if release != nil {
			return release, nil
		}
		select {
		case <-ctx.Done():
			return nil, ctx.Err()
		case <-busy:
		}
	}
}

func privateDirectory(path string) error {
	if err := os.MkdirAll(path, 0o700); err != nil {
		return err
	}
	info, err := os.Lstat(path)
	if err != nil {
		return err
	}
	if !info.IsDir() || info.Mode().Perm()&0o077 != 0 {
		return fs.ErrPermission
	}
	return nil
}

func (s *Store) sweepIfDue(now time.Time) {
	s.mu.Lock()
	if now.Before(s.nextSweep) {
		s.mu.Unlock()
		return
	}
	s.nextSweep = now.Add(min(s.retention, 24*time.Hour))
	s.mu.Unlock()

	if err := s.Prune(now); err != nil {
		s.failed.Store(true)
	}
}

// Prune deletes idle sessions. It can also run during a turn.
func (s *Store) Prune(now time.Time) error {
	if s.disabled || s.root == "" {
		return nil
	}
	root, err := os.Lstat(s.root)
	if errors.Is(err, fs.ErrNotExist) {
		return nil
	}
	if err != nil {
		return err
	}
	if !root.IsDir() || root.Mode().Perm()&0o077 != 0 {
		return fs.ErrPermission
	}
	entries, err := os.ReadDir(s.root)
	if err != nil {
		return err
	}
	for _, entry := range entries {
		bytes, err := hex.DecodeString(entry.Name())
		if !entry.IsDir() || err != nil || len(bytes) != len(Key{}) {
			continue
		}
		release, _ := s.claim(Key(bytes))
		if release == nil {
			continue
		}
		err = s.expire(filepath.Join(s.root, entry.Name()), now)
		release()
		if err != nil {
			return err
		}
	}
	return nil
}

// The caller owns this session until it finishes checking and removing it.
func (s *Store) expire(dir string, now time.Time) error {
	info, err := os.Lstat(dir)
	if errors.Is(err, fs.ErrNotExist) {
		return nil
	}
	if err != nil {
		return err
	}
	if !info.IsDir() || info.Mode().Perm()&0o077 != 0 {
		return fs.ErrPermission
	}
	if !info.ModTime().After(now.Add(-s.retention)) {
		return os.RemoveAll(dir)
	}
	return nil
}
