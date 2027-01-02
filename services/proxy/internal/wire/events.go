// Package wire holds the envelope of the /events stream and of the saved turns. It
// depends on nothing else in the proxy.
package wire

import (
	"crypto/rand"
	"encoding/hex"
	"fmt"
	"time"
)

// Envelope carries a live event or one event in a saved turn.
// The public contract is in internal/events/debug_format.schema.json.
type Envelope struct {
	EventID    string                 `json:"event_id"`
	Timestamp  float64                `json:"timestamp"`
	Type       string                 `json:"type"`
	Stage      string                 `json:"stage"`
	Payload    map[string]interface{} `json:"payload"`
	DurationMS int64                  `json:"duration_ms,omitempty"`
}

// Event types on the broker.
const (
	EvtStageStart = "stage_start"
	EvtStageEnd   = "stage_end"
	EvtToolCall   = "tool_call"
	EvtToolResult = "tool_result"
	EvtMetric     = "metric"
	EvtError      = "error"
	EvtDone       = "done"
)

// NewEventID returns a short, log-readable, session-unique id. Same format
// as the Python helper: "evt_" + 8 hex chars.
func NewEventID() string {
	var b [4]byte
	if _, err := rand.Read(b[:]); err != nil {
		// fall back to time-based to never block — collisions are not a
		// correctness concern (event_ids are display/log identifiers)
		return fmt.Sprintf("evt_%08x", time.Now().UnixNano()&0xffffffff)
	}
	return "evt_" + hex.EncodeToString(b[:])
}

// NewEnvelope builds a well-formed envelope with sensible defaults.
func NewEnvelope(typ, stage string, payload map[string]interface{}) Envelope {
	if payload == nil {
		payload = map[string]interface{}{}
	}
	return Envelope{
		EventID:   NewEventID(),
		Timestamp: float64(time.Now().UnixNano()) / 1e9,
		Type:      typ,
		Stage:     stage,
		Payload:   payload,
	}
}
