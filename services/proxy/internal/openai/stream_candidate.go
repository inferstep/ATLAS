package openai

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"strings"
)

// ReportedUsage distinguishes an omitted completion count from zero when budgeting another generation.
type ReportedUsage struct {
	PromptTokens     int  `json:"prompt_tokens"`
	CompletionTokens *int `json:"completion_tokens"`
	TotalTokens      int  `json:"total_tokens"`
}

// Timings holds the prompt tokens that the engine read from its cache, as llama.cpp reports them.
type Timings struct {
	CacheN *int `json:"cache_n"` // nil when the engine did not report it.
}

func (reply *SelectedReply) SetUsage(u ReportedUsage) {
	reply.Usage = Usage{PromptTokens: u.PromptTokens, TotalTokens: u.TotalTokens}
	reply.HasCompletionCount = u.CompletionTokens != nil
	if reply.HasCompletionCount {
		reply.Usage.CompletionTokens = *u.CompletionTokens
	}
}

// ReadSelected holds visible output until selection. Only reasoning goes to the live writer.
// The check sees each visible delta as it arrives. A check error stops the read.
func ReadSelected(body io.Reader, reasoning func(string) error, check func(Delta) error) (SelectedReply, error) {
	reader := bufio.NewReader(body)
	var reply SelectedReply
	var content strings.Builder
	for {
		var data bytes.Buffer
		_, terminal, err := Stream{}.readEngineFrame(reader, &data)
		if err != nil {
			return reply, fmt.Errorf("%w: %w", ErrEngineStopped, err)
		}
		if terminal {
			if reply.FinishReason == "" {
				return reply, errors.New("engine stream has no finish reason")
			}
			return reply, nil
		}
		if data.Len() == 0 {
			continue
		}
		if err := reply.addChunk(data.Bytes(), &content, reasoning, check); err != nil {
			return reply, err
		}
	}
}

func (reply *SelectedReply) addChunk(data []byte, content *strings.Builder, reasoning func(string) error, check func(Delta) error) error {
	var chunk struct {
		Choices []ChunkChoice
		Usage   *ReportedUsage
		Timings Timings
	}
	if err := json.Unmarshal(data, &chunk); err != nil {
		return errors.New("invalid engine stream chunk")
	}
	if chunk.Usage != nil {
		reply.SetUsage(*chunk.Usage)
	}
	if chunk.Timings.CacheN != nil {
		reply.CachedTokens = chunk.Timings.CacheN
	}
	if len(chunk.Choices) == 0 {
		return nil
	}
	if len(chunk.Choices) != 1 || chunk.Choices[0].Index != 0 {
		return errors.New("expected one engine choice")
	}
	choice := chunk.Choices[0]
	if choice.Delta.ReasoningContent != "" {
		if err := reasoning(choice.Delta.ReasoningContent); err != nil {
			return err
		}
	}
	if choice.Delta.Content != nil || len(choice.Delta.ToolCalls) > 0 {
		if err := check(choice.Delta); err != nil {
			return err
		}
	}
	if choice.Delta.Content != nil {
		content.WriteString(*choice.Delta.Content)
		value := content.String()
		reply.Content = &value
	}
	reply.ToolCalls = append(reply.ToolCalls, choice.Delta.ToolCalls...)
	if choice.FinishReason != nil {
		reply.FinishReason = *choice.FinishReason
	}
	return nil
}

// Message joins interleaved fragments in call order. A sparse index cannot name a complete message.
func (reply SelectedReply) Message() (AssistantReply, int) {
	message := AssistantReply{Role: "assistant", Content: reply.Content}
	type parts struct {
		id, kind   string
		name, args strings.Builder
	}
	calls := make(map[int]*parts)
	for _, fragment := range reply.ToolCalls {
		p := calls[fragment.Index]
		if p == nil {
			p = &parts{}
			calls[fragment.Index] = p
		}
		p.id += fragment.ID
		p.kind += fragment.Type
		if fragment.Function != nil {
			p.name.WriteString(fragment.Function.Name)
			p.args.WriteString(fragment.Function.Arguments)
		}
	}
	for i := range len(calls) {
		p := calls[i]
		if p == nil {
			return message, i + 1
		}
		message.ToolCalls = append(message.ToolCalls, ToolCall{
			ID: p.id, Type: p.kind, Function: FunctionCall{Name: p.name.String(), Arguments: p.args.String()},
		})
	}
	return message, 0
}
