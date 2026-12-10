// Package openai defines the Chat Completions wire format used by the endpoint.
package openai

import (
	"bytes"
	"encoding/json"
	"errors"
	"strings"
)

type Request struct {
	Model               string         `json:"model"`
	Messages            []Message      `json:"messages"`
	Tools               []Tool         `json:"tools,omitempty"`
	Stream              bool           `json:"stream,omitempty"`
	StreamOptions       *StreamOptions `json:"stream_options,omitempty"`
	MaxCompletionTokens *int           `json:"max_completion_tokens,omitempty"`
	RawBody             []byte         `json:"-"`
}

type StreamOptions struct {
	IncludeUsage bool `json:"include_usage"`
}

type Message struct {
	Role             string          `json:"role"`
	Content          json.RawMessage `json:"content,omitempty"`
	ReasoningContent string          `json:"reasoning_content,omitempty"`
	ToolCalls        []ToolCall      `json:"tool_calls,omitempty"`
	ToolCallID       string          `json:"tool_call_id,omitempty"`
}

type Tool struct {
	Type     string             `json:"type"`
	Function FunctionDefinition `json:"function"`
}

type FunctionDefinition struct {
	Name        string          `json:"name"`
	Description string          `json:"description,omitempty"`
	Parameters  json.RawMessage `json:"parameters,omitempty"`
	Strict      *bool           `json:"strict,omitempty"`
}

type ToolCall struct {
	ID       string       `json:"id"`
	Type     string       `json:"type"`
	Function FunctionCall `json:"function"`
}

type FunctionCall struct {
	Name      string `json:"name"`
	Arguments string `json:"arguments"`
}

// DecodeRequest keeps the original bytes for Level 0 forwarding, including unknown fields.
func DecodeRequest(body []byte) (*Request, error) {
	var request *Request
	if err := json.Unmarshal(body, &request); err != nil {
		return nil, err
	}
	if request == nil {
		return nil, errors.New("expected a chat completion request object")
	}
	request.RawBody = bytes.Clone(body)
	return request, nil
}

// CanonicalJSON orders object keys and preserves number precision. Malformed input keeps its original bytes.
func CanonicalJSON(arguments string) string {
	// A client may resend malformed arguments while recovering a call.
	if !json.Valid([]byte(arguments)) {
		return arguments
	}
	var value any
	decoder := json.NewDecoder(strings.NewReader(arguments))
	decoder.UseNumber()
	if err := decoder.Decode(&value); err != nil {
		return arguments
	}
	encoded, _ := json.Marshal(value) // Decoded JSON values always marshal.
	return string(encoded)
}
