// Package relevance is the session index: it splits the earlier calls of a session and their results into regions,
// and it ranks the regions by a text match with the current request.
// It keeps nothing between two requests. It calls no model, opens no file and writes no log line.
// docs/reports/4.0/session-index.md has the rules, and docs/reports/4.0/session-recall.md has the rules of the recall.
package relevance

import (
	"encoding/json"
	"maps"
	"slices"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/candidates"
	"github.com/itigges22/atlas-proxy/internal/ledger"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
	"github.com/itigges22/atlas-proxy/internal/transcript"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

const (
	regionLines = 20 // The largest number of lines of one region.
	// The limits of the query, in characters.
	queryResultLimit = 2000 // The end of the newest call with its result.
	queryCallLimit   = 1000 // The start of the arguments of each of the last three calls.
)

// Call is one tool call with its result.
type Call struct {
	ledger.Place        // The place of the result.
	Name         string // The name of the tool, as the model wrote it.
	Path         string // Empty when the call names no file.
	Arguments    string // The other text arguments, without the text of a write or an edit.
	Text         string // The name, the arguments and the result, word for word.
	Written      string // What the model wrote in the call: the path, the new text and the other text arguments.

	complete bool // The call shows the complete text of its file.
	changes  bool // The call changed its file.
}

// Region is a part of the text of one call.
type Region struct {
	Call        Call
	Text        string
	FileChanged bool // A later write or edit changed the file of the call, or any file when the call names no file.
}

// Calls gives each call with a text result, in the order of the messages.
func Calls(messages []openai.Message, tools toolmap.Map, clientTexts session.CompactionRules) []Call {
	history := ledger.History(messages, clientTexts)
	var calls []Call
	for _, fact := range history.Facts {
		if request, ok := history.CallForResult(fact); ok && fact.Text != nil {
			calls = append(calls, newCall(request, fact, tools))
		}
	}
	return calls
}

func newCall(request, result transcript.Fact, tools toolmap.Map) Call {
	args, _ := tools.CallArguments(request.Name, request.Arguments) // An argument of a wrong type stays empty.
	var newText string
	if args.Content != nil {
		newText = *args.Content
	} else if args.NewText != nil {
		newText = *args.NewText
	}
	call := Call{
		Place: ledger.Place{Task: result.Task, Request: result.Request, Message: result.Message},
		Name:  request.Name, Path: args.Path, Arguments: otherArguments(request.Arguments, args.Path, newText),
	}
	call.Written = call.Path + "\n" + newText + "\n" + call.Arguments
	call.Text = call.Name + " " + call.Path + "\n" + call.Arguments + "\n" + newText + "\n" + *result.Text

	succeeded := verifier.Succeeded(*result.Text, false)
	class := tools.Class(request.Name)
	call.changes = succeeded && class.ChangesFile()
	call.complete = succeeded && class == toolmap.Write && tools.KnownResult(request.Name, *result.Text)
	if class == toolmap.Read {
		_, call.complete = candidates.CompleteText(args, *result.Text, tools[request.Name].CompleteRead)
	}
	return call
}

// otherArguments joins the text arguments that are not the path and not the new text, in the order of their names.
// Arguments that are not a JSON object stay as they are.
func otherArguments(arguments, path, newText string) string {
	var values map[string]any
	if json.Unmarshal([]byte(arguments), &values) != nil {
		return arguments
	}
	var texts []string
	for _, name := range slices.Sorted(maps.Keys(values)) {
		if text, ok := values[name].(string); ok && text != path && text != newText {
			texts = append(texts, text)
		}
	}
	return strings.Join(texts, " ")
}

// Regions gives the regions that can enter a prompt, in the order of the messages. The prompt shows the messages from
// the index keptFrom on word for word, and it shows the text of the files in shown.
func Regions(calls []Call, keptFrom int, shown []ledger.File) []Region {
	var regions []Region
	for i, call := range calls {
		if call.Message >= keptFrom {
			break
		}
		inShownFile := slices.ContainsFunc(shown, func(file ledger.File) bool { return call.namesFile(file.Path) })
		hasNewerCopy := slices.ContainsFunc(calls[i+1:], func(later Call) bool { return later.complete && call.namesFile(later.Path) })
		if inShownFile || hasNewerCopy {
			continue
		}
		fileChanged := slices.ContainsFunc(calls[i+1:], func(later Call) bool {
			return later.changes && (call.Path == "" || call.namesFile(later.Path))
		})
		for lines := range slices.Chunk(strings.Split(call.Text, "\n"), regionLines) {
			regions = append(regions, Region{Call: call, Text: strings.Join(lines, "\n"), FileChanged: fileChanged})
		}
	}
	return regions
}

// namesFile tells if the call names the file. A call with no path names no file.
func (c Call) namesFile(path string) bool {
	return c.Path != "" && path != "" && ledger.SameFile(c.Path, path)
}

// Query gives the text that the rank compares with the regions: the request of the user, the end of the newest call with
// its result, and the start of what the model wrote in each of the last three calls.
func Query(request string, calls []Call) string {
	parts := []string{request}
	if len(calls) > 0 {
		newest := []rune(calls[len(calls)-1].Text)
		parts = append(parts, string(newest[max(0, len(newest)-queryResultLimit):]))
	}
	for _, call := range calls[max(0, len(calls)-3):] {
		written := []rune(call.Written)
		parts = append(parts, string(written[:min(len(written), queryCallLimit)]))
	}
	return strings.Join(parts, "\n")
}
