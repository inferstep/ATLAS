package endpoint

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"sync"

	"github.com/itigges22/atlas-proxy/internal/gates"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

type formCandidate struct {
	message      openai.AssistantReply
	selected     openai.SelectedReply
	complete     []byte
	missingIndex int
}

func readCandidate(ctx context.Context, resp *http.Response, stream bool, reasoning func(string) error) (c formCandidate, err error) {
	closeBody := sync.OnceValue(resp.Body.Close)
	stop := context.AfterFunc(ctx, func() { _ = closeBody() })
	defer func() { stop(); err = errors.Join(err, closeBody()) }()
	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		return c, openai.ErrEngineRejected
	}
	if stream {
		c.selected, err = openai.ReadSelected(resp.Body, reasoning)
		c.message, c.missingIndex = c.selected.Message()
		return c, err
	}
	c.complete, err = io.ReadAll(resp.Body)
	if err != nil {
		return c, fmt.Errorf("%w: %w", openai.ErrEngineStopped, err)
	}
	var reply struct {
		Choices []openai.Choice
		Usage   openai.ReportedUsage
		Timings openai.Timings
	}
	if json.Unmarshal(c.complete, &reply) != nil || len(reply.Choices) != 1 || reply.Choices[0].FinishReason == "" {
		return c, errors.New("expected one finished engine reply")
	}
	choice := reply.Choices[0]
	c.message = choice.Message
	c.selected.FinishReason = choice.FinishReason
	c.selected.SetUsage(reply.Usage)
	c.selected.CachedTokens = reply.Timings.CacheN
	return c, nil
}

func (c formCandidate) check(form gates.Form) ([]gates.Failure, error) {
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
