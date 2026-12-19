// These tests use the virtual clock in testing/synctest, available since Go 1.25.
//go:build go1.25

package endpoint

import (
	"fmt"
	"io"
	"net/http"
	"strings"
	"testing"
	"testing/synctest"
	"time"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/internal/wire"
)

// The final chunk of a recorded llama.cpp stream at the engine pin, with its usage and timings.
const llamaFinalChunk = `data: {"choices":[{"finish_reason":"stop","index":0,"delta":{}}],"created":1765000000,` +
	`"id":"chatcmpl-recorded","model":"model","object":"chat.completion.chunk",` +
	`"usage":{"completion_tokens":12,"prompt_tokens":4113,"total_tokens":4125},` +
	`"timings":{"cache_n":4069,"prompt_n":44,"prompt_ms":61.2,"predicted_n":12,"predicted_ms":140.9}}` + "\n\n"

// savedRequestEvents gives the request events of the saved turns under dataDir, in order. savedTurns checks the schema.
func savedRequestEvents(t *testing.T, dataDir string) []wire.Envelope {
	t.Helper()
	var requests []wire.Envelope
	for _, turn := range savedTurns(t, dataDir) {
		for _, event := range turn.Events {
			if event.Payload["record_type"] == "request" {
				requests = append(requests, event)
			}
		}
	}
	return requests
}

// withTimings adds a chunk with timings.cache_n before the end of a streamed engine reply.
func withTimings(stream string, cacheN int) string {
	timings := fmt.Sprintf(`data: {"choices":[],"timings":{"cache_n":%d}}`+"\n\n", cacheN)
	return strings.Replace(stream, "data: [DONE]", timings+"data: [DONE]", 1)
}

// The forward path keeps the time of the first chunk with model text and the engine's timings.cache_n.
// A role-only chunk, an empty content string and a keepalive comment come before it and do not count.
func TestRecordMeasuresTheForwardedStream(t *testing.T) {
	for _, first := range []struct{ kind, chunk string }{
		{"content", `{"choices":[{"index":0,"delta":{"content":"The"}}]}`},
		{"reasoning_content", `{"choices":[{"index":0,"delta":{"reasoning_content":"Read"}}]}`},
		{"tool_calls", `{"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"call-1","type":"function","function":{"name":"read","arguments":""}}]}}]}`},
	} {
		t.Run(first.kind, func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) {
				dataDir := t.TempDir()
				body, engine := io.Pipe()
				x := switchedRoute(t, ChatCompletions{Sessions: session.NewStore(session.Options{DataDir: dataDir})},
					func(int, *http.Request) (*http.Response, error) {
						return &http.Response{StatusCode: 200, Header: http.Header{"Content-Type": {"text/event-stream"}}, Body: body}, nil
					})
				_, done := startFormStream(t.Context(), x.handler, recordRequest(t, true, "Read main.go.", 0))

				_, _ = io.WriteString(engine, `data: {"choices":[{"index":0,"delta":{"role":"assistant","content":null}}]}`+"\n\n")
				time.Sleep(200 * time.Millisecond)
				_, _ = io.WriteString(engine, `data: {"choices":[{"index":0,"delta":{"content":""}}]}`+"\n\n")
				time.Sleep(200 * time.Millisecond)
				_, _ = io.WriteString(engine, ": keepalive\n\n")
				time.Sleep(300 * time.Millisecond)
				_, _ = io.WriteString(engine, "data: "+first.chunk+"\n\n")
				_, _ = io.WriteString(engine, llamaFinalChunk+"data: [DONE]\n\n")
				<-done

				requests := savedRequestEvents(t, dataDir)
				if len(requests) != 1 {
					t.Fatalf("saved request events %+v, want one", requests)
				}
				payload := requests[0].Payload
				if payload["first_token_ms"] != 700.0 || requests[0].DurationMS < 700 {
					t.Fatalf("first_token_ms %v in a request of %d ms, want 700", payload["first_token_ms"], requests[0].DurationMS)
				}
				if payload["reused_prompt_tokens"] != 4069.0 {
					t.Fatalf("reused_prompt_tokens %v, want the cache_n 4069 of the final chunk", payload["reused_prompt_tokens"])
				}
			})
		})
	}
}

