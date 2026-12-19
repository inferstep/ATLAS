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
	finish     string    // The finish reason of the last engine reply.
	unmeasured bool      // A generation of the checked path has no reported usage.
	firstToken time.Time // When the first chunk with model text went to the client writer. Zero when none did.
	reused     *int      // The sum of timings.cache_n over the engine generations of the request.
	unreused   bool      // A generation reported no timings.cache_n.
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
	r.addReused(reply.CachedTokens)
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

// failedGeneration notes a generation of the checked path that gave no reply, so it gave no timings.cache_n.
func (r *requestRecord) failedGeneration() {
	if r == nil {
		return
	}
	r.mu.Lock()
	defer r.mu.Unlock()
	r.unreused = true
}

// addReused adds the timings.cache_n of one generation. The caller holds r.mu.
func (r *requestRecord) addReused(cached *int) {
	if cached == nil {
		r.unreused = true
		return
	}
	sum := *cached
	if r.reused != nil {
		sum += *r.reused
	}
	r.reused = &sum
}

// delivered keeps the time at which the checked path gave its selected reply to the client writer.
// A reply without content and without tool calls has no model text.
func (r *requestRecord) delivered(at time.Time, reply openai.SelectedReply) {
	if r == nil || (len(reply.ToolCalls) == 0 && (reply.Content == nil || *reply.Content == "")) {
		return
	}
	r.mu.Lock()
	defer r.mu.Unlock()
	r.firstToken = at
}

// observedChoice is the part of a choice of a forwarded engine reply that the record reads.
type observedChoice struct {
	FinishReason string `json:"finish_reason"`
	Delta        struct {
		Content          string            `json:"content"`
		ReasoningContent string            `json:"reasoning_content"`
		ToolCalls        []json.RawMessage `json:"tool_calls"`
	} `json:"delta"`
}

// hasText is true for a delta with model text. A role-only delta and an empty content string have none.
func (c observedChoice) hasText() bool {
	return c.Delta.Content != "" || c.Delta.ReasoningContent != "" || len(c.Delta.ToolCalls) > 0
}

// observe reads the finish reason, the usage and timings.cache_n in one JSON object of a forwarded engine reply.
// In a streamed reply, it keeps the time of the first chunk with model text. A complete reply has no delta.
func (r *requestRecord) observe(fields map[string]json.RawMessage) {
	if r == nil {
		return
	}
	var choices []observedChoice
	var usage openai.ReportedUsage
	var timings openai.Timings
	r.mu.Lock()
	defer r.mu.Unlock()
	if json.Unmarshal(fields["choices"], &choices) == nil {
		for _, choice := range choices {
			if choice.FinishReason != "" {
				r.finish = choice.FinishReason
			}
			if choice.hasText() && r.firstToken.IsZero() {
				r.firstToken = time.Now()
			}
		}
	}
	// The forward path makes one generation. The last report counts.
	if json.Unmarshal(fields["timings"], &timings) == nil && timings.CacheN != nil {
		r.reused = timings.CacheN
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
	if !r.firstToken.IsZero() {
		ms := r.firstToken.Sub(r.started).Milliseconds()
		saved.FirstTokenMS = &ms
	}
	if !r.unreused {
		saved.ReusedPromptTokens = r.reused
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
