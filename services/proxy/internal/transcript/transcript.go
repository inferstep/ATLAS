// Package transcript derives ordered work facts from the messages visible in one request.
package transcript

import (
	"bytes"
	"encoding/json"
	"slices"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

// RequestKind distinguishes an agent turn from a side call.
type RequestKind int

const (
	AgentTurn RequestKind = iota
	SideCall
)

// UserOrigin records who supplied a user-role message. The caller identifies the origin.
type UserOrigin string

const (
	Typed  UserOrigin = "typed"
	Client UserOrigin = "client"
)

// ClientWritten tells if the client wrote the user row itself: the row starts with an entry of clientRows.
// shortcut: reads only string content, because the profiled client sends each user row as one string.
// Upgrade when a client profile sends text parts.
func ClientWritten(message openai.Message, clientRows []string) bool {
	var text string
	if message.Role != "user" || json.Unmarshal(message.Content, &text) != nil {
		return false
	}
	return slices.ContainsFunc(clientRows, func(start string) bool {
		return start != "" && strings.HasPrefix(text, start)
	})
}

// Kind identifies the type of evidence a fact records.
type Kind string

const (
	TypedUser          Kind = "typed_user"
	ClientContinuation Kind = "client_continuation"
	UnknownUser        Kind = "unknown_user"
	AssistantText      Kind = "assistant_text"
	AssistantContent   Kind = "assistant_content"
	ToolCall           Kind = "tool_call"
	ToolResult         Kind = "tool_result"
)

// Fact is one observation from a message. Message is the zero-based source row.
// Arguments belong to a call. A result carries only what the client returned.
// Text holds the content as one string. RawContent holds the source JSON of an
// array of parts. For an array of text parts, both fields are set: RawContent
// keeps the part boundaries that Text joins away. Any other content sets only
// RawContent.
type Fact struct {
	Task       int             `json:"task"`
	Request    int             `json:"request"`
	Message    int             `json:"message"`
	Kind       Kind            `json:"kind"`
	ID         string          `json:"id,omitempty"`
	Name       string          `json:"name,omitempty"`
	Arguments  string          `json:"arguments,omitempty"`
	Text       *string         `json:"text,omitempty"`
	RawContent json.RawMessage `json:"raw_content,omitempty"`
}

// Transcript holds the facts in message order. Task and Request identify the task
// and request of the last row. Both are zero until a typed user row starts a task.
type Transcript struct {
	Task    int
	Request int
	Facts   []Fact
}

// Derive starts a task at each typed row. Before the first visible typed row,
// task and request zero mean that the history does not establish a task boundary.
func Derive(messages []openai.Message, kind RequestKind, origins map[int]UserOrigin) Transcript {
	var history Transcript
	if kind != AgentTurn {
		return history
	}
	var afterReply bool
	for i, message := range messages {
		switch message.Role {
		case "assistant":
			history.addReply(i, message)
			afterReply = true
		case "user", "tool":
			if message.Role == "user" && origins[i] == Typed {
				history.Task++
				history.Request = 1
			} else if afterReply && history.Task > 0 {
				// All inputs following one reply arrive in the same visible request.
				history.Request++
			}
			afterReply = false
			fact := history.contentFact(i, message.Content)
			if message.Role == "tool" {
				fact.Kind = ToolResult
				fact.ID = message.ToolCallID
			} else {
				fact.Kind = origins[i].kind()
			}
			history.Facts = append(history.Facts, fact)
		}
	}
	return history
}

func (origin UserOrigin) kind() Kind {
	switch origin {
	case Typed:
		return TypedUser
	case Client:
		return ClientContinuation
	default:
		return UnknownUser
	}
}

func (h *Transcript) addReply(i int, message openai.Message) {
	if len(message.Content) > 0 && string(message.Content) != "null" {
		fact := h.contentFact(i, message.Content)
		fact.Kind = AssistantText
		if fact.Text == nil {
			fact.Kind = AssistantContent
		}
		h.Facts = append(h.Facts, fact)
	}
	for _, call := range message.ToolCalls {
		h.Facts = append(h.Facts, Fact{
			Task: h.Task, Request: h.Request, Message: i, Kind: ToolCall,
			ID: call.ID, Name: call.Function.Name, Arguments: call.Function.Arguments,
		})
	}
}

func (h *Transcript) contentFact(i int, raw json.RawMessage) Fact {
	fact := Fact{Task: h.Task, Request: h.Request, Message: i}
	var plain *string
	if json.Unmarshal(raw, &plain) == nil && plain != nil {
		fact.Text = plain
		return fact
	}
	var parts []struct {
		Type string  `json:"type"`
		Text *string `json:"text"`
	}
	if json.Unmarshal(raw, &parts) == nil && parts != nil {
		fact.RawContent = bytes.Clone(raw)
		var joined strings.Builder
		for _, part := range parts {
			if part.Type != "text" || part.Text == nil {
				return fact
			}
			joined.WriteString(*part.Text)
		}
		text := joined.String()
		fact.Text = &text
		return fact
	}
	fact.RawContent = bytes.Clone(raw)
	return fact
}
