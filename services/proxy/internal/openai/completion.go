package openai

type Usage struct {
	PromptTokens     int `json:"prompt_tokens"`
	CompletionTokens int `json:"completion_tokens"`
	TotalTokens      int `json:"total_tokens"`
}

type Completion struct {
	ID      string   `json:"id"`
	Object  string   `json:"object"`
	Created int64    `json:"created"`
	Model   string   `json:"model"`
	Choices []Choice `json:"choices"`
	Usage   Usage    `json:"usage"`
}

type Choice struct {
	Index        int            `json:"index"`
	Message      AssistantReply `json:"message"`
	FinishReason string         `json:"finish_reason"`
}

type AssistantReply struct {
	Role             string     `json:"role"`
	ReasoningContent string     `json:"reasoning_content,omitempty"`
	Content          *string    `json:"content"`
	ToolCalls        []ToolCall `json:"tool_calls,omitempty"`
}

// NewCompletion returns the selected reply and the usage reported by the engine.
func NewCompletion(id, model string, created int64, message AssistantReply, finishReason string, usage Usage) Completion {
	message.Role = "assistant"
	return Completion{
		ID: id, Object: "chat.completion", Created: created, Model: model,
		Choices: []Choice{{Message: message, FinishReason: finishReason}},
		Usage:   usage,
	}
}

type ErrorResponse struct {
	Error ErrorDetail `json:"error"`
}

type ErrorDetail struct {
	Message string  `json:"message"`
	Type    string  `json:"type"`
	Param   *string `json:"param"`
	Code    *string `json:"code"`
}
