package session

import (
	"encoding/json"
	"errors"
	"io/fs"
	"os"
	"path/filepath"

	"github.com/itigges22/atlas-proxy/internal/events"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/wire"
)

// The file "record" holds one line for each turn that ended, in the saved-turn form of
// internal/events/debug_format.schema.json. The requests of the open turn wait in "open-turn".
// Only the debug switch of the endpoint writes "requests": it holds the code of the user.
const (
	recordFile   = "record"
	openTurnFile = "open-turn"
	requestsFile = "requests"
)

// The outcomes of a saved turn. The endpoint has no verifier score, so it never writes "successful".
const (
	TurnNotVerified = "not_verified"
	TurnStopped     = "stopped"
	TurnFailed      = "failed"
)

// SavedRequest is one request of an agent turn, as the endpoint observed it.
type SavedRequest struct {
	ID        string          `json:"id"` // The X-Request-ID of the response.
	TaskID    string          `json:"task_id"`
	Level     int             `json:"level"`
	StartedAt float64         `json:"started_at"`
	EndedAt   float64         `json:"ended_at"`
	Outcome   string          `json:"outcome"`
	Events    []wire.Envelope `json:"events"`          // The stage and check records of the request, in time order.
	Usage     *openai.Usage   `json:"usage,omitempty"` // nil unless the engine reported the usage of each generation.
	// With the debug switch: each body that the endpoint sent to the engine. They go to the file "requests".
	EngineRequests []json.RawMessage `json:"-"`
	Captured       bool              `json:"captured,omitempty"` // SaveRequest sets it when it wrote EngineRequests.
}

type span struct {
	ID        string  `json:"id"`
	ParentID  string  `json:"parent_id"`
	StartedAt float64 `json:"started_at"`
	EndedAt   float64 `json:"ended_at"`
}

type turnRecord struct {
	FormatVersion int             `json:"format_version"`
	SessionID     string          `json:"session_id"`
	TaskID        string          `json:"task_id"`
	TurnID        string          `json:"turn_id"`
	Level         int             `json:"level"`
	Span          span            `json:"span"`
	Events        []wire.Envelope `json:"events"`
	Summary       turnSummary     `json:"summary"`
	Debug         *turnDebug      `json:"debug,omitempty"`
}

type turnSummary struct {
	Outcome          string `json:"outcome"`
	PromptTokens     *int   `json:"prompt_tokens,omitempty"`
	CompletionTokens *int   `json:"completion_tokens,omitempty"`
}

type turnDebug struct {
	RequestFile string `json:"request_file"`
}

type engineRequest struct {
	TurnID    string          `json:"turn_id"`
	RequestID string          `json:"request_id"`
	Body      json.RawMessage `json:"body"`
}

// SaveRequest adds the request to the open turn of the session. An end outcome writes the turn to the record.
// A request of a new task first writes the open turn of the earlier task as stopped.
// Without storage it does nothing, so the reply to the client does not change.
func (t *Turn) SaveRequest(request SavedRequest, end string) {
	if t.dir == "" {
		return
	}
	if err := t.saveRequest(request, end); err != nil {
		t.storageFailed()
	}
}

func (t *Turn) saveRequest(request SavedRequest, end string) error {
	openPath := filepath.Join(t.dir, openTurnFile)
	open, err := readLog[SavedRequest](openPath)
	if err != nil {
		return err
	}
	if len(open) > 0 && open[0].TaskID != request.TaskID {
		if err := t.saveTurn(open, TurnStopped); err != nil {
			return err
		}
		open = nil
	}
	turnID := request.ID
	if len(open) > 0 {
		turnID = open[0].ID
	}
	bodies := make([]engineRequest, len(request.EngineRequests))
	for i, body := range request.EngineRequests {
		bodies[i] = engineRequest{TurnID: turnID, RequestID: request.ID, Body: body}
	}
	if err := appendCreating(filepath.Join(t.dir, requestsFile), bodies); err != nil {
		return err
	}
	request.Captured = len(bodies) > 0
	if end == "" {
		return appendCreating(openPath, []SavedRequest{request})
	}
	return t.saveTurn(append(open, request), end)
}

// saveTurn writes the line before it removes the open turn, so that a crash can repeat a turn but not lose it.
func (t *Turn) saveTurn(requests []SavedRequest, outcome string) error {
	line := []turnRecord{turnLine(filepath.Base(t.dir), requests, outcome)}
	if err := appendCreating(filepath.Join(t.dir, recordFile), line); err != nil {
		return err
	}
	if err := os.Remove(filepath.Join(t.dir, openTurnFile)); err != nil && !errors.Is(err, fs.ErrNotExist) {
		return err
	}
	return nil
}

// turnLine names the turn after its first request. The token counts are present only when each request reported them.
func turnLine(sessionID string, requests []SavedRequest, outcome string) turnRecord {
	first, last := requests[0], requests[len(requests)-1]
	turn := span{ID: first.ID + "/turn", ParentID: first.TaskID, StartedAt: first.StartedAt, EndedAt: last.EndedAt}
	line := turnRecord{
		FormatVersion: events.FormatVersion(), SessionID: sessionID, TaskID: first.TaskID, TurnID: first.ID,
		Level: first.Level, Span: turn, Events: []wire.Envelope{}, Summary: turnSummary{Outcome: outcome},
	}
	var prompt, completion int
	measured := true
	for _, request := range requests {
		line.Events = append(line.Events, request.Events...)
		line.Events = append(line.Events, requestEvent(request, turn.ID))
		if request.Captured {
			line.Debug = &turnDebug{RequestFile: requestsFile}
		}
		if request.Usage == nil {
			measured = false
			continue
		}
		prompt += request.Usage.PromptTokens
		completion += request.Usage.CompletionTokens
	}
	if measured {
		line.Summary.PromptTokens, line.Summary.CompletionTokens = &prompt, &completion
	}
	return line
}

// requestEvent is the record of one POST. It ends after the stages of the request.
func requestEvent(request SavedRequest, parent string) wire.Envelope {
	event := wire.NewEnvelope(wire.EvtStageEnd, "request", map[string]interface{}{
		"record_type": "request",
		"outcome":     request.Outcome,
		"span":        span{ID: request.ID, ParentID: parent, StartedAt: request.StartedAt, EndedAt: request.EndedAt},
	})
	event.Timestamp = request.EndedAt
	event.DurationMS = int64((request.EndedAt - request.StartedAt) * 1000)
	return event
}

// appendCreating appends to a file of the record. The first record creates the file.
// The other logs of the session do not use it: there, a missing file is a storage failure.
func appendCreating[T any](path string, records []T) error {
	if len(records) == 0 {
		return nil
	}
	file, err := openLog(path, os.O_CREATE|os.O_WRONLY)
	if err != nil {
		return err
	}
	if err := file.Close(); err != nil {
		return err
	}
	return appendRecords(path, records)
}
