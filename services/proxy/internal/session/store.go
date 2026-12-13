package session

import (
	"encoding/hex"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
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
	// The client profile supplies the rules. Without them, a changed start carries nothing.
	Compaction CompactionRules
}

// Use one Store for all requests served by the endpoint.
type Store struct {
	root        string
	retention   time.Duration
	disabled    bool
	profiles    map[string]json.RawMessage
	resultFacts func(openai.FunctionCall, openai.Message) []string
	compaction  CompactionRules
	failed      atomic.Bool // true after the latest storage operation failed; a later successful write clears it
	// A request that waits for its session can save its turn while the holder saves its own: see SaveWaitingRequest.
	recordMu sync.Mutex

	mu        sync.Mutex
	owners    map[Key]chan struct{}
	nextSweep time.Time
}

func NewStore(options Options) *Store {
	store := &Store{
		disabled: options.Disabled, retention: options.Retention, owners: make(map[Key]chan struct{}),
		profiles: options.ModelProfiles, resultFacts: options.ResultFacts, compaction: options.Compaction,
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

// Status returns StoreOff while storage is disabled or the latest storage operation failed. It contains no request data.
func (s *Store) Status() string {
	if s.disabled || s.failed.Load() {
		return StoreOff
	}
	return ""
}

// Disabled reports that the caller turned storage off. That is a setting, not a failure.
func (s *Store) Disabled() bool { return s.disabled }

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

	entries, err := s.sessionEntries()
	if err != nil {
		s.failed.Store(true)
		return
	}
	if s.expireEntries(entries, now) != nil {
		// The warning omits paths, keys and conversation text.
		log.Print("[session] cleanup is incomplete: a conversation directory could not be checked or removed")
	}
}

// Prune deletes idle sessions. It can also run during a turn. An unsafe root stops the scan. Other directory errors are joined.
func (s *Store) Prune(now time.Time) error {
	entries, err := s.sessionEntries()
	if err != nil {
		return err
	}
	return s.expireEntries(entries, now)
}

// sessionEntries lists the root of the store. A disabled store and a missing root have no entries.
func (s *Store) sessionEntries() ([]fs.DirEntry, error) {
	if s.disabled || s.root == "" {
		return nil, nil
	}
	root, err := os.Lstat(s.root)
	if errors.Is(err, fs.ErrNotExist) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	if !root.IsDir() || root.Mode().Perm()&0o077 != 0 {
		return nil, fs.ErrPermission
	}
	return os.ReadDir(s.root)
}

// expireEntries removes the expired sessions among entries. An error in one directory does not stop the others.
func (s *Store) expireEntries(entries []fs.DirEntry, now time.Time) error {
	var errs []error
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
			errs = append(errs, err)
		}
	}
	return errors.Join(errs...)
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
