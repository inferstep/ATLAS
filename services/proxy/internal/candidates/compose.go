package candidates

import (
	"bytes"
	"encoding/json"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

// NewCall gives the client call that puts the V3 file in place of the result of the model's call.
// It keeps the call ID, the tool name and the path. known is the known text of the file before the call,
// or "" when it is not known. It gives false when there is no change to make or no safe way to make it.
func NewCall(call openai.ToolCall, known, v3File string) (openai.ToolCall, bool) {
	old := readArguments(call.Function.Arguments)
	if old.Path == "" || v3File == "" || strings.Contains(known+v3File, "\r") ||
		strings.TrimSuffix(known, "\n") == strings.TrimSuffix(v3File, "\n") {
		return openai.ToolCall{}, false
	}
	args := arguments{Path: old.Path}
	switch {
	case old.Content != nil:
		args.Content = &v3File
	case old.OldString != nil && known != "":
		before, after, ok := changedBlock(known, v3File)
		if !ok {
			return openai.ToolCall{}, false
		}
		args.OldString, args.NewString = &before, &after
	default:
		return openai.ToolCall{}, false
	}

	var text bytes.Buffer
	encoder := json.NewEncoder(&text)
	encoder.SetEscapeHTML(false) // The file text keeps <, > and & as the model writes them.
	if encoder.Encode(args) != nil {
		return openai.ToolCall{}, false
	}
	call.Function.Arguments = strings.TrimSuffix(text.String(), "\n")
	return call, true
}

// changedBlock gives the smallest block of whole lines that changed, as its old and its new text.
// The block grows by one line at a time, up and then down, until its old text occurs one time in the file.
func changedBlock(known, v3File string) (before, after string, ok bool) {
	oldLines := strings.Split(strings.TrimSuffix(known, "\n"), "\n")
	newLines := strings.Split(strings.TrimSuffix(v3File, "\n"), "\n")
	shorter := min(len(oldLines), len(newLines))
	start := 0 // the number of equal lines above the block
	for start < shorter && oldLines[start] == newLines[start] {
		start++
	}
	tail := 0 // the number of equal lines below the block
	for tail < shorter-start && oldLines[len(oldLines)-1-tail] == newLines[len(newLines)-1-tail] {
		tail++
	}
	for tail >= 0 {
		before = strings.Join(oldLines[start:len(oldLines)-tail], "\n")
		after = strings.Join(newLines[start:len(newLines)-tail], "\n")
		// An old or a new block with no line has no line break of its own, so it needs a line beside it.
		// A read does not show the final newline, so the count includes one more.
		if start < len(newLines)-tail && occurrences(known+"\n", before) == 1 {
			return before, after, true
		}
		if start > 0 {
			start--
		} else {
			tail--
		}
	}
	return "", "", false
}
