package verifier

import (
	"encoding/json"
	"slices"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
)

// The tools of OpenCode 2.2.7.
var openCode = Tools{Map: profiles.Tools}

func TestCheckedState(t *testing.T) {
	for _, test := range []struct {
		name     string
		messages []openai.Message
		want     State
	}{
		{"a passed run of the unchanged test file checks the change", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", "Edit applied successfully."),
			call("r", "shell", "command", "python3 -m pytest test_shapes.py"), result("r", "3 passed in 0.02s"),
		}, Passed},
		{"a test file of another file does not check the change", []openai.Message{
			user("Fix b."),
			call("e", "edit", "path", "b.py"), result("e", "Edit applied successfully."),
			call("r", "shell", "command", "python3 -m pytest test_a.py"), result("r", "2 passed in 0.01s"),
		}, Unchecked},
		{"a run before the last change does not check it", []openai.Message{
			user("Fix the area."),
			call("e1", "edit", "path", "shapes.py"), result("e1", "Edit applied successfully."),
			call("r", "shell", "command", "python3 -m pytest test_shapes.py"), result("r", "3 passed in 0.02s"),
			call("e2", "edit", "path", "shapes.py"), result("e2", "Edit applied successfully."),
		}, Unchecked},
		{"a failed run after the change fails it", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", "Edit applied successfully."),
			call("r", "shell", "command", "python3 -m pytest test_shapes.py"), result("r", "1 failed, 2 passed in 0.03s"),
		}, Failed},
		{"the last covering run decides", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", "Edit applied successfully."),
			call("r1", "shell", "command", "python3 -m pytest test_shapes.py"), result("r1", "1 failed, 2 passed in 0.03s"),
			call("r2", "shell", "command", "python3 -m pytest test_shapes.py"), result("r2", "3 passed in 0.02s"),
		}, Passed},
		{"a pipe hides the exit status of the tests", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", "Edit applied successfully."),
			call("r", "shell", "command", "pytest test_shapes.py | tail"), result("r", "3 passed in 0.02s"),
		}, Unchecked},
		{"an edit that the client refused is no change", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", `{"error":{"message":"missing"}}`),
		}, None},
		{"the words of the model are no check", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", "Edit applied successfully."),
			{Role: "assistant", Content: json.RawMessage(`"Done. All tests pass."`)},
		}, Unchecked},
		{"a run that covers one of two changed files", []openai.Message{
			user("Fix both shapes."),
			call("w", "write", "path", "circle.py"), result("w", "Wrote file successfully."),
			call("e", "edit", "path", "shapes.py"), result("e", "Edit applied successfully."),
			call("r", "shell", "command", "python3 shapes.py"), result("r", "area 12"),
		}, Unchecked},
		{"a turn with no change", []openai.Message{
			user("What is in the folder?"),
			call("r", "shell", "command", "ls"), result("r", "shapes.py"),
		}, None},
		{"a change before the last user message is in an earlier turn", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", "Edit applied successfully."),
			user("Thanks. That is all."),
		}, None},
	} {
		if got := CheckedState(test.messages, openCode); got != test.want {
			t.Errorf("%s: got %q, want %q", test.name, got, test.want)
		}
	}
}

