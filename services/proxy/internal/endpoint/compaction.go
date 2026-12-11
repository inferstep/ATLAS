package endpoint

import (
	"bytes"
	"encoding/json"
	"io"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

// summaryReply keeps a copy of the engine stream of a summary request, so that its turn can record the reply.
// A later checkpoint can carry the facts of the session only when the store holds the summary reply.
type summaryReply struct {
	turn   *session.Turn
	stream bytes.Buffer
}

// summaryReply returns nil for each request that is not a summary request. The other Level 0 replies are not recorded.
func (h ChatCompletions) summaryReply(turn *session.Turn, request openai.Request) *summaryReply {
	if !h.Sessions.IsSummaryRequest(request.Messages) {
		return nil
	}
	return &summaryReply{turn: turn}
}

func (r *summaryReply) copy(body io.ReadCloser) io.ReadCloser {
	if r == nil {
		return body
	}
	return struct {
		io.Reader
		io.Closer
	}{io.TeeReader(body, &r.stream), body}
}

// record needs the error of the forwarded stream. Nil means the engine sent [DONE] and the client got each frame.
func (r *summaryReply) record(forwardErr error) {
	if r == nil || forwardErr != nil {
		return
	}
	selected, err := openai.ReadSelected(&r.stream, func(string) error { return nil }, func(openai.Delta) error { return nil })
	if err != nil {
		return
	}
	message, missingIndex := selected.Message()
	if missingIndex != 0 {
		return
	}
	content, _ := json.Marshal(message.Content)
	_ = r.turn.RecordReply(openai.Message{Role: "assistant", Content: content, ToolCalls: message.ToolCalls})
}
