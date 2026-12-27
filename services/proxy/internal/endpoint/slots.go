package endpoint

import (
	"sync"

	"github.com/itigges22/atlas-proxy/internal/session"
)

// slotTable remembers which session uses each engine slot, so that a session finds its prompt cache again.
type slotTable struct {
	mu    sync.Mutex
	slots []slotUse // One entry for each engine slot.
	uses  int       // Counts the agent requests, in place of a clock.

	files sync.Mutex // Held while a request uses the files of the saved starts.

	saveFailed bool // One failed save stops new files until the next start. The mutex files protects it.
}

type slotUse struct {
	session session.Key
	last    int    // The value of uses at the last agent request. Zero: no session used the slot.
	partOne string // Part 1 of the last agent request in the slot. Empty: not known.
}

// take gives the slot that the session holds. A session with no slot takes the least recently used one, and held is false.
func (t *slotTable) take(key session.Key) (slot int, held bool) {
	t.mu.Lock()
	defer t.mu.Unlock()
	slot = t.oldest()
	for i, use := range t.slots {
		if use.last > 0 && use.session == key {
			slot, held = i, true
		}
	}
	t.uses++
	t.slots[slot].session, t.slots[slot].last = key, t.uses
	return slot, held
}

// setPartOne records Part 1 of the request that goes to the slot, and tells if the slot already holds it.
// shortcut: the table does not see the requests of the V3 service and of plain chat, which can use a slot too.
// A wrong entry costs a new session only its saved start. Read the slots of the engine when this occurs often.
func (t *slotTable) setPartOne(slot int, partOne string) (same bool) {
	t.mu.Lock()
	defer t.mu.Unlock()
	same = t.slots[slot].partOne == partOne
	t.slots[slot].partOne = partOne
	return same
}

// leastRecentlyUsed gives the slot for a title, and tells if a session holds it. The title replaces Part 1 in the slot,
// and the session keeps its slot.
func (t *slotTable) leastRecentlyUsed() (slot int, held bool) {
	t.mu.Lock()
	defer t.mu.Unlock()
	slot = t.oldest()
	t.slots[slot].partOne = ""
	return slot, t.slots[slot].last > 0
}

// oldest gives the lowest number when slots are equal. The caller holds the lock.
func (t *slotTable) oldest() int {
	slot := 0
	for i, use := range t.slots {
		if use.last < t.slots[slot].last {
			slot = i
		}
	}
	return slot
}
