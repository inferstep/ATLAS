package openai

import (
	"bytes"
	"encoding/json"
	"regexp"
	"slices"
	"strings"
)

// progressMark starts each status line that ATLAS writes into the reasoning text of a managed stream.
const progressMark = "ATLAS: "

// A status line is the mark, a stage name, then optionally " (candidate N)", then optionally ", N s".
var progressLine = regexp.MustCompile("^" + progressMark + `(.+?)(?: \(candidate (\d+)\))?(?:, \d+ s)?$`)

// readProgress reports whether line is a status line. candidate is empty when the line has no candidate number.
func readProgress(line string) (stage, candidate string, ok bool) {
	match := progressLine.FindStringSubmatch(strings.TrimRight(line, "\r\n"))
	if match == nil {
		return "", "", false
	}
	return match[1], match[2], true
}

// CleanHistory removes the progress text that a client sent back in one assistant message of the history.
// Without it the model reads the drafts that ATLAS did not deliver as its own earlier answer.
// It reports whether the message changed. A message with another role never changes.
func CleanHistory(message Message) (Message, bool) {
	if message.Role != "assistant" {
		return message, false
	}
	reasoning := cleanReasoning(message.ReasoningContent)
	content, partsRemoved := cleanContent(message.Content)
	changed := partsRemoved || reasoning != message.ReasoningContent
	message.ReasoningContent, message.Content = reasoning, content
	return message, changed
}

// cleanReasoning removes each status line and the thinking of each candidate that ATLAS did not deliver.
// The line "selected (candidate N)" names the delivered candidate. Text after a line with no candidate number stays.
func cleanReasoning(text string) string {
	lines := strings.SplitAfter(text, "\n")
	delivered, found := "", false
	for _, line := range lines {
		stage, candidate, ok := readProgress(line)
		found = found || ok
		if ok && stage == "selected" {
			delivered = candidate
		}
	}
	if !found {
		return text
	}
	var kept strings.Builder
	keep := true
	for _, line := range lines {
		if _, candidate, ok := readProgress(line); ok {
			keep = candidate == "" || candidate == delivered
		} else if keep {
			kept.WriteString(line)
		}
	}
	// The engine returns the thinking with its last newline, and the chat template of the model writes that newline again.
	// Without this trim, the model reads two newlines where it wrote one, and the engine cannot reuse its last reply.
	return strings.TrimSpace(kept.String())
}

// cleanContent removes each text part that is a returned progress stream: a client can send the reasoning text back
// as a text part before the answer part. Content that is a string is not changed.
func cleanContent(content json.RawMessage) (json.RawMessage, bool) {
	var parts []json.RawMessage
	if json.Unmarshal(content, &parts) != nil {
		return content, false
	}
	var kept [][]byte
	for _, raw := range parts {
		var part struct{ Type, Text string }
		if json.Unmarshal(raw, &part) == nil && part.Type == "text" && startsWithProgress(part.Text) {
			continue
		}
		kept = append(kept, raw)
	}
	if len(kept) == len(parts) {
		return content, false
	}
	// The kept parts keep their bytes.
	return slices.Concat([]byte("["), bytes.Join(kept, []byte(",")), []byte("]")), true
}

// startsWithProgress reports whether the first non-empty line of text is a status line.
func startsWithProgress(text string) bool {
	for line := range strings.SplitSeq(text, "\n") {
		if strings.TrimSpace(line) != "" {
			_, _, ok := readProgress(line)
			return ok
		}
	}
	return false
}
