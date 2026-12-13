package endpoint

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"sync/atomic"
	"time"

	"github.com/itigges22/atlas-proxy/internal/gates"
)

const (
	// silentTokenLimit is the number of generated tokens without a stream chunk that stops a reply.
	silentTokenLimit = 1000
	// silentPollInterval is the time between two slot requests. It does not stop a reply.
	silentPollInterval = 2 * time.Second
)

// silentFailure is a loop failure, so the repair of a silent reply uses the loop repair path.
func silentFailure() *gates.Failure {
	return &gates.Failure{Check: "loop", Reason: fmt.Sprintf("the reply had no text for %d tokens", silentTokenLimit)}
}

// watchSilence reads the token count of the engine while a streamed reply is read. A silent reply is a run
// of empty thinking parts: the engine generates tokens and sends no chunk for them. When the engine has
// generated silentTokenLimit tokens more than the delivered chunks, watchSilence calls cut.
// The caller calls stop after the read. stop gives the generated tokens of a cut reply, or 0.
// With more than one engine slot, the check reads the slot that body names in id_slot.
// The count of a slot is the count of this reply. The engine sends the headers of a streamed reply
// only when the slot starts this request, and it sets the count to 0 when it releases the slot. The read
// starts after the headers, so a request that waits in the engine queue has no check.
// docs/reports/4.0/silent-reply-replay.md gives the run. Do the run again when the engine commit changes.
func (run *formRun) watchSilence(ctx context.Context, body []byte, delivered *atomic.Int64, cut func()) (stop func() int) {
	if !run.SilentChecks {
		return func() int { return 0 }
	}
	slot := anySlot
	if run.EngineSlots > 1 {
		var named struct {
			Slot *int `json:"id_slot"`
		}
		if json.Unmarshal(body, &named) != nil || named.Slot == nil || *named.Slot < 0 {
			// shortcut: an engine call with no id_slot on an engine with more than one slot has no check,
			// because GET /slots does not tell which slot generates its reply; name a slot for such calls
			// when they need the check.
			run.Logger.Info("silent check inactive", "request_id", run.id, "cause", "the engine call names no slot")
			return func() int { return 0 }
		}
		slot = *named.Slot
	}
	ctx, cancel := context.WithCancel(ctx)
	generated := make(chan int, 1)
	go func() { generated <- run.pollSilence(ctx, slot, delivered, cut) }()
	return func() int {
		cancel()
		return <-generated
	}
}

// pollSilence returns the generated tokens after it cut a silent reply. It returns 0 when the read ended
// first or when the engine gave no token count.
func (run *formRun) pollSilence(ctx context.Context, slot int, delivered *atomic.Int64, cut func()) int {
	ticker := time.NewTicker(silentPollInterval)
	defer ticker.Stop()
	for {
		select {
		case <-ctx.Done():
			return 0
		case <-ticker.C:
		}
		decoded, err := run.decodedTokens(ctx, slot)
		if ctx.Err() != nil {
			return 0
		}
		if err != nil {
			run.Logger.Info("silent check inactive", "request_id", run.id, "cause", err.Error())
			return 0
		}
		if decoded-int(delivered.Load()) >= silentTokenLimit {
			cut()
			return decoded
		}
	}
}

// anySlot is the slot number of a call to an engine with one slot: the check reads the slot that is processing.
const anySlot = -1

// decodedTokens asks the engine how many tokens the slot has generated for its reply.
// The slot must be processing. With anySlot, it is the first slot that is processing.
func (run *formRun) decodedTokens(ctx context.Context, slot int) (int, error) {
	resp, err := run.engineRequest(ctx, http.MethodGet, "/slots", nil)
	if err != nil {
		return 0, errors.New("the slot request failed")
	}
	defer func() { _ = resp.Body.Close() }()
	if resp.StatusCode != http.StatusOK {
		return 0, fmt.Errorf("the slot request returned status %d", resp.StatusCode)
	}
	var slots []struct {
		ID         int  `json:"id"`
		Processing bool `json:"is_processing"`
		NextToken  []struct {
			Decoded int `json:"n_decoded"`
		} `json:"next_token"`
	}
	if json.NewDecoder(resp.Body).Decode(&slots) != nil {
		return 0, errors.New("the slot reply is not a list of slots")
	}
	for _, s := range slots {
		if (slot == anySlot || s.ID == slot) && s.Processing && len(s.NextToken) > 0 {
			return s.NextToken[0].Decoded, nil
		}
	}
	return 0, errors.New("the slot of the reply is not processing")
}
