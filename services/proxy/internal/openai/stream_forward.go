package openai

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"sync"
)

// Forward streams a preflighted engine response at Level 0. It takes ownership
// of body. As with an HTTP response body, Close must interrupt a blocked Read.
// Forward closes the body and waits for the reader before it returns.
func (s Stream) Forward(ctx context.Context, w http.ResponseWriter, body io.ReadCloser) error {
	return s.run(ctx, w, "waiting for engine", body.Close, func(_ context.Context, send sendEvent) (streamEvent, error) {
		return s.forwardFrames(body, send)
	})
}

// ForwardQueued keeps one writer active through the session wait, engine call and response.
func (s Stream) ForwardQueued(ctx context.Context, w http.ResponseWriter, wait func(context.Context) error,
	open func(context.Context) (*http.Response, error),
) error {
	return s.run(ctx, w, "waiting for session", nil, func(ctx context.Context, send sendEvent) (streamEvent, error) {
		if err := wait(ctx); err != nil {
			return streamEvent{}, err
		}
		if err := send(streamEvent{progress: Progress{Stage: "waiting for engine"}}); err != nil {
			return streamEvent{}, err
		}
		resp, err := open(ctx)
		if err != nil {
			return streamEvent{}, err
		}
		return s.readQueuedResponse(ctx, resp, send)
	})
}

// ErrEngineRejected identifies a chat rejection after the stream headers were sent.
var ErrEngineRejected = errors.New("the engine rejected the request")

// The client sees this when an engine read fails. The request log keeps the read error.
const engineStoppedMessage = "The engine stopped before the reply was complete."

// ErrEngineStopped marks a failed read of an engine reply. Its text is the message for the client.
//
//lint:ignore ST1005 The text is the exact message for the client. Wrapped forms of it go only to the request log.
var ErrEngineStopped = errors.New(engineStoppedMessage)

func (s Stream) readQueuedResponse(ctx context.Context, resp *http.Response, send sendEvent) (last streamEvent, err error) {
	// The body arrives after the writer starts. Close it even if cancellation races with its arrival.
	closeBody := sync.OnceValue(resp.Body.Close)
	stop := context.AfterFunc(ctx, func() { _ = closeBody() })
	defer func() {
		stop()
		err = errors.Join(err, closeBody())
	}()
	if resp.StatusCode >= 200 && resp.StatusCode < 300 {
		return s.forwardFrames(resp.Body, send)
	}

	// Keep the engine's error fields, including context limits. Compact JSON fits one data line.
	body, err := io.ReadAll(resp.Body)
	if err != nil {
		return streamEvent{clientErr: engineStoppedMessage}, err
	}
	if !s.inspectEngineData(body) {
		return streamEvent{}, ErrEngineRejected
	}
	var frame bytes.Buffer
	frame.WriteString("data: ")
	if err := json.Compact(&frame, body); err != nil {
		return streamEvent{}, err
	}
	frame.WriteString("\n\n")
	return streamEvent{raw: frame.Bytes()}, ErrEngineRejected
}

func (s Stream) forwardFrames(body io.Reader, send sendEvent) (streamEvent, error) {
	reader := bufio.NewReader(body)
	for {
		var data bytes.Buffer
		event, terminal, err := s.readEngineFrame(reader, &data)
		if err != nil || terminal {
			return event, err
		}
		if err := send(event); err != nil {
			return streamEvent{}, err
		}
	}
}

// Keep the original lines, including comments and line endings. Only the data
// fields decide whether this is the engine's final event.
func (s Stream) readEngineFrame(reader *bufio.Reader, data *bytes.Buffer) (streamEvent, bool, error) {
	var frame bytes.Buffer
	for {
		start := frame.Len()
		if err := readEngineLine(reader, &frame); err != nil {
			if errors.Is(err, io.EOF) {
				err = io.ErrUnexpectedEOF
			}
			return streamEvent{clientErr: engineStoppedMessage}, false, err
		}
		line := bytes.TrimRight(frame.Bytes()[start:], "\r\n")
		if len(line) == 0 {
			terminal, err := s.terminalData(data.Bytes())
			return streamEvent{raw: frame.Bytes(), rawHasData: data.Len() > 0}, terminal, err
		}
		field, value, _ := bytes.Cut(line, []byte(":"))
		if bytes.Equal(field, []byte("data")) {
			data.Write(bytes.TrimPrefix(value, []byte(" ")))
			data.WriteByte('\n')
		}
	}
}

func readEngineLine(reader *bufio.Reader, frame *bytes.Buffer) error {
	for {
		b, err := reader.ReadByte()
		if err != nil {
			return err
		}
		frame.WriteByte(b)
		switch b {
		case '\n':
			return nil
		case '\r':
			// Two bare carriage returns finish an event even if the engine pauses.
			if reader.Buffered() == 0 && bytes.HasSuffix(frame.Bytes(), []byte("\r\r")) {
				return nil
			}
			if next, _ := reader.Peek(1); len(next) == 1 && next[0] == '\n' {
				_, _ = reader.Discard(1) // Peek confirmed this byte is buffered.
				frame.WriteByte('\n')
			}
			return nil
		}
	}
}

func (s Stream) terminalData(data []byte) (bool, error) {
	data = bytes.TrimSpace(data)
	if bytes.Equal(data, []byte("[DONE]")) {
		return true, nil
	}
	if s.inspectEngineData(data) {
		return true, errors.New("engine sent an error event")
	}
	return false, nil
}

func (s Stream) inspectEngineData(data []byte) (hasError bool) {
	var fields map[string]json.RawMessage
	if json.Unmarshal(data, &fields) == nil {
		if s.RecordTimings != nil && fields["timings"] != nil {
			s.RecordTimings(fields["timings"])
		}
		return bytes.HasPrefix(fields["error"], []byte("{"))
	}
	return false
}
