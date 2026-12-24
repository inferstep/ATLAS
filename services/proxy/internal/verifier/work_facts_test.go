package verifier

import (
	"reflect"
	"slices"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

func TestReadWorkFacts(t *testing.T) {
	const applied = "Edit applied successfully."
	for _, test := range []struct {
		name     string
		messages []openai.Message
		want     WorkFacts
	}{
		{"a turn with no change", []openai.Message{
			user("What is in the folder?"),
			call("r", "shell", "command", "ls"), result("r", "shapes.py"),
		}, WorkFacts{ShellCommands: 1}},
		{"an edit that the client refused is no change", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", `{"error":{"message":"missing"}}`),
		}, WorkFacts{}},
		{"the latest changed file is first and has one place", []openai.Message{
			user("Fix the shapes."),
			call("e1", "edit", "path", "circle.py"), result("e1", applied),
			call("w", "write", "path", "square.py"), result("w", "Wrote file successfully."),
			call("e2", "edit", "path", "./circle.py"), result("e2", applied),
		}, WorkFacts{ChangedFiles: []string{"circle.py", "square.py"}}},
		{"a failed test after the change", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", applied),
			call("r", "shell", "command", "PYTHONPATH=. pytest"),
			result("r", "    def test_area():\nE   assert 3 == 4\nE   AssertionError\n1 failed\n\nExit code: 1"),
		}, WorkFacts{ChangedFiles: []string{"shapes.py"}, ShellCommands: 1, Tests: 1,
			LastTest: &TestRun{ExitLine: "Exit code: 1", ErrorLine: "E   assert 3 == 4", Collected: true}, FailedChecks: []int{4}}},
		{"a test with no exit line", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", applied),
			call("r", "shell", "command", "pytest"), result("r", "3 passed in 0.02s"),
		}, WorkFacts{ChangedFiles: []string{"shapes.py"}, ShellCommands: 1, Tests: 1, LastTest: &TestRun{Collected: true}}},
		{"a test that collected no test", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", applied),
			call("r", "shell", "command", "pytest"), result("r", "collected 0 items\n\nExit code: 5"),
		}, WorkFacts{ChangedFiles: []string{"shapes.py"}, ShellCommands: 1, Tests: 1, EmptyTests: 1,
			LastTest: &TestRun{ExitLine: "Exit code: 5"}}},
		{"a change after the test starts the counts again and keeps the last test", []openai.Message{
			user("Fix the area."),
			call("e1", "edit", "path", "shapes.py"), result("e1", applied),
			call("r", "shell", "command", "pytest"), result("r", "ValueError: no radius\nExit code: 1"),
			call("e2", "edit", "path", "shapes.py"), result("e2", applied),
			call("l", "shell", "command", "ls"), result("l", "shapes.py"),
		}, WorkFacts{ChangedFiles: []string{"shapes.py"}, ShellCommands: 1,
			LastTest: &TestRun{ExitLine: "Exit code: 1", ErrorLine: "ValueError: no radius", Collected: true}, FailedChecks: []int{4}}},
		{"a new typed message starts the state again", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", applied),
			user("What did you change?"),
		}, WorkFacts{}},
		{"a row of the client keeps the state", []openai.Message{
			user("Fix the area."),
			call("e", "edit", "path", "shapes.py"), result("e", applied),
			user("<system-update>The date changed.</system-update>"),
		}, WorkFacts{ChangedFiles: []string{"shapes.py"}}},
		{"after a compaction, only the messages that the client still sends count", []openai.Message{
			user("The summary: the model changed shapes.py."),
			call("e", "edit", "path", "circle.py"), result("e", applied),
		}, WorkFacts{ChangedFiles: []string{"circle.py"}}},
	} {
		t.Run(test.name, func(t *testing.T) {
			got := ReadWorkFacts(test.messages, Tools{Map: openCode.Map, ClientRows: []string{"<system-update>"}})
			if len(got.ChangedFiles) == 0 {
				got.ChangedFiles = nil
			}
			if !reflect.DeepEqual(got, test.want) {
				t.Errorf("got %+v with test %+v, want %+v with test %+v", got, got.LastTest, test.want, test.want.LastTest)
			}
		})
	}
}