// A final chunk without timings.cache_n gives no reused_prompt_tokens, and a reply that is not streamed gives
// no first_token_ms. Each key is absent, not zero.
func TestRecordOmitsMeasuresThatTheRequestDidNotGive(t *testing.T) {
	t.Run("no cache_n", func(t *testing.T) {
		dataDir := t.TempDir()
		x := switchedRoute(t, ChatCompletions{Sessions: session.NewStore(session.Options{DataDir: dataDir})},
			func(int, *http.Request) (*http.Response, error) {
				return wireResponse(200, engineWire(t, finalAnswer, "stop", openai.Usage{PromptTokens: 10}, true)), nil
			})
		x.post(recordRequest(t, true, "Read main.go.", 0))

		payload := savedRequestEvents(t, dataDir)[0].Payload
		if _, ok := payload["reused_prompt_tokens"]; ok {
			t.Fatalf("payload %v, want no reused_prompt_tokens", payload)
		}
		if _, ok := payload["first_token_ms"]; !ok {
			t.Fatalf("payload %v, want first_token_ms of the streamed answer", payload)
		}
	})
	t.Run("not streamed", func(t *testing.T) {
		dataDir := t.TempDir()
		reply := `{"choices":[{"index":0,"message":{"role":"assistant","content":"Done."},"finish_reason":"stop"}],` +
			`"usage":{"prompt_tokens":4113,"completion_tokens":2,"total_tokens":4115},"timings":{"cache_n":4069,"prompt_n":44}}`
		x := switchedRoute(t, ChatCompletions{Sessions: session.NewStore(session.Options{DataDir: dataDir})},
			func(int, *http.Request) (*http.Response, error) { return wireResponse(200, reply), nil })
		x.post(recordRequest(t, false, "Read main.go.", 0))

		payload := savedRequestEvents(t, dataDir)[0].Payload
		if _, ok := payload["first_token_ms"]; ok {
			t.Fatalf("payload %v, want no first_token_ms", payload)
		}
		if payload["reused_prompt_tokens"] != 4069.0 {
			t.Fatalf("payload %v, want reused_prompt_tokens 4069", payload)
		}
	})
}

// The checked path sums timings.cache_n over its generations. Its first token is the first delta of the selected
// reply, so the progress labels of the candidates before the selection do not set it.
func TestRecordMeasuresTheCheckedStream(t *testing.T) {
	for _, tc := range []struct {
		name        string
		repairCache int // -1: the repair reports no cache_n.
		wantReused  any
	}{
		{"each generation reports cache_n", 300, 400.0},
		{"the repair reports no cache_n", -1, nil},
	} {
		t.Run(tc.name, func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) { checkCheckedStreamMeasures(t, tc.repairCache, tc.wantReused) })
		})
	}
}

func checkCheckedStreamMeasures(t *testing.T, repairCache int, wantReused any) {
	dataDir := t.TempDir()
	// The engine cut the arguments of the call. The repair adds only the missing end.
	cutCall := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
		{ID: "call-1", Type: "function", Function: openai.FunctionCall{Name: "read", Arguments: `{"path":"main.go"`}},
	}}
	usage := openai.Usage{PromptTokens: 10, CompletionTokens: 4, TotalTokens: 14}
	x := switchedRoute(t, ChatCompletions{FormChecks: true, Sessions: session.NewStore(session.Options{DataDir: dataDir})},
		func(call int, _ *http.Request) (*http.Response, error) {
			switch call {
			case 1: // Fails the form check: the arguments are cut.
				return wireResponse(200, withTimings(engineWire(t, cutCall, "length", usage, true), 100)), nil
			case 2: // The repair ends 2 s after the request started. The client gets it.
				time.Sleep(2 * time.Second)
				repair := engineWire(t, readCall, "tool_calls", usage, true)
				if repairCache >= 0 {
					repair = withTimings(repair, repairCache)
				}
				return wireResponse(200, repair), nil
			default: // The final answer ends the turn, so that the record gets the line.
				return wireResponse(200, engineWire(t, finalAnswer, "stop", usage, true)), nil
			}
		})
	_, done := startFormStream(t.Context(), x.handler, recordRequest(t, true, "Read main.go.", 0))
	<-done
	x.post(recordRequest(t, true, "Read main.go.", 1))

	requests := savedRequestEvents(t, dataDir)
	if len(requests) != 2 {
		t.Fatalf("saved request events %+v, want two", requests)
	}
	payload := requests[0].Payload
	if payload["reused_prompt_tokens"] != wantReused {
		t.Fatalf("reused_prompt_tokens %v, want %v", payload["reused_prompt_tokens"], wantReused)
	}
	if payload["first_token_ms"] != 2000.0 || requests[0].DurationMS < 2000 {
		t.Fatalf("first_token_ms %v in a request of %d ms, want 2000: the end of the selected repair",
			payload["first_token_ms"], requests[0].DurationMS)
	}
}
