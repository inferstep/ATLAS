package candidates

import (
	"path/filepath"
	"slices"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/transcript"
	"github.com/itigges22/atlas-proxy/internal/turnpolicy"
	"github.com/itigges22/atlas-proxy/internal/verifier"
	"github.com/itigges22/atlas-proxy/internal/wire"
)

// GateResult is the result of the gates for the model reply. Score and Threshold are nil when not known.
type GateResult struct {
	Passed    bool
	Score     *float64
	Threshold *float64
}

// NewRequest gives the V3 request for a model reply that writes or edits one code file.
// It gives false when V3 has no work: another reply, a file that is not a code file, an edit of a file
// with no known text, or a turn that used each stage.
// shortcut: a reply with two or more calls gives no request, because each call needs the text that the
// call before it leaves. Check them one by one, in their order, when the endpoint sends such replies to V3.
func NewRequest(messages []openai.Message, tools verifier.Tools, reply openai.AssistantReply,
	gate GateResult, limits *wire.V3Limits) (wire.V3GenerateRequest, bool) {
	if len(reply.ToolCalls) != 1 || !slices.Contains(tools.Change, reply.ToolCalls[0].Function.Name) {
		return wire.V3GenerateRequest{}, false
	}
	args := readArguments(reply.ToolCalls[0].Function.Arguments)
	path := filepath.Clean(args.Path)
	files := KnownText(messages, tools)
	before, known := files[path]
	after, ok := args.apply(before, known)
	position := TurnPosition(messages, tools)
	if args.Path == "" || !ok || position.Stop ||
		turnpolicy.ClassifyFileTier(args.Path, after) < turnpolicy.Tier2Medium {
		return wire.V3GenerateRequest{}, false
	}

	delete(files, path)
	request := wire.V3GenerateRequest{
		FilePath:       args.Path,
		BaselineCode:   before,
		ProjectContext: files,
		UserMessage:    taskText(messages, tools),
		Tier:           int(turnpolicy.Tier2Medium),
		Limits:         limits,
	}
	if failures := failedAttempts(messages, tools, path, position.Failed); len(failures) > 0 {
		request.Turn = &wire.V3Turn{StartStage: position.Stage, Failures: failures}
		return request, true
	}
	request.FirstReply = &wire.V3FirstReply{Code: after, GatesPassed: gate.Passed}
	if gate.Score != nil && gate.Threshold != nil {
		request.FirstReply.Score, request.FirstReply.DeliverThreshold = gate.Score, gate.Threshold
	}
	return request, true
}

// taskText gives the last message that the user typed, or "" when there is none.
func taskText(messages []openai.Message, tools verifier.Tools) string {
	last := verifier.LastTypedMessage(messages, tools.ClientRows)
	if last < 0 {
		return ""
	}
	return messageText(messages[last])
}

// failedAttempts gives the text of the file before each failed check, with the result of that check.
// It leaves out a check with no known text of the file, because V3 refuses an attempt with no code.
func failedAttempts(messages []openai.Message, tools verifier.Tools, path string, failed []int) []wire.V3Failure {
	var failures []wire.V3Failure
	for _, i := range failed {
		if code := KnownText(messages[:i], tools)[path]; code != "" {
			failures = append(failures, wire.V3Failure{Code: code, Error: messageText(messages[i])})
		}
	}
	return failures
}

// messageText gives the text of one message, or "" when the message holds something else.
func messageText(message openai.Message) string {
	facts := transcript.Derive([]openai.Message{message}, transcript.AgentTurn, nil).Facts
	if len(facts) == 0 || facts[0].Text == nil {
		return ""
	}
	return *facts[0].Text
}
