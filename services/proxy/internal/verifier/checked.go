// Package verifier reads the end of a turn from the client messages alone.
// It reads no file of the client workspace and opens no network connection.
package verifier

import (
	"encoding/json"
	"path/filepath"
	"regexp"
	"slices"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/shellcmd"
	"github.com/itigges22/atlas-proxy/internal/transcript"
)

// State is the checked state of a turn: what the client results show about the changed files.
type State string

const (
	None      State = "none"      // the turn changed no file
	Unchecked State = "unchecked" // a changed file has no check run after its last change
	Passed    State = "passed"    // each changed file has a passed check run after its last change
	Failed    State = "failed"    // a changed file has a failed check run after its last change
)

// Tools names the tools of the client. The client of the profile changes files with "write" and "edit",
// and runs commands with "shell" (scripts/research/client_results.py).
// ClientRows comes from the same client profile: it names no tool, but it tells where the open turn starts.
type Tools struct {
	Change []string
	Shell  string
	// ClientRows holds the starts of the user rows that the client writes itself. Such a row does not end
	// the open turn. With nil, each user row is a typed row.
	ClientRows []string
}

// CheckedState gives the checked state of the open turn: the messages after the last typed user message.
// Only client tool results set the state. The words of the model never do.
func CheckedState(messages []openai.Message, tools Tools) State {
	checks, _ := checkTurn(messages, tools)
	return checks.state()
}

// FailedChecks gives the index in messages of each failed check result of the open turn, oldest first.
// A failed check is a check run that fails and is the first deciding run of a changed file since
// its last change. The same failing run again, with no change between, is no new failed check.
func FailedChecks(messages []openai.Message, tools Tools) []int {
	_, failed := checkTurn(messages, tools)
	return failed
}

// checkRun is the deciding run of one changed file: the last check run that covers it.
type checkRun struct {
	passed bool
	byTest bool // it reaches the file through a test file or a test runner
}

// turnChecks holds, for each changed file, its deciding run, or nil when no run covers its last change.
type turnChecks map[string]*checkRun

// checkTurn also gives the index in messages of each failed check result (FailedChecks).
func checkTurn(messages []openai.Message, tools Tools) (turnChecks, []int) {
	start := LastTypedMessage(messages, tools.ClientRows) + 1
	turn := messages[start:]
	history := transcript.Derive(turn, transcript.AgentTurn, nil)
	checks := turnChecks{}
	var failed []int
	for _, result := range history.Facts {
		call, ok := history.CallForResult(result)
		if !ok || result.Text == nil {
			continue
		}
		switch {
		case slices.Contains(tools.Change, call.Name):
			file := argument(call, "path")
			if file != "" && Succeeded(*result.Text, false) {
				checks[filepath.Clean(file)] = nil // A new change needs a new check run.
			}
		case call.Name == tools.Shell:
			command := argument(call, "command")
			passed := Succeeded(*result.Text, true)
			if checks.addRun(command, passed) && !passed {
				failed = append(failed, start+result.Message)
			}
		}
	}
	return checks, failed
}

func (checks turnChecks) state() State {
	if len(checks) == 0 {
		return None
	}
	state := Passed
	for _, run := range checks {
		switch {
		case run != nil && !run.passed:
			return Failed
		case run == nil:
			state = Unchecked
		}
	}
	return state
}

// addRun makes a check run the deciding run of each changed file that it covers.
// A check run ran the program or its tests, and its line reports that exit status.
// It reports whether the run is the first deciding run of a file since the last change of that file.
func (checks turnChecks) addRun(command string, passed bool) (first bool) {
	evidence := shellcmd.ClassifyCommandEvidence(command)
	if !evidence.Kind.Verifies() || evidence.Masked {
		return false
	}
	words := commandWords(evidence.Covering)
	// shortcut: no Go file is a candidate, because RunnerEntries reads the package folder to find
	// the test files of `go test`, and this package reads no file of the client workspace.
	// Upgrade when the messages can show the test files of a Go package.
	var candidates []string
	for file := range checks {
		if filepath.Ext(file) != ".go" {
			candidates = append(candidates, file)
		}
	}
	discovered := shellcmd.RunnerEntries(strings.Join(evidence.Covering, " && "), "", candidates)
	for file := range checks {
		named := slices.ContainsFunc(words, func(word string) bool { return filepath.Base(word) == filepath.Base(file) })
		byTest := slices.ContainsFunc(words, func(word string) bool { return namesTestOf(word, file) }) ||
			slices.Contains(discovered, file)
		if named || byTest {
			first = first || checks[file] == nil
			checks[file] = &checkRun{passed: passed, byTest: byTest}
		}
	}
	return first
}

// commandWords gives the words of the covering segments of a command.
func commandWords(segments []string) []string {
	var words []string
	for _, segment := range segments {
		for _, word := range shellcmd.ShellFields(segment) {
			// A pytest node such as test_shapes.py::test_area names its file.
			file, _, _ := strings.Cut(word, "::")
			words = append(words, file)
		}
	}
	return words
}

// namesTestOf reports whether a word names a test file whose name holds the stem of the file:
// test_shapes.py and shapes_test.go hold the stem of shapes.py and shapes.go.
func namesTestOf(word, file string) bool {
	name := filepath.Base(word)
	parts := strings.FieldsFunc(name, func(r rune) bool { return r == '_' || r == '.' || r == '-' })
	if !slices.Contains(parts, "test") && !slices.Contains(parts, "spec") {
		return false
	}
	stem := strings.TrimSuffix(filepath.Base(file), filepath.Ext(file))
	return regexp.MustCompile(`(^|[._-])` + regexp.QuoteMeta(stem) + `([._-]|$)`).MatchString(name)
}

// LastTypedMessage gives the index of the last user row that the client did not write itself, or -1.
func LastTypedMessage(messages []openai.Message, clientRows []string) int {
	for i := len(messages) - 1; i >= 0; i-- {
		if messages[i].Role == "user" && !transcript.ClientWritten(messages[i], clientRows) {
			return i
		}
	}
	return -1
}

// argument reads one string argument of a tool call. Arguments that are not a JSON object give "".
func argument(call transcript.Fact, name string) string {
	var arguments map[string]any
	if json.Unmarshal([]byte(call.Arguments), &arguments) != nil {
		return ""
	}
	value, _ := arguments[name].(string)
	return value
}
