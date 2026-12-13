package endpoint

import (
	"encoding/json"
	"fmt"
	"sync"
	"time"

	"github.com/itigges22/atlas-proxy/internal/events"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/internal/wire"
)

// requestRecord collects what one agent request adds to the record of its session.
// A stream producer and the handler can both add to it, so each method locks.
// A nil record ignores each call: requests without tools are not in the record.
type requestRecord struct {
	mu         sync.Mutex
	started    time.Time
	saved      session.SavedRequest
	finish     string // The finish reason of the last engine reply.
	unmeasured bool   // A generation of the checked path has no reported usage.
}

func newRequestRecord(id string, messages []openai.Message, clientRows []string) *requestRecord {
	task := fmt.Sprintf("task-%d", taskHistory(messages, clientRows).Task)
	return &requestRecord{started: time.Now(), saved: session.SavedRequest{ID: id, TaskID: task}}
}

func (r *requestRecord) add(event wire.Envelope) {
	if r == nil {
		return
	}
	r.mu.Lock()
	defer r.mu.Unlock()
	r.saved.Events = append(r.saved.Events, event)
}

// setOutcome keeps the outcome of the request: the outcome of the engine stage or of the checks.
func (r *requestRecord) setOutcome(outcome string) {
	if r == nil {
		return
	}
	r.mu.Lock()
	defer r.mu.Unlock()
	r.saved.Outcome = outcome
}

// setFinish keeps the finish reason of the delivered reply when it is not the last engine reply.
func (r *requestRecord) setFinish(finish string) {
	if r == nil {
		return
	}
	r.mu.Lock()
	defer r.mu.Unlock()
	r.finish = finish
}

// setLevel keeps the level at which the request delivered its reply.
func (r *requestRecord) setLevel(level int) {
	if r == nil {
		return
	}
	r.mu.Lock()
	defer r.mu.Unlock()
	r.saved.Level = level
}

// check sends one record of the checked path to the live event stream and keeps it for the saved turn.
func (r *requestRecord) check(stage string, payload map[string]interface{}) {
	event := wire.NewEnvelope(wire.EvtMetric, stage, payload)
	events.Emit(event)
	r.add(event)
}

func candidateID(number int) string { return fmt.Sprintf("c%d", number) }

// candidate records one generation of the checked path. It has no p: the endpoint has no verifier yet.
func (r *requestRecord) candidate(reply openai.SelectedReply) {
	r.check("generation", map[string]interface{}{"record_type": "candidate", "candidate_id": candidateID(reply.Candidate)})
	if r == nil {
		return
	}
	r.mu.Lock()
	defer r.mu.Unlock()
	r.finish = reply.FinishReason
	// A loop cut counts its chunks as completion tokens, but it has no prompt count.
	if !reply.HasCompletionCount || reply.Usage.PromptTokens == 0 {
		r.unmeasured = true
		return
	}
	if r.saved.Usage == nil {
		r.saved.Usage = &openai.Usage{}
	}
	r.saved.Usage.PromptTokens += reply.Usage.PromptTokens
	r.saved.Usage.CompletionTokens += reply.Usage.CompletionTokens
}

// observe reads the finish reason and the usage in one JSON object of a forwarded engine reply.
func (r *requestRecord) observe(fields map[string]json.RawMessage) {
	if r == nil {
		return
	}
	var choices []struct {
		FinishReason string `json:"finish_reason"`
	}
	var usage openai.ReportedUsage
	r.mu.Lock()
	defer r.mu.Unlock()
	if json.Unmarshal(fields["choices"], &choices) == nil {
		for _, choice := range choices {
			if choice.FinishReason != "" {
				r.finish = choice.FinishReason
			}
		}
	}
	if json.Unmarshal(fields["usage"], &usage) == nil && usage.CompletionTokens != nil {
		r.saved.Usage = &openai.Usage{PromptTokens: usage.PromptTokens, CompletionTokens: *usage.CompletionTokens}
	}
}

func (r *requestRecord) captureEngineRequest(body []byte) {
	if r == nil {
		return
	}
	r.mu.Lock()
	defer r.mu.Unlock()
	r.saved.EngineRequests = append(r.saved.EngineRequests, body)
}

// save adds the request to the record of its session. The caller must still hold the session.
func (r *requestRecord) save(turn *session.Turn) {
	if r == nil || turn == nil {
		return
	}
	r.mu.Lock()
	defer r.mu.Unlock()
	saved := r.ended()
	turn.SaveRequest(saved, turnEnd(saved.Outcome, r.finish))
}

// saveWithoutSession saves a request that ended before it held its session, as a turn of its own.
func (r *requestRecord) saveWithoutSession(store *session.Store, key session.Key) {
	if r == nil {
		return
	}
	r.mu.Lock()
	defer r.mu.Unlock()
	saved := r.ended()
	store.SaveWaitingRequest(key, saved, turnEnd(saved.Outcome, ""))
}

// ended gives the request with its times. The caller holds r.mu.
func (r *requestRecord) ended() session.SavedRequest {
	saved := r.saved
	saved.StartedAt = float64(r.started.UnixNano()) / 1e9
	saved.EndedAt = float64(time.Now().UnixNano()) / 1e9
	if r.unmeasured {
		saved.Usage = nil
	}
	return saved
}

// turnEnd gives the outcome that ends the turn, or "" when a reply with tool calls keeps the turn open.
func turnEnd(outcome, finish string) string {
	switch outcome {
	case "complete", "unrepaired":
		if finish == "tool_calls" {
			return ""
		}
		return session.TurnNotVerified
	case "client_gone":
		return session.TurnStopped
	default:
		return session.TurnFailed
	}
}
