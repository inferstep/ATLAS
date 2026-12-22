package endpoint

import (
	"encoding/json"
	"regexp"
	"strings"
	"unicode"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

// The completion note tells the user what the client messages show about a turn that ends. The model never reads it.
// The form and the rules of the note are in docs/reports/4.0/evidence-chain.md.

// noteStart starts each note. scripts/eval/phase0_relay.py finds the note by the same text.
const noteStart = "ATLAS note: changed files: "

// returnedNote finds a note: a paragraph that starts with noteStart, to the end of its line.
var returnedNote = regexp.MustCompile(`(?:^|\n\n)` + noteStart + `[^\n]*`)

// withNote gives the reply for the client: the final reply of a turn with an applied change has the note at its end.
// message keeps the text of the model, because the session store saves it.
func (run *formRun) withNote(reply formCandidate) formCandidate {
	toolCalls := len(reply.selected.ToolCalls) + len(reply.message.ToolCalls)
	// At Level 0 the client gets the reply of the engine unchanged.
	if reply.selected.FinishReason != "stop" || toolCalls > 0 || run.fields.passThrough {
		return reply
	}
	facts, ok := run.workFacts(run.fields.Messages)
	if !ok {
		return reply
	}
	text := noteText(facts)
	if model := reply.message.Content; model != nil && *model != "" {
		text = *model + "\n\n" + text
	}
	reply.selected.Content = &text
	if reply.complete != nil {
		reply.complete = completeWithText(reply.complete, text)
	}
	run.Logger.Info("chat request", "request_id", run.id, "stage", "completion_note", "outcome", "added",
		"changed_files", len(facts.ChangedFiles), "checks_after_change", facts.Tests)
	return reply
}

// noteText writes the note in one line. It gives only facts: it never says that a test passed or that the work is correct.
func noteText(facts verifier.WorkFacts) string {
	note := noteStart + changedFileNames(facts.ChangedFiles) + "."
	// LastTest can be from before the last change, so the count decides.
	if facts.Tests == 0 {
		note += " No test command was recognized after the last change."
	} else {
		note += " " + exitText(facts.LastTest,
			`The last test command after the last change ended with "`+facts.LastTest.ExitLine+`".`,
			"The exit status of the last test command after the last change is hidden by a later command.",
			"The client gave no exit line for the last test command after the last change.")
		if !facts.LastTest.Collected {
			note += " That command collected no test."
		}
	}
	// A file name can hold a new line.
	return strings.Map(func(r rune) rune {
		if unicode.IsControl(r) {
			return ' '
		}
		return r
	}, note)
}

// completeWithText replaces the text in a complete engine reply. Each other field keeps its value, also an unknown one.
func completeWithText(complete []byte, text string) []byte {
	var reply, message map[string]json.RawMessage
	var choices []map[string]json.RawMessage
	if json.Unmarshal(complete, &reply) != nil || json.Unmarshal(reply["choices"], &choices) != nil ||
		len(choices) != 1 || json.Unmarshal(choices[0]["message"], &message) != nil || message == nil {
		return complete
	}
	message["content"] = encodeJSON(text)
	choices[0]["message"] = encodeJSON(message)
	reply["choices"] = encodeJSON(choices)
	return encodeJSON(reply)
}

// removeNote removes the notes that the client sent back in one message: in a reply, or in the checkpoint row that
// the client writes after a compaction. It reports whether the message changed.
func removeNote(message openai.Message) (openai.Message, bool) {
	mark := profiles.Compaction.Checkpoint
	checkpoint := message.Role == "user" && mark != "" && strings.HasPrefix(strings.TrimSpace(textOf(message.Content)), mark)
	if message.Role != "assistant" && !checkpoint {
		return message, false
	}
	content, changed := editText(message.Content, func(text string) string {
		if checkpoint {
			text = separateEntryNotes(text)
		}
		return returnedNote.ReplaceAllLiteralString(text, "")
	})
	message.Content = content
	return message, changed
}

// separateEntryNotes makes a paragraph of a note that directly follows an entry marker of the client.
// The checkpoint holds such an entry for a reply that was only the note.
func separateEntryNotes(checkpoint string) string {
	for _, marker := range profiles.Compaction.EntryMarkers {
		checkpoint = strings.ReplaceAll(checkpoint, "\n"+marker+noteStart, "\n"+marker+"\n\n"+noteStart)
	}
	return checkpoint
}

// editText changes a string content, or the text of each text part, with edit. It reports whether a text changed.
func editText(content json.RawMessage, edit func(string) string) (json.RawMessage, bool) {
	var text string
	if json.Unmarshal(content, &text) == nil {
		if edited := edit(text); edited != text {
			return encodeJSON(edited), true
		}
		return content, false
	}
	var parts []map[string]json.RawMessage
	if json.Unmarshal(content, &parts) != nil {
		return content, false
	}
	changed := false
	for _, part := range parts {
		var partText string
		if json.Unmarshal(part["text"], &partText) != nil {
			continue
		}
		if edited := edit(partText); edited != partText {
			part["text"] = encodeJSON(edited)
			changed = true
		}
	}
	if !changed {
		return content, false
	}
	return encodeJSON(parts), true
}
