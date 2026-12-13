// Package clientsmoke is the scripted engine of the nightly client smoke test.
// It asks the client to read one file, then answers with the value that the tool result holds.
package clientsmoke

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

// Missing is the final answer when the tool result does not hold the wanted value.
const Missing = "The tool result did not hold the value."

type Script struct {
	Tool      string // The client tool that reads a file.
	Arguments string // The arguments of that call, as JSON text.
	Want      string // The value that the file holds.
}

// ServeHTTP answers each streamed request with one reply. The client streams every request of the task.
// It answers GET /health with status 200.
func (s Script) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	// The chat handler probes the health of the engine when a session is busy.
	if r.Method == http.MethodGet && r.URL.Path == "/health" {
		w.WriteHeader(http.StatusOK)
		return
	}
	body, err := io.ReadAll(r.Body)
	var request openai.Request
	if err != nil || json.Unmarshal(body, &request) != nil || len(request.Messages) == 0 {
		http.Error(w, "The scripted engine could not read the request.", http.StatusBadRequest)
		return
	}
	delta, finish := s.reply(request)
	w.Header().Set("Content-Type", "text/event-stream")
	chunk := openai.Chunk{ID: "chatcmpl-smoke", Object: "chat.completion.chunk", Model: request.Model,
		Choices: []openai.ChunkChoice{{Delta: delta, FinishReason: &finish}}}
	writeEvent(w, chunk)
	if request.StreamOptions != nil && request.StreamOptions.IncludeUsage {
		writeEvent(w, openai.Chunk{ID: chunk.ID, Object: chunk.Object, Model: chunk.Model, Choices: []openai.ChunkChoice{},
			Usage: &openai.Usage{PromptTokens: 1, CompletionTokens: 1, TotalTokens: 2}})
	}
	_, _ = io.WriteString(w, "data: [DONE]\n\n")
}

func (s Script) reply(request openai.Request) (openai.Delta, string) {
	last := request.Messages[len(request.Messages)-1]
	text := func(content string) openai.Delta { return openai.Delta{Role: "assistant", Content: &content} }
	switch {
	case len(request.Tools) == 0:
		return text("Client smoke test"), "stop" // A side call, for example a title.
	case last.Role == "tool" && strings.Contains(string(last.Content), s.Want):
		return text("The value is " + s.Want + "."), "stop"
	case last.Role == "tool":
		return text(Missing), "stop"
	}
	call := openai.ToolCallDelta{ID: "call_smoke", Type: "function",
		Function: &openai.FunctionDelta{Name: s.Tool, Arguments: s.Arguments}}
	return openai.Delta{Role: "assistant", ToolCalls: []openai.ToolCallDelta{call}}, "tool_calls"
}

func writeEvent(w io.Writer, chunk openai.Chunk) {
	data, _ := json.Marshal(chunk) // A Chunk always encodes.
	_, _ = fmt.Fprintf(w, "data: %s\n\n", data)
}
