package candidates

import (
	"maps"
	"path/filepath"
	"regexp"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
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

// Walk follows the calls of one model reply in their order.
// It holds the text of each file that the messages and the calls before establish.
type Walk struct {
	messages []openai.Message
	tools    verifier.Tools
	files    knownFiles
	position Position
	// repairOnly gives no request without a failed check whose code is known. The evidence chain sets it.
	repairOnly bool
}

// NewWalk starts at the first call of a reply to the messages.
func NewWalk(messages []openai.Message, tools verifier.Tools) *Walk {
	return &Walk{messages: messages, tools: tools, files: KnownText(messages, tools), position: TurnPosition(messages, tools)}
}

// NewChainWalk is NewWalk for the evidence chain: its requests only repair a file after a failed check.
func NewChainWalk(messages []openai.Message, tools verifier.Tools) *Walk {
	return &Walk{messages: messages, tools: tools, files: KnownText(messages, tools),
		position: ChainPosition(messages, tools), repairOnly: true}
}

// Position gives the place of the open turn in the stage order of the walk.
func (w *Walk) Position() Position { return w.position }

// Request gives the V3 request for one call of the reply that writes or edits a code file.
// It gives false when V3 has no work: another call, a file that is not a code file, an edit of a file
// with no known text, or a turn that used each stage. For the evidence chain, V3 also has no work without a
// failed check for which the messages show the code of the file.
func (w *Walk) Request(call openai.ToolCall, gate GateResult, limits *wire.V3Limits) (wire.V3GenerateRequest, bool) {
	if !w.tools.Map.Class(call.Function.Name).ChangesFile() {
		return wire.V3GenerateRequest{}, false
	}
	args := readArguments(call.Function, w.tools.Map)
	path := filepath.Clean(args.Path)
	before, known := w.files[path]
	after, ok := apply(args, before, known)
	if args.Path == "" || !ok || w.position.Stop ||
		turnpolicy.ClassifyFileTier(args.Path, after) < turnpolicy.Tier2Medium {
		return wire.V3GenerateRequest{}, false
	}

	others := maps.Clone(map[string]string(w.files))
	delete(others, path)
	request := wire.V3GenerateRequest{
		FilePath:       args.Path,
		BaselineCode:   before,
		ProjectContext: others,
		UserMessage:    taskText(w.messages, w.tools),
		Tier:           int(turnpolicy.Tier2Medium),
		Limits:         limits,
		Stages:         map[string]bool{}, // The endpoint adds each off stage to it. The object makes the service send its stage events.
	}
	if failures := failedAttempts(w.messages, w.tools, path, w.position.Failed); len(failures) > 0 {
		request.Turn = &wire.V3Turn{StartStage: w.position.Stage, Failures: failures}
		return request, true
	}
	if w.repairOnly {
		return wire.V3GenerateRequest{}, false
	}
	request.FirstReply = &wire.V3FirstReply{Code: after, GatesPassed: gate.Passed}
	if gate.Score != nil && gate.Threshold != nil {
		request.FirstReply.Score, request.FirstReply.DeliverThreshold = gate.Score, gate.Threshold
	}
	return request, true
}

// Deliver tells the walk the call that the client gets at this place of the reply.
// The walk expects that the call succeeds, so a later call sees the text that this call leaves.
// A call that does not tell its result removes each copy that it can change, as KnownText does.
func (w *Walk) Deliver(call openai.ToolCall) {
	args, class := readArguments(call.Function, w.tools.Map), w.tools.Map.Class(call.Function.Name)
	switch {
	case class.ChangesFile():
		w.files.change(args)
	case w.tools.Map.KeepsFiles(call.Function.Name):
	case class == toolmap.Shell && KeepsFiles(args.Command):
	default:
		clear(w.files)
	}
}

// Text gives the known text of a file.
func (w *Walk) Text(path string) (string, bool) {
	text, known := w.files[filepath.Clean(path)]
	return text, known
}

// EditCheck compares one edit with the known text of its file. The zero value means that the edit is not checked:
// the call is no edit, the text of the file is not known, or an argument is missing. Not checked is no pass.
type EditCheck struct {
	Checked bool
	Applies bool // The client can apply the edit.
	Matches int  // The number of places that hold the exact old text.
}

// CheckEdit tells if the client can apply an edit at this place of the reply. When the known text leaves a doubt, it accepts the edit.
func (w *Walk) CheckEdit(call openai.ToolCall) EditCheck {
	if w.tools.Map.Class(call.Function.Name) != toolmap.Edit {
		return EditCheck{}
	}
	args := readArguments(call.Function, w.tools.Map)
	text, known := w.files[filepath.Clean(args.Path)]
	if args.Path == "" || !known || args.OldText == nil || *args.OldText == "" || args.NewText == nil {
		return EditCheck{}
	}
	check := EditCheck{Checked: true, Matches: strings.Count(text, *args.OldText)}
	if check.Matches == 0 {
		text += "\n" // A read does not show the final newline, so an old text can hold one that the known text does not have.
		check.Matches = strings.Count(text, *args.OldText)
	}
	switch {
	case check.Matches == 0:
		check.Applies = strings.Contains(looseText(text), looseText(*args.OldText))
	case check.Matches == 1:
		check.Applies = true
	default:
		check.Applies = args.ReplaceAll
	}
	return check
}

var (
	// typographic holds the quotes, dashes and spaces that the client reads as their plain form when it looks for the old text.
	typographic = strings.NewReplacer(
		"\u2018", "'", "\u2019", "'", "\u201a", "'", "\u201b", "'",
		"\u201c", `"`, "\u201d", `"`, "\u201e", `"`, "\u201f", `"`,
		"\u2010", "-", "\u2011", "-", "\u2012", "-", "\u2013", "-", "\u2014", "-", "\u2015", "-", "\u2212", "-",
		"\u00a0", " ", "\u2002", " ", "\u2003", " ", "\u2004", " ", "\u2005", " ", "\u2006", " ", "\u2007", " ",
		"\u2008", " ", "\u2009", " ", "\u200a", " ", "\u202f", " ", "\u205f", " ", "\u3000", " ")
	lineEndSpaces = regexp.MustCompile(`(?m)[ \t\r\f\v]+$`)
)

// looseText removes the differences that the client ignores when the exact old text is not in the file.
func looseText(text string) string {
	return lineEndSpaces.ReplaceAllString(typographic.Replace(text), "")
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
