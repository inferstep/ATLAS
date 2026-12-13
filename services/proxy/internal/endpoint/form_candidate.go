package endpoint

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"sync"
	"sync/atomic"

	"github.com/itigges22/atlas-proxy/internal/gates"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

type formCandidate struct {
	message      openai.AssistantReply
	selected     openai.SelectedReply
	complete     []byte
	missingIndex int
	loop         *gates.Failure
}

var errLoopCut = errors.New("a loop check stopped the reply")

// cutOnLoop keeps the failure of a loop check and stops the read when there is one.
func (c *formCandidate) cutOnLoop(failure *gates.Failure) error {
	if c.loop = failure; failure != nil {
		return errLoopCut
	}
	return nil
}

// silenceWatch starts the silent check of one streamed read. See formRun.watchSilence, which also gets the engine body.
type silenceWatch func(ctx context.Context, delivered *atomic.Int64, cut func()) (stop func() int)

func readCandidate(ctx context.Context, resp *http.Response, stream bool, reasoning func(string) error, loops *gates.LoopGate, watch silenceWatch) (c formCandidate, err error) {
	closeBody := sync.OnceValue(resp.Body.Close)
	stop := context.AfterFunc(ctx, func() { _ = closeBody() })
	defer func() { stop(); err = errors.Join(err, closeBody()) }()
	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		return c, openai.ErrEngineRejected
	}
	if stream {
		var chunks atomic.Int64 // The silent check reads the count while the read goes on.
		stopWatch := watch(ctx, &chunks, func() { _ = closeBody() })
		live := func(text string) error {
			chunks.Add(1)
			if err := c.cutOnLoop(loops.CheckReasoning(text)); err != nil {
				return err
			}
			return reasoning(text)
		}
		c.selected, err = openai.ReadSelected(resp.Body, live, func(delta openai.Delta) error {
			chunks.Add(1)
			return c.cutOnLoop(loops.CheckDelta(delta))
		})
		c.message, c.missingIndex = c.selected.Message()
		// shortcut: llama.cpp sends one token per chunk, so the chunks stand in for the usage the cut skipped;
		// count tokens another way when an engine joins tokens in one chunk.
		generated := int(chunks.Load())
		if silent := stopWatch(); silent > 0 && c.loop == nil {
			c.loop, generated = silentFailure(), silent // The engine gave the token count of a silent reply.
		}
		if c.loop != nil {
			c.selected.SetUsage(openai.ReportedUsage{CompletionTokens: &generated})
			// The cut reply has no finish reason. A client that gets it reads length, as for a loop that reaches the output limit.
			c.selected.FinishReason = "length"
			return c, nil // The deferred close stops the engine.
		}
		return c, err
	}
	c.complete, err = io.ReadAll(resp.Body)
	if err != nil {
		return c, fmt.Errorf("%w: %w", openai.ErrEngineStopped, err)
	}
	var reply struct {
		Choices []openai.Choice
		Usage   openai.ReportedUsage
	}
	if json.Unmarshal(c.complete, &reply) != nil || len(reply.Choices) != 1 || reply.Choices[0].FinishReason == "" {
		return c, errors.New("expected one finished engine reply")
	}
	choice := reply.Choices[0]
	c.message = choice.Message
	c.selected.FinishReason = choice.FinishReason
	c.selected.SetUsage(reply.Usage)
	c.loop = loops.CheckReply(c.message)
	return c, nil
}

func (c formCandidate) check(form gates.Form) ([]gates.Failure, error) {
	if c.loop != nil {
		return []gates.Failure{*c.loop}, nil
	}
	if c.complete == nil {
		return form.CheckStream(c.selected)
	}
	return form.Check(c.message, c.selected.FinishReason)
}

func (c *formCandidate) restoreIDs(original openai.AssistantReply) {
	for i, call := range original.ToolCalls {
		c.message.ToolCalls[i].ID = call.ID
	}
	seen := make(map[int]bool)
	for i, delta := range c.selected.ToolCalls {
		id := ""
		if !seen[delta.Index] {
			id = original.ToolCalls[delta.Index].ID
			seen[delta.Index] = true
		}
		c.selected.ToolCalls[i].ID = id
	}
	if c.complete != nil {
		var reply openai.Completion
		_ = json.Unmarshal(c.complete, &reply)
		reply.Choices[0].Message = c.message
		c.complete, _ = json.Marshal(reply)
	}
}

func (c formCandidate) record(turn *session.Turn) {
	content, _ := json.Marshal(c.message.Content)
	_ = turn.RecordReply(openai.Message{Role: "assistant", Content: content, ToolCalls: c.message.ToolCalls})
}
