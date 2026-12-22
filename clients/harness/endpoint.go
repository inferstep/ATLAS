package main

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"strings"
)

const (
	// maxStreamLine is the largest line of a streamed reply, in bytes. A line can hold the full text of a file.
	maxStreamLine = 16 << 20
	// maxErrorBody is the part of an error reply that the program reads, in bytes.
	maxErrorBody = 64 << 10
)

// endpoint is the ATLAS endpoint that the program is a client of.
type endpoint struct {
	address string
	key     string
}

// withoutKey removes the API key from an error text, for example from the body of an error reply.
func (e endpoint) withoutKey(text string) string {
	if e.key == "" {
		return text
	}
	return strings.ReplaceAll(text, e.key, "[key]")
}

// message is one message of the OpenAI Chat Completions interface.
type message struct {
	Role             string     `json:"role"`
	Content          string     `json:"content"`
	ReasoningContent string     `json:"reasoning_content,omitempty"`
	ToolCalls        []toolCall `json:"tool_calls,omitempty"`
	ToolCallID       string     `json:"tool_call_id,omitempty"`
}

type toolCall struct {
	ID       string `json:"id"`
	Type     string `json:"type"`
	Function struct {
		Name      string `json:"name"`
		Arguments string `json:"arguments"`
	} `json:"function"`
}

// chunk is one data line of a streamed reply.
type chunk struct {
	Choices []struct {
		Delta struct {
			Content          string `json:"content"`
			ReasoningContent string `json:"reasoning_content"`
			ToolCalls        []struct {
				Index int `json:"index"`
				toolCall
			} `json:"tool_calls"`
		} `json:"delta"`
		FinishReason string `json:"finish_reason"`
	} `json:"choices"`
	Error *struct {
		Message string `json:"message"`
	} `json:"error"`
}

// reply is a complete reply of the model.
type reply struct {
	message
	finishReason string
}

// send sends one request and returns the complete reply. It calls onDelta for each piece of text as it arrives.
func (e endpoint) send(ctx context.Context, messages []message, onDelta func(content, reasoning string)) (reply, error) {
	body, err := json.Marshal(map[string]any{
		"model":    "local-model", // The endpoint serves one model, and it ignores this name.
		"messages": messages,
		"tools":    json.RawMessage(toolDefinitions),
		"stream":   true,
	})
	if err != nil {
		return reply{}, err
	}
	url := strings.TrimRight(e.address, "/") + "/v1/chat/completions"
	request, err := http.NewRequestWithContext(ctx, http.MethodPost, url, bytes.NewReader(body))
	if err != nil {
		return reply{}, err
	}
	request.Header.Set("Authorization", "Bearer "+e.key)
	request.Header.Set("Content-Type", "application/json")
	request.Header.Set("User-Agent", "atlas-harness")
	response, err := http.DefaultClient.Do(request)
	if err != nil {
		return reply{}, err
	}
	defer func() { _ = response.Body.Close() }() // The program only read it.
	if response.StatusCode != http.StatusOK {
		return reply{}, statusError(response)
	}
	return readStream(response.Body, onDelta)
}

// statusError gives the status of an error reply, and its message when it has the OpenAI form.
func statusError(response *http.Response) error {
	var body chunk
	err := json.NewDecoder(io.LimitReader(response.Body, maxErrorBody)).Decode(&body)
	if err != nil || body.Error == nil {
		return fmt.Errorf("the endpoint answered with status %s", response.Status)
	}
	return fmt.Errorf("the endpoint answered with status %s: %s", response.Status, body.Error.Message)
}

// readStream joins the pieces of a streamed reply.
func readStream(body io.Reader, onDelta func(content, reasoning string)) (reply, error) {
	complete := reply{message: message{Role: "assistant"}}
	lines := bufio.NewScanner(body)
	lines.Buffer(nil, maxStreamLine)
	for lines.Scan() {
		data, isData := strings.CutPrefix(lines.Text(), "data:")
		if !isData {
			continue // An empty line or a comment.
		}
		if strings.TrimSpace(data) == "[DONE]" {
			return complete, nil
		}
		var next chunk
		if err := json.Unmarshal([]byte(data), &next); err != nil {
			return reply{}, fmt.Errorf("the stream holds a line that is not valid JSON: %w", err)
		}
		if next.Error != nil {
			return reply{}, fmt.Errorf("the endpoint stopped the stream: %s", next.Error.Message)
		}
		if err := complete.add(next, onDelta); err != nil {
			return reply{}, err
		}
	}
	if err := lines.Err(); err != nil {
		return reply{}, fmt.Errorf("the stream broke off: %w", err)
	}
	return reply{}, errors.New("the stream ended without [DONE]")
}

// add appends the pieces of one chunk to the reply. The first piece of a tool call gives its ID and name.
func (r *reply) add(next chunk, onDelta func(content, reasoning string)) error {
	for _, choice := range next.Choices {
		onDelta(choice.Delta.Content, choice.Delta.ReasoningContent)
		r.Content += choice.Delta.Content
		r.ReasoningContent += choice.Delta.ReasoningContent
		if choice.FinishReason != "" {
			r.finishReason = choice.FinishReason
		}
		for _, piece := range choice.Delta.ToolCalls {
			switch {
			case piece.Index == len(r.ToolCalls):
				r.ToolCalls = append(r.ToolCalls, piece.toolCall)
			case piece.Index >= 0 && piece.Index < len(r.ToolCalls):
				r.ToolCalls[piece.Index].Function.Arguments += piece.Function.Arguments
			default:
				return fmt.Errorf("the stream has a tool call with the wrong index %d", piece.Index)
			}
		}
	}
	return nil
}
