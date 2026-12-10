package openai

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func TestForwardPreservesEngineFramesAroundIdle(t *testing.T) {
	body, engine := io.Pipe()
	defer engine.Close()
	clock := &manualClock{scheduled: make(chan time.Duration, 1)}
	s := Stream{clock: &streamClock{clock.now, clock.after}}
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		_ = s.Forward(r.Context(), w, body)
	})
	reader := bufio.NewReader(resp.Body)
	take(t, clock.scheduled)
	first := ": keep this comment\r\nx-extension: yes\r\ndata:  " +
		`{"x-engine":[1,2],"Error":{},"choices":[{"delta":{"tool_calls":[{"index":0,"id":"f","function":{"name":"read","arguments":"{"}}]}}]}` + "\r\n\r\n"
	clock.advance(5 * time.Second)
	comment := ": engine heartbeat\n\n"
	_, _ = io.WriteString(engine, comment)
	commentBytes := make([]byte, len(comment))
	if _, err := io.ReadFull(reader, commentBytes); err != nil || string(commentBytes) != comment {
		t.Fatalf("engine comment = %q, err = %v", commentBytes, err)
	}
	_, _ = io.WriteString(engine, first[:40])
	clock.advance(10 * time.Second)
	checkJSON(t, readChunk(t, reader).Choices, `[{"index":0,"delta":{"reasoning_content":"\nATLAS: waiting for engine, 15 s\n"},"finish_reason":null}]`)
	_, _ = io.WriteString(engine, first[40:])
	got := make([]byte, len(first))
	if _, err := io.ReadFull(reader, got); err != nil || string(got) != first {
		t.Fatalf("first engine event = %q, err = %v", got, err)
	}
	// The client has received the first event. The engine still holds the rest.
	tail := "data: " + `{"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"}"}}]}}]}` + "\n\n" +
		"data: " + `{"extra":77, "choices":[], "usage":{"prompt_tokens":9,"completion_tokens":4,"total_tokens":13}}` + "\r\n\r\n" +
		"data:[DONE]\r\n\r\n"
	_, _ = io.WriteString(engine, tail+"data: [DONE]\n\n")
	rest, err := io.ReadAll(reader)
	if err != nil || string(rest) != tail {
		t.Errorf("remaining engine bytes = %q, want %q, err = %v", rest, tail, err)
	}
}

func TestForwardFlushesCarriageReturnDelimitedEvent(t *testing.T) {
	body, engine := io.Pipe()
	defer engine.Close()
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		_ = (Stream{}).Forward(r.Context(), w, body)
	})
	first := "data: {}\r\r"
	_, _ = io.WriteString(engine, first)
	got := make([]byte, len(first))
	if _, err := io.ReadFull(resp.Body, got); err != nil || string(got) != first {
		t.Fatalf("before the next event: got %q, err = %v", got, err)
	}
	_, _ = io.WriteString(engine, "data: [DONE]\r\r")
	rest, err := io.ReadAll(resp.Body)
	if string(rest) != "data: [DONE]\r\r" || err != nil {
		t.Errorf("terminal event = %q, err = %v", rest, err)
	}
}

func TestForwardEndsOnEngineError(t *testing.T) {
	frame := "data: " + `{"error":{"message":"engine lost","type":"server_error","extra":true}}` + "\n\n"
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		body := io.NopCloser(strings.NewReader(frame + "data: [DONE]\n\n"))
		_ = (Stream{}).Forward(r.Context(), w, body)
	})
	got, err := io.ReadAll(resp.Body)
	if err != nil || string(got) != frame {
		t.Errorf("engine error stream = %q, want %q, err = %v", got, frame, err)
	}
}

func TestForwardReportsTruncatedInput(t *testing.T) {
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		body := io.NopCloser(strings.NewReader("data: incomplete"))
		_ = (Stream{}).Forward(r.Context(), w, body)
	})
	reader := bufio.NewReader(resp.Body)
	checkJSON(t, json.RawMessage(readData(t, reader)), `{"error":{"message":"unexpected EOF","type":"server_error","param":null,"code":null}}`)
	if rest, err := io.ReadAll(reader); len(rest) != 0 || err != nil {
		t.Errorf("after error: %q, err = %v", rest, err)
	}
}

func TestForwardDisconnectCancelsSilentEngine(t *testing.T) {
	exited := make(chan struct{})
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		http.NewResponseController(w).Flush()
		<-r.Context().Done()
		close(exited)
	}))
	defer engine.Close()
	defer engine.CloseClientConnections()
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		// Only closing the response body can propagate cancellation in this test.
		req, _ := http.NewRequestWithContext(context.Background(), http.MethodGet, engine.URL, nil)
		upstream, err := engine.Client().Do(req)
		if err != nil {
			t.Error(err)
			return
		}
		_ = (Stream{}).Forward(r.Context(), w, upstream.Body)
	})
	resp.Body.Close()
	take(t, exited)
}

func TestForwardLargeEngineEvent(t *testing.T) {
	input := "data: " + `{"content":"` + strings.Repeat("t", 128<<10) + `"}` + "\n\ndata: [DONE]\n\n"
	resp := openTestStream(t, func(w http.ResponseWriter, r *http.Request) {
		_ = (Stream{}).Forward(r.Context(), w, io.NopCloser(strings.NewReader(input)))
	})
	got, err := io.ReadAll(resp.Body)
	if err != nil || !bytes.Equal(got, []byte(input)) {
		t.Errorf("large event: received %d of %d bytes, err = %v", len(got), len(input), err)
	}
}
