package gates

import (
	"strings"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

// CheckStream joins fragments for validation. The writer retains the original fragments for delivery.
func (f Form) CheckStream(reply openai.SelectedReply) ([]Failure, error) {
	if len(f.schemas) == 0 {
		return nil, nil
	}
	type parts struct {
		name, args strings.Builder
	}
	byIndex := make(map[int]*parts)
	for _, delta := range reply.ToolCalls {
		call := byIndex[delta.Index]
		if call == nil {
			call = &parts{}
			byIndex[delta.Index] = call
		}
		if delta.Function != nil {
			call.name.WriteString(delta.Function.Name)
			call.args.WriteString(delta.Function.Arguments)
		}
	}
	message := openai.AssistantReply{Content: reply.Content}
	for i := range len(byIndex) {
		call := byIndex[i]
		if call == nil {
			return []Failure{{Call: i + 1, Check: "index", Reason: "expected consecutive tool call indices from zero"}}, nil
		}
		message.ToolCalls = append(message.ToolCalls, openai.ToolCall{
			Function: openai.FunctionCall{Name: call.name.String(), Arguments: call.args.String()},
		})
	}
	return f.Check(message, reply.FinishReason)
}
