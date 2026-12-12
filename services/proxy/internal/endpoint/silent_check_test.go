// These tests use testing/synctest, which requires Go 1.25 or later.
//go:build go1.25

package endpoint

import (
	"bytes"
	"encoding/json"
	"fmt"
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

const (
	silentRoleFrame   = "data: " + `{"choices":[{"delta":{"role":"assistant"}}]}` + "\n\n"
	silentTextFrames  = "data: " + `{"choices":[{"delta":{"content":"a"}}]}` + "\n\n" + "data: " + `{"choices":[{"delta":{"content":"b"}}]}` + "\n\n"
	silentFinalFrames = "data: " + `{"choices":[{"delta":{},"finish_reason":"stop"}]}` + "\n\n" +
		"data: " + `{"choices":[],"usage":{"completion_tokens":2}}` + "\n\n" + "data: [DONE]\n\n"
)

// silentEngine is a fake engine. The test writes the stream of its first chat reply. Its second chat reply is a repair.
type silentEngine struct {
	t            *testing.T
	first        io.ReadCloser
	slotsStatus  int
	decoded      int // n_decoded in the reply to GET /slots.
	slotRequests int
	chatBodies   [][]byte
	log          bytes.Buffer
}

func (e *silentEngine) RoundTrip(req *http.Request) (*http.Response, error) {
	switch req.URL.Path {
	case "/health":
		return wireResponse(200, "{}"), nil
	case "/slots":
		e.slotRequests++
		return wireResponse(e.slotsStatus, fmt.Sprintf(`[{"id":0,"is_processing":true,"next_token":[{"n_decoded":%d}]}]`, e.decoded)), nil
	}
	body, err := io.ReadAll(req.Body)
	if err != nil {
		return nil, err
	}
	e.chatBodies = append(e.chatBodies, body)
	if len(e.chatBodies) == 1 {
		return &http.Response{StatusCode: 200, Header: http.Header{"Content-Type": {"text/event-stream"}}, Body: e.first}, nil
	}
	repair := openai.AssistantReply{Role: "assistant", Content: &differentStep}
	return wireResponse(200, engineWire(e.t, repair, "stop", openai.Usage{CompletionTokens: 9}, true)), nil
}

// startSilentChat sends body as a client to a route with the switches of h. The handler runs inside the test clock.
func startSilentChat(t *testing.T, h ChatCompletions, engine *silentEngine, body []byte) (*httptest.ResponseRecorder, <-chan struct{}) {
	h.ClientKey = func() string { return "client" }
	h.EngineURL = "http://engine.invalid"
	h.Sessions = session.NewStore(session.Options{Disabled: true})
	h.Logger = slog.New(slog.NewJSONHandler(&engine.log, nil))
	h.Transport = engine
	mux := http.NewServeMux()
	h.Register(mux)
	return startFormStream(t.Context(), mux, body)
}

// The engine generates 1200 tokens and sends only the role chunk. The endpoint stops the reply and repairs it.
func TestSilentReplyIsCutAndRepaired(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		request := toolRequest(true)
		request["max_completion_tokens"] = 5000
		reply, engineStream := io.Pipe()
		engine := &silentEngine{t: t, first: reply, slotsStatus: 200, decoded: 1200}

		w, done := startSilentChat(t, ChatCompletions{SilentChecks: true}, engine, wireJSON(t, request))
		io.WriteString(engineStream, silentRoleFrame)
		<-done

		if _, err := io.WriteString(engineStream, silentTextFrames); err != io.ErrClosedPipe {
			t.Fatalf("the endpoint did not close the engine call: %v", err)
		}
		if engine.slotRequests != 1 || len(engine.chatBodies) != 2 {
			t.Fatalf("got %d slot requests and %d chat requests, want 1 and 2", engine.slotRequests, len(engine.chatBodies))
		}
		var repair struct {
			Limit int `json:"max_completion_tokens"`
		}
		if json.Unmarshal(engine.chatBodies[1], &repair) != nil || repair.Limit != 5000-1200 {
			t.Fatalf("the repair request has the output limit %d, want %d", repair.Limit, 5000-1200)
		}
		const feedback = "A loop check stopped your last reply: the reply had no text for 1000 tokens. Do not repeat it. Choose a different next step."
		if got := lastMessage(t, engine.chatBodies[1]); got != feedback {
			t.Fatalf("the repair request says %q", got)
		}
		got := readClient(t, w.Body.String(), true)
		if got.message.Content == nil || *got.message.Content != differentStep {
			t.Fatal("the client did not receive the repair")
		}
	})
}

// A row of TestSilentCheckLeavesReply.
type silentRow struct {
	name             string
	switches         ChatCompletions
	slotsStatus      int
	decoded          int
	wantSlotRequests int // The interval is 2 seconds, so an active check sends 3 requests in 7 seconds.
	wantLogLines     int
}

func TestSilentCheckLeavesReply(t *testing.T) {
	for _, row := range []silentRow{
		{"switch off", ChatCompletions{SilentChecks: false}, 200, 1200, 0, 0},
		{"healthy reply, 999 tokens not delivered", ChatCompletions{SilentChecks: true}, 200, 2 + 999, 3, 0},
		{"slots route returns 501", ChatCompletions{SilentChecks: true}, 501, 1200, 1, 1},
		{"two engine slots", ChatCompletions{SilentChecks: true, EngineSlots: 2}, 200, 1200, 0, 1},
	} {
		t.Run(row.name, func(t *testing.T) { synctest.Test(t, row.checkReplyLeft) })
	}
}

// The engine sends two text chunks and then waits for 7 seconds. The endpoint delivers this reply and sends no repair.
func (row silentRow) checkReplyLeft(t *testing.T) {
	body := wireJSON(t, toolRequest(true))
	reply, engineStream := io.Pipe()
	engine := &silentEngine{t: t, first: reply, slotsStatus: row.slotsStatus, decoded: row.decoded}

	w, done := startSilentChat(t, row.switches, engine, body)
	io.WriteString(engineStream, silentRoleFrame+silentTextFrames)
	time.Sleep(7 * time.Second)
	io.WriteString(engineStream, silentFinalFrames)
	engineStream.Close()
	<-done

	if engine.slotRequests != row.wantSlotRequests {
		t.Fatalf("got %d slot requests, want %d", engine.slotRequests, row.wantSlotRequests)
	}
	if got := strings.Count(engine.log.String(), "silent check inactive"); got != row.wantLogLines {
		t.Fatalf("got %d log lines of an inactive check, want %d", got, row.wantLogLines)
	}
	if len(engine.chatBodies) != 1 || !bytes.Equal(engine.chatBodies[0], body) {
		t.Fatalf("got %d chat requests, want the client request only", len(engine.chatBodies))
	}
	got := readClient(t, w.Body.String(), true)
	if got.message.Content == nil || *got.message.Content != "ab" || got.finish != "stop" {
		t.Fatalf("the client did not receive the first reply: %+v", got)
	}
}
