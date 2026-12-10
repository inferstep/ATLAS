package openai

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
)

// Forward streams a preflighted engine response at Level 0. It takes ownership
// of body. As with an HTTP response body, Close must interrupt a blocked Read.
// Forward closes the body and waits for the reader before it returns.
func (s Stream) Forward(ctx context.Context, w http.ResponseWriter, body io.ReadCloser) error {
	return s.run(ctx, w, body.Close, func(_ context.Context, send sendEvent) (streamEvent, error) {
		reader := bufio.NewReader(body)
		for {
			event, terminal, err := readEngineFrame(reader)
			if err != nil || terminal {
				return event, err
			}
			if err := send(event); err != nil {
				return streamEvent{}, err
			}
		}
	})
}

// Keep the original lines, including comments and line endings. Only the data
// fields decide whether this is the engine's final event.
func readEngineFrame(reader *bufio.Reader) (streamEvent, bool, error) {
	var frame, data bytes.Buffer
	for {
		start := frame.Len()
		if err := readEngineLine(reader, &frame); err != nil {
			if errors.Is(err, io.EOF) {
				err = io.ErrUnexpectedEOF
			}
			return streamEvent{}, false, err
		}
		line := bytes.TrimRight(frame.Bytes()[start:], "\r\n")
		if len(line) == 0 {
			terminal, err := terminalData(data.Bytes())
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

func terminalData(data []byte) (bool, error) {
	data = bytes.TrimSpace(data)
	if bytes.Equal(data, []byte("[DONE]")) {
		return true, nil
	}
	var fields map[string]json.RawMessage
	if json.Unmarshal(data, &fields) == nil && bytes.HasPrefix(fields["error"], []byte("{")) {
		return true, errors.New("engine sent an error event")
	}
	return false, nil
}
