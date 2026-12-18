package openai

import (
	"context"
	"fmt"
	"net/http"
)

// Progress names the current stage and carries one live reasoning fragment.
// Give each candidate and repair a distinct positive number. Zero denotes a
// stage outside a candidate. Leave Reasoning empty for private draft tokens.
// Private progress within the same stage preserves the idle update schedule.
type Progress struct {
	Stage     string
	Candidate int
	Reasoning string
}

func (p Progress) label() string {
	if p.Candidate == 0 {
		return p.Stage
	}
	return fmt.Sprintf("%s (candidate %d)", p.Stage, p.Candidate)
}

// SelectedReply contains only the chosen output. Keep tool argument fragments
// in engine order with their original tool indices.
type SelectedReply struct {
	Candidate          int
	Content            *string
	ToolCalls          []ToolCallDelta
	FinishReason       string
	Usage              Usage
	HasCompletionCount bool // The engine supplied a count, including an explicit zero.
	CachedTokens       *int // The engine's timings.cache_n. The client does not get it.
}

// WriteManaged sends progress while produce chooses a reply. produce must
// stop engine work when ctx ends. Its return transfers the reply to the writer.
// WriteManaged waits for produce to return if it was started.
func (s Stream) WriteManaged(ctx context.Context, w http.ResponseWriter, thinking bool,
	produce func(context.Context, func(Progress) error) (SelectedReply, error),
) error {
	return s.run(ctx, w, "waiting for engine", nil, func(ctx context.Context, send sendEvent) (streamEvent, error) {
		reply, err := produce(ctx, func(p Progress) error {
			if !thinking {
				p.Reasoning = ""
			}
			return send(streamEvent{progress: p})
		})
		return streamEvent{selected: &reply}, err
	})
}

func (out *streamWriter) writeProgress(p Progress) (bool, error) {
	stageChanged := p.Stage != out.stage.Stage || p.Candidate != out.stage.Candidate
	if stageChanged {
		out.stage = Progress{Stage: p.Stage, Candidate: p.Candidate}
		if err := out.status(p.label()); err != nil {
			return false, err
		}
	}
	if p.Reasoning != "" {
		return true, out.delta(Delta{ReasoningContent: p.Reasoning})
	}
	return stageChanged, nil
}

func (out *streamWriter) writeSelected(reply SelectedReply) error {
	selected := Progress{Stage: "selected", Candidate: reply.Candidate}
	if err := out.status(selected.label()); err != nil {
		return err
	}
	if err := out.delta(Delta{Role: "assistant", Content: reply.Content}); err != nil {
		return err
	}
	for _, call := range reply.ToolCalls {
		if err := out.delta(Delta{ToolCalls: []ToolCallDelta{call}}); err != nil {
			return err
		}
	}
	if err := out.chunk([]ChunkChoice{{FinishReason: &reply.FinishReason}}, nil); err != nil {
		return err
	}
	if out.Options != nil && out.Options.IncludeUsage {
		if err := out.chunk([]ChunkChoice{}, &reply.Usage); err != nil {
			return err
		}
	}
	return out.frame([]byte("data: [DONE]\n\n"))
}
