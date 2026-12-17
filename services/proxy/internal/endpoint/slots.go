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
}

type slotUse struct {
	session session.Key
	last    int // The value of uses at the last agent request. Zero: no session used the slot.
}

// take gives the slot that the session holds. A session with no slot takes the least recently used one.
func (t *slotTable) take(key session.Key) int {
	t.mu.Lock()
	defer t.mu.Unlock()
	slot := t.oldest()
	for i, use := range t.slots {
		if use.last > 0 && use.session == key {
			slot = i
		}
	}
	t.uses++
	t.slots[slot] = slotUse{session: key, last: t.uses}
	return slot
}

// leastRecentlyUsed gives the slot for a title, and tells if a session holds it. It does not change the table.
func (t *slotTable) leastRecentlyUsed() (slot int, held bool) {
	t.mu.Lock()
	defer t.mu.Unlock()
	slot = t.oldest()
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
