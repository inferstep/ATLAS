package shellcmd

import (
	"bufio"
	"encoding/json"
	"os"
	"testing"
)

func TestTestSign(t *testing.T) {
	for _, test := range []struct{ name, command, result, want string }{
		{"runner", "cd app && python3 -m pytest -q", "", "runner"},
		{"test file", "python3 tests/test_colors.py", "", "runner"},
		{"go", "go  test ./...", "", "runner"},
		{"expected value in a comment", "python3 -c 'print(mix(1))' # expected 2", "2", "expected value"},
		{"assert in code", `python3 -c "assert mix(1) == 2"`, "", "expected value"},
		{"report of a program", "python3 check.py", "3 passed", "test report"},
		{"marks of a program", "node check.js", "✓ mixes colors", "test report"},
		{"program with no report", "python3 main.py", "violet", ""},
		{"report with no program", "cat log.txt", "3 passed", ""},
		{"search for a runner", "pip list | grep pytest", "pytest 9.1.1", ""},
		// The frozen rule reads a runner only at the start of a command.
		{"variable before the runner", "PYTHONPATH=. pytest", "", ""},
	} {
		t.Run(test.name, func(t *testing.T) {
			if got := TestSign(test.command, test.result); got != test.want {
				t.Errorf("TestSign(%q, %q) = %q, want %q", test.command, test.result, got, test.want)
			}
		})
	}
}

func TestWithoutVariables(t *testing.T) {
	for command, want := range map[string]string{
		"PYTHONPATH=. pytest":                   "pytest",
		"cd app && A=1 B='x y' python3 main.py": "cd app && python3 main.py",
		"COLOR=violet":                          "COLOR=violet",
		"python3 main.py --color=violet now":    "python3 main.py --color=violet now",
	} {
		if got := WithoutVariables(command); got != want {
			t.Errorf("WithoutVariables(%q) = %q, want %q", command, got, want)
		}
	}
}

func TestLastCommand(t *testing.T) {
	for _, test := range []struct{ name, command, want string }{
		{"one command", " pytest -q ", "pytest -q"},
		{"and", "cd app && pytest", "cd app && pytest"},
		{"semicolon", "pytest; echo done", " echo done"},
		{"pipe", "pytest | tail -3", " tail -3"},
		{"or", "pytest || true", " true"},
		{"background", "pytest & echo started", " echo started"},
		{"new line", "pytest\necho done", "echo done"},
		{"redirection", "pytest > log.txt 2>&1", "pytest > log.txt 2>&1"},
		{"quotes", `pytest -k 'red;blue' -m "a|b"`, `pytest -k 'red;blue' -m "a|b"`},
		{"here-document", "python3 - <<'END'\nx = 1; y = 2\nEND", "python3 - <<'END'\nx = 1; y = 2\nEND"},
		{"after a here-document", "cat <<END\na;b\nEND\npytest", "pytest"},
		{"open here-document", "cat <<END; pytest", " pytest"},
	} {
		t.Run(test.name, func(t *testing.T) {
			if got := LastCommand(test.command); got != test.want {
				t.Errorf("LastCommand(%q) = %q, want %q", test.command, got, test.want)
			}
		})
	}
}

// TestFrozenRule compares this copy with the answers that the frozen Python rule wrote for private rows.
// docs/reports/4.0/evidence-chain-early-check.md gives the counts.
func TestFrozenRule(t *testing.T) {
	path := os.Getenv("ATLAS_FROZEN_RULE_ANSWERS")
	if path == "" {
		t.Skip("ATLAS_FROZEN_RULE_ANSWERS names no file")
	}
	file, err := os.Open(path)
	if err != nil {
		t.Fatal(err)
	}
	defer file.Close()
	rows, equalKept, equalRemoved, equalLast := 0, 0, 0, 0
	lines := bufio.NewScanner(file)
	lines.Buffer(nil, 64<<20)
	for lines.Scan() {
		var row struct{ Command, Result, Kept, Removed, Last string }
		if err := json.Unmarshal(lines.Bytes(), &row); err != nil {
			t.Fatal(err)
		}
		rows++
		if TestSign(row.Command, row.Result) == row.Kept {
			equalKept++
		}
		if TestSign(WithoutVariables(row.Command), row.Result) == row.Removed {
			equalRemoved++
		}
		if LastCommand(row.Command) == row.Last {
			equalLast++
		}
	}
	if err := lines.Err(); err != nil {
		t.Fatal(err)
	}
	t.Logf("rows %d, equal with variables kept %d, removed %d, equal last command %d", rows, equalKept, equalRemoved, equalLast)
	if rows == 0 || equalKept != rows || equalRemoved != rows || equalLast != rows {
		t.Error("the copy and the frozen rule differ")
	}
}
