package relevance

import (
	"encoding/json"
	"fmt"
	"os"
	"slices"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/ledger"
	"github.com/itigges22/atlas-proxy/internal/openai"
)

// sessionOf makes the messages of one task: the request and then one call with its result for each step.
func sessionOf(t *testing.T, steps ...[3]string) []openai.Message {
	t.Helper()
	rows := []map[string]any{{"role": "user", "content": "Fix the shop."}}
	for i, step := range steps {
		id := fmt.Sprintf("call_%d", i)
		function := map[string]string{"name": step[0], "arguments": step[1]}
		rows = append(rows,
			map[string]any{"role": "assistant", "content": "", "tool_calls": []any{map[string]any{"id": id, "type": "function", "function": function}}},
			map[string]any{"role": "tool", "tool_call_id": id, "content": step[2]})
	}
	encoded, err := json.Marshal(rows)
	if err != nil {
		t.Fatal(err)
	}
	var messages []openai.Message
	if err := json.Unmarshal(encoded, &messages); err != nil {
		t.Fatal(err)
	}
	return messages
}

// paths gives the path of the call of each region.
func paths(regions []Region) []string {
	var found []string
	for _, region := range regions {
		found = append(found, region.Call.Path)
	}
	return found
}

func TestACallHasItsArgumentsAndItsResult(t *testing.T) {
	messages := sessionOf(t,
		[3]string{"edit", `{"path":"a.go","oldString":"one","newString":"two"}`, "Edited a.go (1 replacement)"},
		[3]string{"grep", `{"pattern":"getUser","limit":5}`, "a.go:3"},
		[3]string{"shell", `not JSON`, "Exit code: 1"})

	calls := Calls(messages, profiles.Tools, profiles.Compaction)

	want := []string{"edit a.go\none\ntwo\nEdited a.go (1 replacement)", "grep \ngetUser\n\na.go:3", "shell \nnot JSON\n\nExit code: 1"}
	for i, call := range calls {
		if call.Text != want[i] || call.Task != 1 || call.Message != 2*i+2 {
			t.Errorf("call %d: got task %d, message %d and the text %q, want %q", i, call.Task, call.Message, call.Text, want[i])
		}
	}
	if len(calls) != len(want) {
		t.Errorf("got %d calls, want %d", len(calls), len(want))
	}
}

func TestARegionHasAtMost20LinesOfItsCall(t *testing.T) {
	result := strings.Repeat("line\n", 40) + "end"
	calls := Calls(sessionOf(t, [3]string{"shell", `{"command":"make"}`, result}), profiles.Tools, profiles.Compaction)

	regions := Regions(calls, 99, nil)

	var texts []string
	for _, region := range regions {
		if lines := strings.Count(region.Text, "\n") + 1; lines > 20 {
			t.Errorf("a region has %d lines", lines)
		}
		texts = append(texts, region.Text)
	}
	if len(texts) != 3 || strings.Join(texts, "\n") != calls[0].Text {
		t.Errorf("got %d regions:\n%s", len(texts), strings.Join(texts, "\n---\n"))
	}
}

func TestWhichRegionsCanEnter(t *testing.T) {
	part := func(path string) [3]string {
		return [3]string{"read", fmt.Sprintf(`{"path":%q,"offset":5,"limit":1}`, path), "Read file " + path + ", lines 5-5\n5: x"}
	}
	write := func(path string) [3]string {
		return [3]string{"write", fmt.Sprintf(`{"path":%q,"content":"x"}`, path), "Created file successfully: " + path}
	}
	failedWrite := [3]string{"write", `{"path":"a.go","content":"x"}`, "Error: no permission"}

	for _, tc := range []struct {
		name     string
		steps    [][3]string
		keptFrom int
		shown    []ledger.File
		want     []string
	}{
		{"a kept message", [][3]string{part("a.go"), part("b.go")}, 3, nil, []string{"a.go"}},
		{"a file with its text in the prompt", [][3]string{part("a.go"), part("b.go")}, 99, []ledger.File{{Path: "/work/a.go"}}, []string{"b.go"}},
		{"a newer complete copy", [][3]string{part("a.go"), part("b.go"), write("a.go")}, 99, nil, []string{"b.go", "a.go"}},
		{"a newer complete copy in a kept message", [][3]string{part("a.go"), part("b.go"), write("a.go")}, 5, nil, []string{"b.go"}},
		{"a write that failed is no copy", [][3]string{part("a.go"), failedWrite}, 3, nil, []string{"a.go"}},
	} {
		t.Run(tc.name, func(t *testing.T) {
			calls := Calls(sessionOf(t, tc.steps...), profiles.Tools, profiles.Compaction)

			if got := paths(Regions(calls, tc.keptFrom, tc.shown)); !slices.Equal(got, tc.want) {
				t.Errorf("got regions of %q, want %q", got, tc.want)
			}
		})
	}
}

func TestARegionTellsThatAFileChangedLater(t *testing.T) {
	calls := Calls(sessionOf(t,
		[3]string{"read", `{"path":"a.go","offset":1,"limit":1}`, "Read file a.go, lines 1-1\n1: one"},
		[3]string{"read", `{"path":"b.go","offset":1,"limit":1}`, "Read file b.go, lines 1-1\n1: one"},
		[3]string{"shell", `{"command":"make"}`, "ok"},
		[3]string{"edit", `{"path":"a.go","oldString":"one","newString":"two"}`, "Edited a.go (1 replacement)"},
		[3]string{"shell", `{"command":"make test"}`, "ok"},
	), profiles.Tools, profiles.Compaction)

	var changed []bool
	for _, region := range Regions(calls, 99, nil) {
		changed = append(changed, region.FileChanged)
	}

	if want := []bool{true, false, true, false, false}; !slices.Equal(changed, want) {
		t.Errorf("got %v, want %v", changed, want)
	}
}

func TestWordsGivesEachWordAndItsParts(t *testing.T) {
	got := words("getUserName HTTPServer max_line2 x 42")

	want := []string{"getusername", "get", "user", "name", "httpserver", "http", "server", "max_line2", "max", "line", "2", "x", "42"}
	if !slices.Equal(got, want) {
		t.Errorf("got %q, want %q", got, want)
	}
}

// The command in docs/reports/4.0/session-index.md made the expected values with scripts/research/context_replay.py.
func TestTheRankIsTheRankOfTheFrozenScript(t *testing.T) {
	content, err := os.ReadFile("testdata/frozen_rank.json")
	if err != nil {
		t.Fatal(err)
	}
	var frozen struct {
		Request string
		Steps   [][3]string // The tool, its arguments and its result.
		Order   []int
	}
	if err := json.Unmarshal(content, &frozen); err != nil {
		t.Fatal(err)
	}
	messages := sessionOf(t, frozen.Steps...)
	calls := Calls(messages, profiles.Tools, profiles.Compaction)

	got := Rank(Regions(calls, len(messages)-1, nil), Query(frozen.Request, calls))

	if !slices.Equal(got, frozen.Order) || len(got) == 0 {
		t.Errorf("got the order %v, want %v", got, frozen.Order)
	}
}