func TestFailedChecks(t *testing.T) {
	for _, test := range []struct {
		name     string
		messages []openai.Message
		want     []int
	}{
		{"a failing run after a change counts", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", "Edit applied successfully."),
			call("r", "shell", "command", "python3 -m pytest test_shapes.py"), result("r", "1 failed, 2 passed in 0.03s"),
		}, []int{4}},
		{"the same failing run again with no change does not count", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", "Edit applied successfully."),
			call("r1", "shell", "command", "python3 -m pytest test_shapes.py"), result("r1", "1 failed, 2 passed in 0.03s"),
			call("r2", "shell", "command", "python3 -m pytest test_shapes.py"), result("r2", "1 failed, 2 passed in 0.03s"),
		}, []int{4}},
		{"a failing run before any change does not count", []openai.Message{
			user("Fix the area."),
			call("r", "shell", "command", "python3 -m pytest test_shapes.py"), result("r", "1 failed, 2 passed in 0.03s"),
		}, nil},
		{"a read does not count", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", "Edit applied successfully."),
			call("r", "read", "filePath", "shapes.py"), result("r", "Error: no such file"),
		}, nil},
		{"a passed run does not count", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", "Edit applied successfully."),
			call("r", "shell", "command", "python3 -m pytest test_shapes.py"), result("r", "3 passed in 0.02s"),
		}, nil},
		{"a change and then a failing run again counts once more", []openai.Message{
			user("Fix the area."),
			call("e1", "edit", "path", "shapes.py"), result("e1", "Edit applied successfully."),
			call("r1", "shell", "command", "python3 -m pytest test_shapes.py"), result("r1", "1 failed, 2 passed in 0.03s"),
			call("e2", "edit", "path", "shapes.py"), result("e2", "Edit applied successfully."),
			call("r2", "shell", "command", "python3 -m pytest test_shapes.py"), result("r2", "1 failed, 2 passed in 0.03s"),
		}, []int{4, 8}},
		{"a new user message starts at no failed check", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", "Edit applied successfully."),
			call("r", "shell", "command", "python3 -m pytest test_shapes.py"), result("r", "1 failed, 2 passed in 0.03s"),
			user("Now fix the perimeter."),
		}, nil},
	} {
		if got := FailedChecks(test.messages, openCode); !slices.Equal(got, test.want) {
			t.Errorf("%s: got %v, want %v", test.name, got, test.want)
		}
	}
}

// A failed check stays in the open turn after a row that the client writes itself. A typed row ends the turn.
func TestClientRowKeepsTheOpenTurn(t *testing.T) {
	const clientRow = "Your last response hit the output token limit (stop reason: length). " +
		"Do not apologize, recap, or repeat yourself. Break the remaining work into smaller pieces."
	withClientRows := openCode
	withClientRows.ClientRows = []string{"Your last response hit the output token limit"}
	for _, test := range []struct {
		name       string
		lastRow    string
		tools      Tools
		wantState  State
		wantFailed []int
	}{
		{"client row, with the list", clientRow, withClientRows, Failed, []int{4}},
		{"client row, without the list", clientRow, openCode, None, nil},
		{"typed row, with the list", "Thanks. That is all.", withClientRows, None, nil},
		{"typed row, without the list", "Thanks. That is all.", openCode, None, nil},
	} {
		messages := []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", "Edit applied successfully."),
			call("r", "shell", "command", "python3 -m pytest test_shapes.py"), result("r", "1 failed, 2 passed in 0.03s"),
			{Role: "assistant", Content: json.RawMessage(`"One test still"`)},
			user(test.lastRow),
		}
		if got := CheckedState(messages, test.tools); got != test.wantState {
			t.Errorf("%s: got state %q, want %q", test.name, got, test.wantState)
		}
		if got := FailedChecks(messages, test.tools); !slices.Equal(got, test.wantFailed) {
			t.Errorf("%s: got failed checks %v, want %v", test.name, got, test.wantFailed)
		}
	}
}

func user(text string) openai.Message {
	content, _ := json.Marshal(text)
	return openai.Message{Role: "user", Content: content}
}

// call is an assistant message with one tool call that has one string argument.
func call(id, tool, name, value string) openai.Message {
	arguments, _ := json.Marshal(map[string]string{name: value})
	return openai.Message{Role: "assistant", ToolCalls: []openai.ToolCall{
		{ID: id, Type: "function", Function: openai.FunctionCall{Name: tool, Arguments: string(arguments)}},
	}}
}

func result(id, text string) openai.Message {
	content, _ := json.Marshal(text)
	return openai.Message{Role: "tool", ToolCallID: id, Content: content}
}
