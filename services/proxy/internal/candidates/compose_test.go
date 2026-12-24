package candidates

import (
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/gates"
	"github.com/itigges22/atlas-proxy/internal/openai"
)

func TestNewCallOfAnEdit(t *testing.T) {
	var body struct {
		Tools []openai.Tool `json:"tools"`
	}
	readJSON(t, recording+"17.json", &body)
	form, err := gates.NewForm(true, body.Tools)
	if err != nil {
		t.Fatal(err)
	}
	call := openai.ToolCall{ID: "call_7", Type: "function", Function: openai.FunctionCall{
		Name: "edit", Arguments: `{"path":"./a.py","oldString":"a","newString":"z","replaceAll":true}`}}

	for _, tc := range []struct{ name, known, v3File, want string }{
		{"a change in the middle", "a\nb\nc\n", "a\nB\nc\n",
			`{"path":"./a.py","oldString":"b","newString":"B"}`},
		{"an added line at the start", "a\nb\n", "new\na\nb\n",
			`{"path":"./a.py","oldString":"a","newString":"new\na"}`},
		{"an added line at the end", "a\nb\n", "a\nb\nnew\n",
			`{"path":"./a.py","oldString":"b","newString":"b\nnew"}`},
		{"a removed line", "a\nb\nc\n", "a\nc\n",
			`{"path":"./a.py","oldString":"a\nb","newString":"a"}`},
		{"a removed first line", "a\nb\nc\n", "b\nc\n",
			`{"path":"./a.py","oldString":"a\nb","newString":"b"}`},
		{"a line that occurs two times", "x\ny\nx\nz\n", "x\ny\nX\nz\n",
			`{"path":"./a.py","oldString":"y\nx","newString":"y\nX"}`},
		{"two places that overlap", "a\na\na\nb\n", "a\nX\na\nb\n",
			`{"path":"./a.py","oldString":"a\na\na","newString":"a\nX\na"}`},
		{"a change of the whole file", "a\nb\n", "c\nd\ne\n",
			`{"path":"./a.py","oldString":"a\nb","newString":"c\nd\ne"}`},
		{"a known text from a read, with no final newline", "a\nb", "a\nB\n",
			`{"path":"./a.py","oldString":"b","newString":"B"}`},
		{"a block that occurs again with the final newline", "x\n\nb\nx", "y\nz\nb\nx\n",
			`{"path":"./a.py","oldString":"x\n\nb","newString":"y\nz\nb"}`},
		{"characters that HTML escapes", "if a:\n", "if a < b > c & d:\n",
			`{"path":"./a.py","oldString":"if a:","newString":"if a < b > c & d:"}`},
	} {
		got, ok := NewCall(call, tc.known, tc.v3File, profiles.Tools)

		want := call // the same ID, type and tool name
		want.Function.Arguments = tc.want
		if !ok || got != want {
			t.Errorf("%s: got %+v, %v, want %+v", tc.name, got, ok, want)
			continue
		}
		args := readArguments(got.Function, profiles.Tools)
		applied := strings.Replace(tc.known, *args.OldText, *args.NewText, 1)
		if strings.TrimSuffix(applied, "\n") != strings.TrimSuffix(tc.v3File, "\n") {
			t.Errorf("%s: the edit gives %q, want %q", tc.name, applied, tc.v3File)
		}
		failures, err := form.Check(openai.AssistantReply{ToolCalls: []openai.ToolCall{got}}, "tool_calls")
		if err != nil || len(failures) != 0 {
			t.Errorf("%s: the form gate gives %+v, %v", tc.name, failures, err)
		}
	}
}

func TestNewCallOfAWriteHasTheFullFile(t *testing.T) {
	var body struct {
		Tools []openai.Tool `json:"tools"`
	}
	readJSON(t, recording+"17.json", &body)
	form, err := gates.NewForm(true, body.Tools)
	if err != nil {
		t.Fatal(err)
	}
	call := openai.ToolCall{ID: "call_7", Type: "function", Function: openai.FunctionCall{
		Name: "write", Arguments: `{"path":"a.py","content":"a\n"}`}}

	for _, known := range []string{"", "a = 1\n"} {
		got, ok := NewCall(call, known, "if a < b > c & d:\n    pass\n", profiles.Tools)

		want := openai.ToolCall{ID: "call_7", Type: "function", Function: openai.FunctionCall{
			Name: "write", Arguments: `{"path":"a.py","content":"if a < b > c & d:\n    pass\n"}`}}
		if !ok || got != want {
			t.Errorf("known text %q: got %+v, %v, want %+v", known, got, ok, want)
		}
		failures, err := form.Check(openai.AssistantReply{ToolCalls: []openai.ToolCall{got}}, "tool_calls")
		if err != nil || len(failures) != 0 {
			t.Errorf("the form gate gives %+v, %v", failures, err)
		}
	}
}

func TestNewCallGivesNoCall(t *testing.T) {
	write := openai.FunctionCall{Name: "write", Arguments: `{"path":"a.py","content":"a\n"}`}
	edit := openai.FunctionCall{Name: "edit", Arguments: `{"path":"a.py","oldString":"a","newString":"b"}`}
	for _, tc := range []struct {
		name          string
		call          openai.FunctionCall
		known, v3File string
	}{
		{"an empty V3 file", write, "a\n", ""},
		{"a write of the known text", write, "a\n", "a\n"},
		{"an edit to the known text", edit, "a\n", "a\n"},
		{"a difference in the final newline only", edit, "a", "a\n"},
		{"an edit with no known text", edit, "", "a\n"},
		{"a carriage return in the known text", edit, "a\r\n", "b\n"},
		{"a carriage return in the V3 file", write, "a\n", "b\r\n"},
		{"a file of blank lines, where no block occurs one time", edit, "\n\n\n", "a\n"},
		{"a call that changes no file", openai.FunctionCall{Name: "read", Arguments: `{"path":"a.py"}`}, "a\n", "b\n"},
	} {
		if got, ok := NewCall(openai.ToolCall{Function: tc.call}, tc.known, tc.v3File, profiles.Tools); ok {
			t.Errorf("%s: got %+v, want no call", tc.name, got)
		}
	}
}
