// Package managed scripts the same candidate turn for replay and live client observations.
package managed

import (
	"context"
	"encoding/json"
	"net/http"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

func TextReply() openai.SelectedReply {
	text := "Hello from the selected reply."
	return openai.SelectedReply{
		Candidate: 3, Content: &text, FinishReason: "length",
		Usage: openai.Usage{PromptTokens: 12, CompletionTokens: 6, TotalTokens: 18},
	}
}

func Write(ctx context.Context, w http.ResponseWriter, body []byte,
	choose func(context.Context) (openai.SelectedReply, error),
) error {
	req, err := openai.DecodeRequest(body)
	if err != nil {
		return err
	}
	if !req.Stream {
		reply, err := choose(ctx)
		if err != nil {
			return err
		}
		w.Header().Set("Content-Type", "application/json")
		return json.NewEncoder(w).Encode(openai.NewCompletion("chatcmpl-fixture", req.Model, 1,
			openai.AssistantReply{Content: reply.Content}, reply.FinishReason, reply.Usage))
	}
	stream := openai.Stream{ID: "chatcmpl-fixture", Created: 1, Model: req.Model, Options: req.StreamOptions}
	return stream.WriteManaged(ctx, w, true, func(ctx context.Context, send func(openai.Progress) error) (openai.SelectedReply, error) {
		for _, step := range []openai.Progress{
			{Stage: "draft", Candidate: 1, Reasoning: "First draft.\n"},
			{Stage: "draft", Candidate: 2, Reasoning: "Second draft.\n"},
			{Stage: "repair", Candidate: 3, Reasoning: "Checking the greeting.\n"},
		} {
			if err := send(step); err != nil {
				return openai.SelectedReply{}, err
			}
		}
		return choose(ctx)
	})
}
