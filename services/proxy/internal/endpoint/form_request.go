package endpoint

import (
	"encoding/json"
	"fmt"
	"maps"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/gates"
	"github.com/itigges22/atlas-proxy/internal/openai"
)

// Keep opaque engine options and client messages intact when adding private feedback.
type formRequest struct {
	fields   map[string]json.RawMessage
	form     gates.Form
	tools    []openai.Tool
	limits   map[string]int
	thinking bool
}

func parseFormRequest(body []byte, checkForm bool) (*formRequest, error) {
	var params struct {
		Tools    []openai.Tool
		Template struct {
			Thinking *bool `json:"enable_thinking"`
		} `json:"chat_template_kwargs"`
	}
	if err := json.Unmarshal(body, &params); err != nil {
		return nil, err
	}
	form, err := gates.NewForm(checkForm, params.Tools)
	if err != nil {
		return nil, err
	}
	r := &formRequest{form: form, tools: params.Tools, thinking: params.Template.Thinking == nil || *params.Template.Thinking, limits: make(map[string]int)}
	if err := json.Unmarshal(body, &r.fields); err != nil {
		return nil, err
	}
	for _, key := range []string{"max_tokens", "max_completion_tokens"} {
		if raw := r.fields[key]; raw != nil {
			var n *int
			if err := json.Unmarshal(raw, &n); err != nil {
				return nil, err
			}
			if n != nil && *n >= 0 {
				r.limits[key] = *n
			}
		}
	}
	return r, nil
}

// The client only receives usage when it asked for it. The gate needs counts to enforce a finite budget.
func (r *formRequest) initial(body []byte, stream bool) []byte {
	if !stream || len(r.limits) == 0 {
		return body
	}
	var options map[string]json.RawMessage
	_ = json.Unmarshal(r.fields["stream_options"], &options)
	if options == nil {
		options = make(map[string]json.RawMessage)
	}
	options["include_usage"] = json.RawMessage("true")
	r.fields["stream_options"], _ = json.Marshal(options)
	body, _ = json.Marshal(r.fields)
	return body
}

func (r *formRequest) spend(reply openai.SelectedReply) bool {
	tokens := reply.Usage.CompletionTokens
	for key, remaining := range r.limits {
		if !reply.HasCompletionCount || tokens < 0 || tokens >= remaining {
			return false
		}
		r.limits[key] = remaining - tokens
	}
	return true
}

func (r *formRequest) repairBody(candidate formCandidate, failures []gates.Failure) []byte {
	var messages []json.RawMessage
	_ = json.Unmarshal(r.fields["messages"], &messages)
	var feedback strings.Builder
	switch failures[0].Check {
	case "loop":
		// Do not quote the repeated output. It would show the loop to the model again.
		fmt.Fprintf(&feedback, "A loop check stopped your last reply: %s. Do not repeat it. Choose a different next step.", failures[0].Reason)
	case textCheck:
		feedback.WriteString("Your last reply promises work and then stops, and a reply with no tool call ends your turn. " +
			"If work is left, make the tool call now. If no work is left, give the complete answer. " +
			"If your last reply is already a complete answer, send it again. Your last reply follows.\n")
		feedback.WriteString(*candidate.message.Content)
	case ruleCheck, rowCheck:
		feedback.WriteString("Your last reply was not sent, because it goes against this session.\n")
		for _, failure := range failures {
			fmt.Fprintf(&feedback, "Call %d %s.\n", failure.Call, failure.Reason)
		}
		feedback.WriteString("Choose a different next step. If the present request of the user needs this call, send the same call again. " +
			"Your last reply follows.\n")
		candidate.message.ReasoningContent = ""
		last, _ := json.Marshal(candidate.message)
		feedback.Write(last)
	default:
		feedback.WriteString("Correct only the failed form. Preserve the other calls in order. Do not add a call, file or command. The failed reply follows.\n")
		candidate.message.ReasoningContent = ""
		failed, _ := json.Marshal(candidate.message)
		if candidate.missingIndex != 0 {
			failed, _ = json.Marshal(candidate.selected.ToolCalls)
		}
		feedback.Write(failed)
		for _, failure := range failures {
			fmt.Fprintf(&feedback, "\nCall %d, check %s, field %q: %s.", failure.Call, failure.Check, failure.Path, failure.Reason)
			if failure.Check == "length" {
				feedback.WriteString(" The output limit cut the call. Use a smaller step.")
			}
		}
	}
	// Quote the bad call as data. A private assistant tool call would require a fabricated tool result.
	prompt, _ := json.Marshal(map[string]string{"role": "user", "content": feedback.String()})
	fields := maps.Clone(r.fields)
	fields["messages"], _ = json.Marshal(append(messages, prompt))
	for key, remaining := range r.limits {
		fields[key], _ = json.Marshal(remaining)
	}
	body, _ := json.Marshal(fields)
	return body
}