// Only the first row has a failed check. Each other row breaks one condition of docs/reports/4.0/evidence-chain.md.
func TestTheConditionsOfAFailedCheckOfTheEvidenceChain(t *testing.T) {
	change := []openai.Message{call("e", "edit", "path", "shapes.py"), result("e", "Edit applied successfully.")}
	test := func(command, text string) []openai.Message {
		return []openai.Message{call("r", "shell", "command", command), result("r", text)}
	}
	const failed = "E   assert 3 == 4\n1 failed\n\nExit code: 1"
	task := []openai.Message{user("Fix the area.")}
	for _, row := range []struct {
		name  string
		turns [][]openai.Message
		want  []int
	}{
		{"a failed test after a change", [][]openai.Message{task, change, test("pytest", failed)}, []int{4}},
		{"no change before the test", [][]openai.Message{task, test("pytest", failed), change}, nil},
		{"a change that the client refused", [][]openai.Message{task,
			{call("e", "edit", "path", "shapes.py"), result("e", `{"error":{"message":"missing"}}`)}, test("pytest", failed)}, nil},
		{"an exit line of 0", [][]openai.Message{task, change, test("pytest", "1 failed\n\nExit code: 0")}, nil},
		{"no exit line", [][]openai.Message{task, change, test("pytest", "E   assert 3 == 4\n1 failed")}, nil},
		{"a hidden status", [][]openai.Message{task, change, test("pytest; false", failed)}, nil},
		{"no collected test", [][]openai.Message{task, change, test("pytest", "collected 0 items\n\nExit code: 5")}, nil},
		{"a stop in the collection", [][]openai.Message{task, change, test("pytest",
			"ERROR collecting test_shapes.py\nE   ModuleNotFoundError: No module named 'shapes'\n\nExit code: 2")}, nil},
		{"a test file that stops at its imports", [][]openai.Message{task, change, test("python3 tests/test_shapes.py",
			"Traceback (most recent call last):\nModuleNotFoundError: No module named 'shapes'\n\nExit code: 1")}, nil},
		{"a command that is no test", [][]openai.Message{task, change, test("ls missing", "No such file\n\nExit code: 2")}, nil},
		{"a failure of an earlier turn", [][]openai.Message{task, change, test("pytest", failed), {user("Now add a circle.")}, change}, nil},
	} {
		t.Run(row.name, func(t *testing.T) {
			facts := ReadWorkFacts(slices.Concat(row.turns...), openCode)

			if !slices.Equal(facts.FailedChecks, row.want) {
				t.Errorf("got the failed checks %v, want %v", facts.FailedChecks, row.want)
			}
		})
	}
}

func TestALaterCommandHidesTheExitStatusOfATest(t *testing.T) {
	for command, hidden := range map[string]bool{
		"cd app && pytest":         false,
		"pytest -k 'red;blue'":     false,
		"pytest; echo done":        true,
		"pytest | tail -3":         true,
		"pytest || true":           true,
		"pytest & echo started":    true,
		"pytest\necho done":        true,
		"python3 setup.py; pytest": false,
	} {
		messages := []openai.Message{user("Fix the area."), call("r", "shell", "command", command), result("r", "1 failed")}

		facts := ReadWorkFacts(messages, openCode)

		if facts.LastTest == nil || facts.LastTest.StatusHidden != hidden {
			t.Errorf("%q: got %+v, want a hidden status: %v", command, facts.LastTest, hidden)
		}
	}
}

func TestTheErrorLineStopsAt200Characters(t *testing.T) {
	line := "ValueError: " + strings.Repeat("é", 300)

	got := firstErrorLine("Traceback\n" + line + "\n")

	if want := string([]rune(line)[:200]); got != want {
		t.Errorf("got %d characters: %q", len([]rune(got)), got)
	}
}
