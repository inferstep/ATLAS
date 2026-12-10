package openai

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"time"
)

const idleInterval = 15 * time.Second

// Stream supplies stable metadata for the chunks ATLAS creates.
type Stream struct {
	ID      string
	Model   string
	Created int64
	Options *StreamOptions
	clock   *streamClock
}

type streamClock struct {
	now   func() time.Time
	after func(time.Duration) <-chan time.Time
}

type streamEvent struct {
	progress Progress
	selected *SelectedReply
	raw      []byte
}

type sendEvent func(streamEvent) error

type streamResult struct {
	last streamEvent
	err  error
}

// Only the request goroutine writes to the client. A producer can block on
// engine input while the writer reports silence or detects a disconnect.
func (s Stream) run(ctx context.Context, w http.ResponseWriter, produce func(context.Context, sendEvent) (streamEvent, error)) error {
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	out := streamWriter{Stream: s, ctx: ctx, w: w, stage: Progress{Stage: "waiting for engine"}}
	w.Header().Set("Content-Type", "text/event-stream")
	if err := http.NewResponseController(w).Flush(); err != nil {
		return err
	}

	events := make(chan streamEvent)
	result := make(chan streamResult, 1)
	go func() {
		last, err := produce(ctx, func(event streamEvent) error {
			select {
			case events <- event:
				return nil
			case <-ctx.Done():
				return ctx.Err()
			}
		})
		result <- streamResult{last, err}
	}()
	return out.listen(events, result)
}

type streamWriter struct {
	Stream
	ctx   context.Context
	w     http.ResponseWriter
	stage Progress
}

func (out *streamWriter) listen(events <-chan streamEvent, result <-chan streamResult) error {
	clock := out.clock
	if clock == nil {
		clock = &streamClock{time.Now, time.After}
	}
	lastActivity := clock.now()
	nextIdle := lastActivity.Add(idleInterval)
	tick := clock.after(idleInterval)
	for {
		select {
		case <-out.ctx.Done():
			return out.ctx.Err()
		case end := <-result:
			return out.finish(end)
		case event := <-events:
			lastActivity = clock.now()
			nextIdle = lastActivity.Add(idleInterval)
			if err := out.writeEvent(event); err != nil {
				return err
			}
		case <-tick:
			now := clock.now()
			if !now.Before(nextIdle) {
				label := fmt.Sprintf("%s, %.0f s", out.stage.label(), now.Sub(lastActivity).Seconds())
				if err := out.status(label); err != nil {
					return err
				}
				nextIdle = now.Add(idleInterval)
			}
			tick = clock.after(nextIdle.Sub(clock.now()))
		}
	}
}

func (out *streamWriter) finish(end streamResult) error {
	if err := out.ctx.Err(); err != nil {
		return err
	}
	if end.err != nil {
		wireErr := ErrorResponse{Error: ErrorDetail{Message: end.err.Error(), Type: "server_error"}}
		return errors.Join(end.err, out.data(wireErr))
	}
	return out.writeEvent(end.last)
}

func (out *streamWriter) writeEvent(event streamEvent) error {
	switch {
	case event.raw != nil:
		return out.frame(event.raw)
	case event.selected != nil:
		return out.writeSelected(*event.selected)
	default:
		return out.writeProgress(event.progress)
	}
}

func (out *streamWriter) frame(frame []byte) error {
	if err := out.ctx.Err(); err != nil {
		return err
	}
	n, err := out.w.Write(frame)
	if err != nil {
		return err
	}
	if n != len(frame) {
		return io.ErrShortWrite
	}
	return http.NewResponseController(out.w).Flush()
}

func (out *streamWriter) data(value any) error {
	data, err := json.Marshal(value)
	if err != nil {
		return err
	}
	frame := append([]byte("data: "), data...)
	return out.frame(append(frame, '\n', '\n'))
}

func (out *streamWriter) chunk(choices []ChunkChoice, usage *Usage) error {
	chunk := Chunk{
		ID: out.ID, Object: "chat.completion.chunk", Model: out.Model,
		Created: out.Created, Choices: choices, Usage: usage,
	}
	if out.Options != nil && out.Options.IncludeUsage {
		// Requested usage is explicitly null until the engine counts arrive.
		return out.data(struct {
			Chunk
			Usage *Usage `json:"usage"`
		}{chunk, usage})
	}
	return out.data(chunk)
}

func (out *streamWriter) delta(delta Delta) error {
	return out.chunk([]ChunkChoice{{Delta: delta}}, nil)
}

func (out *streamWriter) status(label string) error {
	return out.delta(Delta{ReasoningContent: "\nATLAS: " + label + "\n"})
}
