// These tests use testing/synctest, which requires Go 1.25 or later.
//go:build go1.25

package endpoint

import (
	"bytes"
	"encoding/json"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/synctest"
	"time"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

type observedFrames struct {
	*httptest.ResponseRecorder
	frames chan string
}

func (w *observedFrames) Write(p []byte) (int, error) {
	w.frames <- string(p)
	return w.ResponseRecorder.Write(p)
}

// The engine pipe and the handler run inside the test clock.
func startTimedChat(w http.ResponseWriter, body io.ReadCloser, contentType, request string, logger *slog.Logger) <-chan struct{} {
	mux := http.NewServeMux()
	h := ChatCompletions{
		ClientKey: func() string { return "client" },
		EngineURL: "http://engine.invalid",
		Sessions:  session.NewStore(session.Options{Disabled: true}),
		Logger:    logger,
		Transport: transportFunc(func(*http.Request) (*http.Response, error) {
			return &http.Response{StatusCode: 200, Body: body, Header: http.Header{"Content-Type": {contentType}}}, nil
		}),
	}
	h.Register(mux)
	req := httptest.NewRequest(http.MethodPost, chatPath, strings.NewReader(request))
	req.Header.Set("Authorization", "Bearer client")
	done := make(chan struct{})
	go func() {
		defer close(done)
		mux.ServeHTTP(w, req)
	}()
	return done
}

// synctest controls the standard library clock used by the handler and the writer.
func TestRegisteredStreamIdleIntervals(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		var log bytes.Buffer
		body, engine := io.Pipe()
		defer engine.Close()
		w := &observedFrames{httptest.NewRecorder(), make(chan string, 8)}
		const request = `{"stream":true,"model":"test-model","stream_options":{"include_usage":true}}`
		done := startTimedChat(w, body, "text/event-stream", request, slog.New(slog.NewJSONHandler(&log, nil)))
		synctest.Wait()

		id := w.Header().Get("X-Request-ID")
		time.Sleep(15*time.Second - time.Nanosecond)
		synctest.Wait()
		if len(w.frames) != 0 {
			t.Fatalf("early update: %q", <-w.frames)
		}
		time.Sleep(time.Nanosecond)
		synctest.Wait()
		checkProgressFrame(t, w.frames, id, "waiting for engine, 15 s")
		time.Sleep(15 * time.Second)
		synctest.Wait()
		checkProgressFrame(t, w.frames, id, "waiting for engine, 30 s")

		time.Sleep(5 * time.Second)
		const data = "data: " + `{"choices":[{"delta":{"content":"a"}}]}` + "\n\n"
		io.WriteString(engine, data)
		synctest.Wait()
		if got := <-w.frames; got != data {
			t.Fatalf("engine data = %q", got)
		}
		time.Sleep(10 * time.Second)
		const comment = ": engine heartbeat\n\n"
		io.WriteString(engine, comment)
		synctest.Wait()
		if got := <-w.frames; got != comment {
			t.Fatalf("at the previous deadline got %q", got)
		}
		time.Sleep(5 * time.Second)
		synctest.Wait()
		checkProgressFrame(t, w.frames, id, "waiting for engine, 15 s")
		time.Sleep(15 * time.Second)
		synctest.Wait()
		checkProgressFrame(t, w.frames, id, "waiting for engine, 30 s")

		const finish = "data: " + `{"choices":[{"delta":{},"finish_reason":"stop"}]}` + "\n\n"
		io.WriteString(engine, finish+"data: [DONE]\n\n")
		<-done
		if got := <-w.frames; got != finish {
			t.Errorf("finish frame = %q", got)
		}
		if got := <-w.frames; got != "data: [DONE]\n\n" || len(w.frames) != 0 {
			t.Errorf("terminal frame = %q", got)
		}
		row := engineRecord(t, &log, w.Header().Get("X-Request-ID"))
		if row.DurationMS != 65_000 || row.Outcome != "complete" {
			t.Errorf("engine stage = %+v", row)
		}
	})
}

func checkProgressFrame(t *testing.T, frames <-chan string, id, label string) {
	t.Helper()
	if len(frames) != 1 {
		t.Fatalf("expected one flushed %q update, got %d", label, len(frames))
	}
	frame := <-frames
	data, ok := strings.CutPrefix(frame, "data: ")
	var chunk openai.Chunk
	if !ok || !strings.HasSuffix(data, "\n\n") || json.Unmarshal([]byte(data), &chunk) != nil || len(chunk.Choices) != 1 {
		t.Fatalf("invalid progress event: %q", frame)
	}
	choice := chunk.Choices[0]
	if id == "" || chunk.ID != id || chunk.Model != "test-model" || choice.Delta.ReasoningContent != "\nATLAS: "+label+"\n" ||
		choice.Delta.Content != nil || choice.Delta.ToolCalls != nil || choice.FinishReason != nil {
		t.Fatalf("unexpected progress event: %q", frame)
	}
}

func TestCompleteReplyStaysSilent(t *testing.T) {
	for _, input := range []string{`{"stream":false}`, `{}`} {
		t.Run(input, func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) {
				body, engine := io.Pipe()
				defer engine.Close()
				w := httptest.NewRecorder()
				done := startTimedChat(w, body, "application/json", input, nil)
				time.Sleep(30 * time.Second)
				synctest.Wait()
				if w.Flushed || w.Body.Len() != 0 {
					t.Fatalf("unexpected output during silence: %q", w.Body.String())
				}
				const reply = `{ "choices":[], "extension":1.00 }`
				io.WriteString(engine, reply)
				engine.Close()
				<-done
				if w.Body.String() != reply || w.Header().Get("Content-Type") != "application/json" {
					t.Fatalf("complete reply: %v, %q", w.Header(), w.Body.String())
				}
			})
		})
	}
}
