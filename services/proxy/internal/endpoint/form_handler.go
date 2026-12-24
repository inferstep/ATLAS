package endpoint

import (
	"bytes"
	"context"
	"net/http"
	"time"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/internal/transcript"
)

func (h ChatCompletions) serveChecked(ctx context.Context, w http.ResponseWriter, id string, key session.Key, request openai.Request,
	fields *chatFields, body []byte, started time.Time) {
	// At Level 0 the engine gets the client body, without cleanup, masking and checks.
	cleaned := editHistory(fields.Messages, body, openai.CleanHistory)
	form, err := parseFormRequest(cleaned, h.FormChecks)
	if err != nil {
		h.levelDown(id, "form", 1)
		fields.passThrough = true
		h.forwardSession(ctx, w, id, key, request, fields, body, started)
		return
	}
	// Masking runs before the session wait, unlike the plain path. A managed stream starts before the wait,
	// so a masking fault after the wait could not give the client the engine reply unchanged at Level 0.
	sent, ok := h.engineBody(ctx, id, fields, form.initial(cleaned, fields.Stream))
	if !ok {
		fields.passThrough = true
		h.forwardSession(ctx, w, id, key, request, fields, body, started)
		return
	}
	h.record.setLevel(1)
	run := formRun{ChatCompletions: h, request: form, id: id, fields: fields, clientBody: body, stream: fields.Stream,
		history: taskHistory(fields.Messages, h.Sessions.ClientRows())}
	defer func() {
		if run.turn != nil {
			run.endTurn(id, started, run.turn)
			run.turn.Close()
		}
	}()
	acquire := func(ctx context.Context) error {
		var err error
		run.turn, err = h.Sessions.BeginRequest(ctx, session.AgentTurn, key, request)
		if err == nil {
			run.turn.RecordUserFacts()
			fields.carried, fields.turn = carriedMessages(run.turn), run.turn
			h.recordStage(id, "session_wait", started, "acquired", nil)
		}
		return err
	}
	stream := openai.Stream{ID: id, Model: fields.Model, Created: started.Unix(), Options: fields.StreamOptions}
	if fields.Stream {
		switch h.readiness(ctx) {
		case http.StatusOK:
			run.writeStream(ctx, w, stream, sent, nil, acquire)
			// The client went away before or while the request waited for its session.
			if run.turn == nil {
				h.endWithoutSession(id, key, started, "client_gone")
			}
			return
		case http.StatusMethodNotAllowed, http.StatusNotFound:
			// Older engines expose readiness only through the status of the chat request.
		default:
			run.unavailable(ctx, w, key, request, started)
			return
		}
	}
	if err := acquire(ctx); err != nil {
		h.endWithoutSession(id, key, started, "client_gone")
		return
	}
	run.preflight(ctx, w, stream, h.withCompiledPrompt(ctx, id, fields, sent))
}

// editHistory removes text of ATLAS that the client sent back. clean gives one message without that text and reports a change.
// It changes messages in place, so that the session store and the transcript read the cleaned history.
// It returns the body for the engine: body itself when no message changed or when body does not decode.
func editHistory(messages []openai.Message, body []byte, clean func(openai.Message) (openai.Message, bool)) []byte {
	changed := make(map[int]openai.Message)
	for i, message := range messages {
		if cleaned, ok := clean(message); ok {
			changed[i] = cleaned
		}
	}
	if len(changed) == 0 {
		return body
	}
	request, err := decodeChat(body)
	if err != nil || len(request.messages) != len(messages) {
		return body
	}
	for i, cleaned := range changed {
		if cleaned.ReasoningContent != messages[i].ReasoningContent {
			request.messages[i]["reasoning_content"] = encodeJSON(cleaned.ReasoningContent)
		}
		if !bytes.Equal(cleaned.Content, messages[i].Content) {
			request.messages[i]["content"] = cleaned.Content
		}
		messages[i] = cleaned
	}
	return request.encode()
}

