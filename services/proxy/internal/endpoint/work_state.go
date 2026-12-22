package endpoint

import (
	"context"
	"fmt"
	"strings"
	"unicode/utf8"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

// The work state block tells the model what the client messages show about the open turn.
// The form and the rules of the block are in docs/reports/4.0/evidence-chain.md.
const (
	namedFiles       = 10 // The largest number of changed files that the block and the completion note name.
	commandsToAskFor = 3  // The block asks for a test until the model ran this number of shell commands after its last change.
)

// workState is the block of one request.
type workState struct {
	facts verifier.WorkFacts
	asked bool   // The block asks for a test.
	text  string // The text that the endpoint adds to the last message.
	body  []byte // The engine request with the block.
}

// withWorkState adds the block to the last message of body. It gives nil when the request gets no block.
func (h ChatCompletions) withWorkState(messages []openai.Message, body []byte) *workState {
	facts, ok := h.workFacts(messages)
	if !ok {
		return nil
	}
	request, err := decodeChat(body)
	// A private repair of a tool call adds one message to the messages of the client. It gets no block.
	if err != nil || len(request.messages) != len(messages) {
		return nil
	}
	ask := testRequest(facts)
	state := workState{facts: facts, asked: ask != "", text: "\n\n" + workStateText(facts) + ask}
	if !appendMessageText(request, len(messages)-1, state.text) {
		return nil
	}
	state.body = request.encode()
	return &state
}

// workFacts reads the facts of the open turn. It gives false with the switch off, for a compaction request,
// and for a turn with no applied change.
func (h ChatCompletions) workFacts(messages []openai.Message) (verifier.WorkFacts, bool) {
	if !h.EvidenceChain || h.compaction(messages) {
		return verifier.WorkFacts{}, false
	}
	facts := verifier.ReadWorkFacts(messages, verifier.Tools{Map: profiles.Tools, ClientRows: profiles.Compaction.ClientRows})
	return facts, len(facts.ChangedFiles) > 0
}

// changedFileNames names at most namedFiles files.
func changedFileNames(files []string) string {
	names := strings.Join(files[:min(len(files), namedFiles)], ", ")
	if others := len(files) - namedFiles; others > 0 {
		names += fmt.Sprintf(" and %d more", others)
	}
	return names
}

// exitText selects the words for the exit of a test command: line when the client shows its exit line,
// hidden when a later command hides the exit status, and missing when the client gave no exit line.
func exitText(test *verifier.TestRun, line, hidden, missing string) string {
	switch {
	case test.StatusHidden:
		return hidden
	case test.ExitLine == "":
		return missing
	default:
		return line
	}
}

// workStateText writes the facts of the block. A line with no fact is left out.
func workStateText(facts verifier.WorkFacts) string {
	var text strings.Builder
	recognized := "none recognized"
	if facts.Tests > 0 {
		recognized = "recognized"
	}
	fmt.Fprintf(&text, "Work state of this turn (facts from the messages):\n- Changed files: %s\n- Test command after the last change: %s\n",
		changedFileNames(facts.ChangedFiles), recognized)
	test := facts.LastTest
	if test == nil {
		return text.String()
	}
	fmt.Fprintf(&text, "- Last test command: %s\n", exitText(test, test.ExitLine,
		"the exit status is hidden by a later command", "the client gave no exit line"))
	if test.ErrorLine != "" {
		fmt.Fprintf(&text, "- First error line of that test: %s\n", test.ErrorLine)
	}
	if !test.Collected {
		text.WriteString("- That test command collected no test.\n")
	}
	return text.String()
}

// testRequest asks for a test of the current request, or gives "". It stops after some shell commands,
// so that a workspace with no possible test causes no loop.
func testRequest(facts verifier.WorkFacts) string {
	if facts.Tests > facts.EmptyTests || facts.ShellCommands >= commandsToAskFor {
		return ""
	}
	return "Before you report this work as finished, run a test of the current request with your tools: a test of the project or, if there is none, a command with assert statements that compare the result with the request.\n"
}

// maskWithWorkState runs masking on the request with the block. When that request does not fit the budget
// with whole results, it leaves the block out: a cut of the middle of a result could also cut the block.
func (h ChatCompletions) maskWithWorkState(ctx context.Context, id string, messages []openai.Message,
	base, body []byte, cut cutReasoningReport) ([]byte, maskReport) {
	state := h.withWorkState(messages, body)
	if state == nil {
		return h.maskWithCutReasoning(ctx, id, messages, base, body, cut)
	}
	sent, report := h.mask(ctx, messages, state.body)
	switch report.outcome {
	case "count_failed", "engine_unavailable":
		return sent, report // engineBody sends base instead.
	case "overflow_cut", "overflow_unfitted":
		h.logWorkState(id, "over_budget", state)
		sent, report = h.maskWithCutReasoning(ctx, id, messages, base, body, cut)
		report.unmasked = state.body // A request with a packet can have room for the block.
		return sent, report
	}
	h.logWorkState(id, "added", state)
	h.logCutReasoning(id, cut)
	return sent, report
}

// logWorkState logs only numbers: no file name, no command and no result text.
func (h ChatCompletions) logWorkState(id, outcome string, state *workState) {
	h.Logger.Info("chat request", "request_id", id, "stage", "work_state", "outcome", outcome,
		"changed_files", len(state.facts.ChangedFiles), "checks_after_change", state.facts.Tests,
		"none_collected", state.facts.EmptyTests, "asked", state.asked, "added_chars", utf8.RuneCountInString(state.text))
}
