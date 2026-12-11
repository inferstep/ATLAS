package openai

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"sync"
	"time"
)

// ErrClientWrite identifies a failed write or flush to the streaming client.
var ErrClientWrite = errors.New("client stream write failed")

const idleInterval = 15 * time.Second

// Stream supplies stable metadata for the chunks ATLAS creates.
type Stream struct {
	ID            string
	Model         string
	Created       int64
	Options       *StreamOptions
	RecordTimings func(json.RawMessage) // Optional observer of the engine's timing object in forwarded events.
	clock         *streamClock
}

type streamClock struct {
	now   func() time.Time
	after func(time.Duration) <-chan time.Time
}

type streamEvent struct {
	progress   Progress
	selected   *SelectedReply
	raw        []byte
	rawHasData bool
	clientErr  string // Optional error message for the client. Empty uses the error's own text.
}

type sendEvent func(streamEvent) error

type streamResult struct {
	last streamEvent
	err  error
}

// Only the request goroutine writes to the client. A producer can block on
// engine input while the writer reports silence or detects a disconnect.
func (s Stream) run(ctx context.Context, w http.ResponseWriter, stage string, closeBody func() error,
	produce func(context.Context, sendEvent) (streamEvent, error),
) (err error) {
	ctx, cancel := context.WithCancel(ctx)
	var producer sync.WaitGroup
	defer func() {
		cancel()
		if closeBody != nil {
			// Closing the body unblocks a producer that is waiting in Read.
			err = errors.Join(err, closeBody())
		}
		producer.Wait()
	}()
	out := streamWriter{Stream: s, ctx: ctx, w: w, stage: Progress{Stage: stage}}
	w.Header().Set("Content-Type", "text/event-stream")
	if err := http.NewResponseController(w).Flush(); err != nil {
		return errors.Join(ErrClientWrite, err)
	}

	events := make(chan streamEvent)
	result := make(chan streamResult, 1)
	producer.Add(1)
	go func() {
		defer producer.Done()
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
	tick := clock.after(idleInterval)
	for {
		select {
		case <-out.ctx.Done():
			return out.ctx.Err()
		case end := <-result:
			return out.finish(end)
		case event := <-events:
			sentData, err := out.writeUpdate(event)
			if err != nil {
				return err
			}
			if sentData {
				lastActivity = clock.now()
			}
		case <-tick:
			delay, err := out.checkIdle(clock.now().Sub(lastActivity))
			if err != nil {
				return err
			}
			tick = clock.after(delay)
		}
	}
}

func (out *streamWriter) checkIdle(silence time.Duration) (time.Duration, error) {
	if silence < idleInterval {
		return idleInterval - silence, nil
	}
	label := fmt.Sprintf("%s, %.0f s", out.stage.label(), silence.Seconds())
	return idleInterval, out.status(label)
}

func (out *streamWriter) finish(end streamResult) error {
	if err := out.ctx.Err(); err != nil {
		return err
	}
	if end.last.raw != nil {
		return errors.Join(end.err, out.frame(end.last.raw))
	}
	if end.err != nil {
		message := end.err.Error()
		if end.last.clientErr != "" {
			message = end.last.clientErr
		}
		wireErr := ErrorResponse{Error: ErrorDetail{Message: message, Type: "server_error"}}
		return errors.Join(end.err, out.data(wireErr))
	}
	return out.writeSelected(*end.last.selected)
}

// Only client-visible data restarts the silence interval.
func (out *streamWriter) writeUpdate(event streamEvent) (bool, error) {
	if event.raw != nil {
		return event.rawHasData, out.frame(event.raw)
	}
	return out.writeProgress(event.progress)
}

func (out *streamWriter) frame(frame []byte) error {
	if err := out.ctx.Err(); err != nil {
		return err
	}
	n, err := out.w.Write(frame)
	if err == nil && n != len(frame) {
		err = io.ErrShortWrite
	}
	if err == nil {
		err = http.NewResponseController(out.w).Flush()
	}
	if err != nil {
		return errors.Join(ErrClientWrite, err)
	}
	return nil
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