// unavailable answers a stream when the readiness check of the engine fails. As on the plain path,
// a free session saves the failed turn, and a busy session does not hold the client in the queue.
func (run *formRun) unavailable(ctx context.Context, w http.ResponseWriter, key session.Key, request openai.Request, started time.Time) {
	if ctx.Err() != nil {
		run.endWithoutSession(run.id, key, started, "client_gone")
		return
	}
	if run.turn, _ = run.Sessions.TryBeginRequest(key, request); run.turn == nil {
		run.endWithoutSession(run.id, key, started, "engine_unavailable")
		engineUnavailable(w)
		return
	}
	run.recordStage(run.id, "session_wait", started, "acquired", nil)
	run.turn.RecordUserFacts()
	run.record.setOutcome("engine_unavailable")
	engineUnavailable(w)
}

func (run *formRun) preflight(ctx context.Context, w http.ResponseWriter, stream openai.Stream, body []byte) {
	first, err := run.callEngine(ctx, body)
	if err != nil {
		run.record.setOutcome("client_gone")
		if ctx.Err() == nil {
			run.record.setOutcome("engine_unavailable")
			engineUnavailable(w)
		}
		return
	}
	if first.StatusCode < 200 || first.StatusCode >= 300 {
		run.record.setOutcome("engine_rejected")
		defer func() { _ = first.Body.Close() }()
		if copyComplete(w, first, nil) != nil {
			panic(http.ErrAbortHandler)
		}
		return
	}
	if run.stream {
		run.writeStream(ctx, w, stream, body, first, nil)
		return
	}
	selected, err := run.selectReply(ctx, body, first)
	// A client that left before the write gets no reply.
	if err == nil {
		err = ctx.Err()
	}
	if err == nil {
		w.Header().Set("Content-Type", "application/json")
		_, err = w.Write(run.withNote(selected).complete)
		if err == nil {
			selected.record(run.turn)
		}
	} else if ctx.Err() == nil {
		writeError(w, http.StatusBadGateway, "server_error", err.Error())
	}
	run.logOutcome(ctx, err)
}

func (run *formRun) writeStream(ctx context.Context, w http.ResponseWriter, stream openai.Stream, body []byte,
	first *http.Response, acquire func(context.Context) error,
) {
	var chosen formCandidate
	var selectedAt time.Time
	if first != nil {
		// A failed header flush can prevent the producer from taking the preflighted response.
		defer func() {
			if first != nil {
				_ = first.Body.Close()
			}
		}()
	}
	err := stream.WriteManaged(ctx, w, run.request.thinking, func(ctx context.Context, report func(openai.Progress) error) (openai.SelectedReply, error) {
		run.report = report
		if acquire != nil {
			if err := run.progress("waiting for session", 0, ""); err != nil {
				return openai.SelectedReply{}, err
			}
			if err := acquire(ctx); err != nil {
				return openai.SelectedReply{}, err
			}
			body = run.withCompiledPrompt(ctx, run.id, run.fields, body)
		}
		var err error
		chosen, err = run.selectReply(ctx, body, first)
		selectedAt = time.Now()
		first = nil
		return run.withNote(chosen).selected, err
	})
	if err == nil {
		chosen.record(run.turn)
		run.record.delivered(selectedAt, chosen.selected)
	}
	run.logOutcome(ctx, err)
}

func (run *formRun) logOutcome(ctx context.Context, err error) {
	repairs := 0
	if run.turn != nil {
		repairs = run.turn.RepairCount
	}
	// A client may close the connection directly after a complete reply.
	if err != nil && ctx.Err() != nil {
		err = ctx.Err()
	}
	outcome := streamOutcome(err)
	if err == nil && run.unrepaired {
		outcome = "unrepaired"
	}
	run.record.setOutcome(outcome)
	run.Logger.Info("form outcome", "request_id", run.id, "repairs", repairs, "outcome", outcome)
}

// taskHistory starts a task at each typed user row. A row that the client writes itself starts no task.
func taskHistory(messages []openai.Message, clientRows []string) transcript.Transcript {
	origins := make(map[int]transcript.UserOrigin)
	for i, message := range messages {
		if transcript.ClientWritten(message, clientRows) {
			origins[i] = transcript.Client
		} else if message.Role == "user" {
			origins[i] = transcript.Typed
		}
	}
	return transcript.Derive(messages, transcript.AgentTurn, origins)
}
