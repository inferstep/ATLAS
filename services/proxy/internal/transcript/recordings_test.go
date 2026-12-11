package transcript

import (
	"encoding/json"
	"io/fs"
	"os"
	"path/filepath"
	"reflect"
	"slices"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

const recordings = "../../../../tests/conformance"

func recordedRequest(t *testing.T, path string) *openai.Request {
	t.Helper()
	body, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	request, err := openai.DecodeRequest(body)
	if err != nil {
		t.Fatalf("decode %s: %v", path, err)
	}
	return request
}

type capture struct {
	Body         string
	Task         int
	Request      int
	VisibleFacts int `json:"visible_facts"`
}

type reviewedTable struct {
	Captures []capture
	Origins  map[int]UserOrigin `json:"user_origins"`
	Facts    []map[string]any
}

func TestReviewedTables(t *testing.T) {
	const twoTasks = "opencode/2.2.7-two-tasks"
	// Walk the whole tree, so a table at any folder depth is found and none is skipped.
	// Filter after the walk: a branch inside the walk would exceed code_health.py's complexity limit.
	var paths []string
	err := filepath.WalkDir(recordings, func(path string, _ fs.DirEntry, err error) error {
		paths = append(paths, path)
		return err
	})
	if err != nil {
		t.Fatal(err)
	}
	tables := slices.DeleteFunc(paths, func(path string) bool {
		return filepath.Base(path) != "expected.json"
	})
	if !slices.Contains(tables, filepath.Join(recordings, twoTasks, "expected.json")) {
		t.Fatal("missing reviewed table for", twoTasks)
	}
	for _, path := range tables {
		dir := filepath.Dir(path)
		name, err := filepath.Rel(recordings, dir)
		if err != nil {
			t.Fatal(err)
		}
		t.Run(name, func(t *testing.T) {
			table := readTable(t, path)
			var bodies []string
			for _, c := range table.Captures {
				bodies = append(bodies, c.Body)
			}
			if name == twoTasks && !slices.Equal(bodies, []string{"01.json", "02.json", "03.json", "04.json"}) {
				t.Fatalf("incomplete or reordered recording: %v", bodies)
			}
			checkCaptureFiles(t, path, bodies)
			for _, c := range table.Captures {
				t.Run(c.Body, func(t *testing.T) {
					request := recordedRequest(t, filepath.Join(dir, c.Body))
					checkCapture(t, request, c, table)
				})
			}
		})
	}
}

func readTable(t *testing.T, path string) reviewedTable {
	t.Helper()
	var table reviewedTable
	raw, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(raw, &table); err != nil {
		t.Fatal(err)
	}
	n := len(table.Captures)
	if n == 0 || table.Captures[n-1].VisibleFacts != len(table.Facts) {
		t.Fatal("the last capture must check the complete table")
	}
	return table
}

func checkCaptureFiles(t *testing.T, tablePath string, bodies []string) {
	t.Helper()
	files, err := filepath.Glob(filepath.Join(filepath.Dir(tablePath), "*.json"))
	if err != nil {
		t.Fatal(err)
	}
	var recorded []string
	for _, file := range files {
		if file != tablePath {
			recorded = append(recorded, filepath.Base(file))
		}
	}
	if !slices.Equal(bodies, recorded) {
		t.Fatalf("table lists %v, directory contains %v", bodies, recorded)
	}
}

func checkCapture(t *testing.T, request *openai.Request, c capture, table reviewedTable) {
	t.Helper()
	origins := make(map[int]UserOrigin)
	for i, message := range request.Messages {
		if message.Role == "user" {
			origins[i] = table.Origins[i]
			if origins[i] != Typed && origins[i] != Client {
				t.Fatalf("missing or unknown origin for user message %d", i)
			}
		}
	}
	got := Derive(request.Messages, AgentTurn, origins)
	if got.Task != c.Task || got.Request != c.Request {
		t.Errorf("got task/request %d/%d, want %d/%d", got.Task, got.Request, c.Task, c.Request)
	}
	if c.VisibleFacts < 0 || c.VisibleFacts > len(table.Facts) {
		t.Fatalf("invalid prefix length %d", c.VisibleFacts)
	}
	checkRows(t, got.Facts, table.Facts[:c.VisibleFacts])
}

// Compare objects so a missing field differs from an explicit zero or empty value.
func checkRows(t *testing.T, facts []Fact, want []map[string]any) {
	t.Helper()
	encoded, err := json.Marshal(facts)
	if err != nil {
		t.Fatal(err)
	}
	var got []map[string]any
	if err := json.Unmarshal(encoded, &got); err != nil {
		t.Fatal(err)
	}
	if len(got) != len(want) {
		t.Fatalf("got %d facts, want %d\n%s", len(got), len(want), encoded)
	}
	for i := range want {
		if !reflect.DeepEqual(got[i], want[i]) {
			t.Errorf("fact %d: got %v\nwant %v", i, got[i], want[i])
		}
	}
}

func TestOpenCode251ReadResult(t *testing.T) {
	const file = "opencode/2.5.1-read-result.json"
	t.Run(file, func(t *testing.T) {
		request := recordedRequest(t, filepath.Join(recordings, file))
		got := Derive(request.Messages, AgentTurn, map[int]UserOrigin{1: Typed})
		prompt := "Read note.txt and tell me the color."
		output := "Read file note.txt, lines 1-1\n1: violet"
		want := Transcript{Task: 1, Request: 2, Facts: []Fact{
			{Task: 1, Request: 1, Message: 1, Kind: TypedUser, Text: &prompt},
			{Task: 1, Request: 1, Message: 2, Kind: ToolCall, ID: "call_read_note", Name: "read", Arguments: `{"path":"note.txt"}`},
			{Task: 1, Request: 2, Message: 3, Kind: ToolResult, ID: "call_read_note", Text: &output},
		}}
		if !reflect.DeepEqual(got, want) {
			t.Fatalf("read recording: got %+v, want %+v", got, want)
		}
	})
}

func TestReplayUsesOnlyVisibleHistory(t *testing.T) {
	request := recordedRequest(t, filepath.Join(recordings, "opencode/2.2.7-two-tasks/04.json"))
	origins := map[int]UserOrigin{1: Typed, 6: Client, 8: Typed}
	full := Derive(request.Messages, AgentTurn, origins)
	if len(full.Facts) != 9 {
		t.Fatalf("full history has %d facts, want 9", len(full.Facts))
	}
	if again := Derive(request.Messages, AgentTurn, origins); !reflect.DeepEqual(full, again) {
		t.Fatal("replaying the same observation changed the transcript")
	}
	shorter := Derive(request.Messages[:5], AgentTurn, map[int]UserOrigin{1: Typed})
	if shorter.Task != 1 || shorter.Request != 2 || !reflect.DeepEqual(shorter.Facts, full.Facts[:5]) {
		t.Fatalf("shorter history: %+v", shorter)
	}
	request.Messages[3].Content = json.RawMessage(`"Read failed"`)
	edited := Derive(request.Messages[:4], AgentTurn, map[int]UserOrigin{1: Typed})
	if edited.Task != 1 || edited.Request != 2 || len(edited.Facts) != 4 || !reflect.DeepEqual(edited.Facts[:3], full.Facts[:3]) {
		t.Fatalf("edited history: %+v", edited)
	}
	result := edited.Facts[3]
	original := full.Facts[3].Text
	if result.Text == nil || *result.Text != "Read failed" || original == nil || *original != "Read file color.txt, lines 1-1\n1: violet" {
		t.Fatalf("wrong result after edit: %+v", result)
	}
}
