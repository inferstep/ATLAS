package candidates

import (
	"encoding/json"
	"fmt"
	"maps"
	"path/filepath"
	"testing"
	"testing/fstest"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
	"github.com/itigges22/atlas-proxy/internal/transcript"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

const (
	wrote  = "Wrote file successfully: a.py"
	edited = "Edited a.py (1 replacement)"
	failed = `{"error":{"type":"unknown","message":"Unable to use a.py"}}`
)

// Each row starts with no known text. Its calls follow one another, each with its own result.
func TestKnownText(t *testing.T) {
	type call struct{ tool, arguments, result string }
	write := call{"write", `{"path":"a.py","content":"x = 1\nx = 2\n"}`, wrote}
	longFile := "Read file a.py, lines 1-2000"
	for i := range 2000 {
		longFile += fmt.Sprintf("\n%d: x", i+1)
	}
	written := map[string]string{"a.py": "x = 1\nx = 2\n"}
	none := map[string]string{}

	for _, tc := range []struct {
		name  string
		calls []call
		want  map[string]string
	}{
		{"a write sets the copy", []call{write}, written},
		{"an edit changes text that occurs one time", []call{write,
			{"edit", `{"path":"a.py","oldString":"x = 1","newString":"y = 1"}`, edited}},
			map[string]string{"a.py": "y = 1\nx = 2\n"}},
		{"an edit of text that occurs two times removes the copy", []call{write,
			{"edit", `{"path":"a.py","oldString":"x","newString":"y"}`, edited}}, none},
		{"an edit of text that occurs two times with an overlap removes the copy", []call{
			{"write", `{"path":"a.py","content":"aaa"}`, wrote},
			{"edit", `{"path":"a.py","oldString":"aa","newString":"b"}`, edited}}, none},
		{"an edit of text that is not in the copy removes the copy", []call{write,
			{"edit", `{"path":"a.py","oldString":"z","newString":"y"}`, edited}}, none},
		{"replaceAll changes each occurrence", []call{write,
			{"edit", `{"path":"a.py","oldString":"x","newString":"y","replaceAll":true}`, edited}},
			map[string]string{"a.py": "y = 1\ny = 2\n"}},
		{"replaceAll with no occurrence removes the copy", []call{write,
			{"edit", `{"path":"a.py","oldString":"z","newString":"y","replaceAll":true}`, edited}}, none},
		{"an edit with no copy gives no copy", []call{
			{"edit", `{"path":"a.py","oldString":"x","newString":"y"}`, edited}}, none},

		{"a read of the complete file sets the copy", []call{write,
			{"read", `{"path":"a.py"}`, "Read file a.py, lines 1-3\n1: y = 1\n2: \n3: z"}},
			map[string]string{"a.py": "y = 1\n\nz"}},
		{"a read with an offset keeps the copy", []call{write,
			{"read", `{"path":"a.py","offset":1}`, "Read file a.py, lines 1-1\n1: y"}}, written},
		{"a read with a limit keeps the copy", []call{write,
			{"read", `{"path":"a.py","limit":1}`, "Read file a.py, lines 1-1\n1: y"}}, written},
		{"a read with another first row keeps the copy", []call{write,
			{"read", `{"path":"a.py"}`, "Read file b.py, lines 1-1\n1: y"}}, written},
		{"a read of 2000 lines keeps the copy", []call{write,
			{"read", `{"path":"a.py"}`, longFile}}, written},
		{"a read with one more row keeps the copy", []call{write,
			{"read", `{"path":"a.py"}`, "Read file a.py, lines 1-1\n1: y\n[Output truncated.]"}}, written},
		{"a read with a wrong row number keeps the copy", []call{write,
			{"read", `{"path":"a.py"}`, "Read file a.py, lines 1-2\n1: y\n3: z"}}, written},
		{"a read with a carriage return keeps the copy", []call{write,
			{"read", `{"path":"a.py"}`, "Read file a.py, lines 1-1\n1: y\r"}}, written},
		{"a read with a cut line keeps the copy", []call{write,
			{"read", `{"path":"a.py"}`, "Read file a.py, lines 1-1\n1: y... (line truncated to 2000 chars)"}}, written},

		{"a change with arguments that are not JSON removes all copies", []call{write,
			{"write", "a.py", wrote}}, none},
		{"a failed write keeps the copy", []call{write,
			{"write", `{"path":"a.py","content":"y"}`, failed}}, written},
		{"a failed edit keeps the copy", []call{write,
			{"edit", `{"path":"a.py","oldString":"z","newString":"y"}`, failed}}, written},
		{"a failed read keeps the copy", []call{write,
			{"read", `{"path":"a.py"}`, failed}}, written},

		{"a write with an unknown result removes the copy of its file only", []call{write,
			{"write", `{"path":"b.py","content":"b"}`, wrote}, {"write", `{"path":"a.py","content":"y"}`, "Saved: a.py"}},
			map[string]string{"b.py": "b"}},
		{"an edit with an unknown result removes the copy of its file only", []call{write,
			{"write", `{"path":"b.py","content":"b"}`, wrote},
			{"edit", `{"path":"a.py","oldString":"x = 1","newString":"y"}`, "Saved: a.py"}},
			map[string]string{"b.py": "b"}},
		{"a read with an unknown result keeps the copies", []call{write,
			{"read", `{"path":"a.py"}`, "Contents of a.py:\ny"}}, written},

		{"a command that can change files removes all copies", []call{write,
			{"shell", `{"command":"sed -i s/x/y/ a.py"}`, "done"}}, none},
		{"a failed command that can change files removes all copies", []call{write,
			{"shell", `{"command":"sed -i s/x/y/ a.py"}`, "boom\n\nCommand exited with code 1."}}, none},
		{"a check run keeps the copies", []call{write,
			{"shell", `{"command":"python3 a.py"}`, "ok"}}, written},

		{"another tool removes all copies", []call{write,
			{"task", `{"prompt":"change a.py"}`, "done"}}, none},
		{"a tool of the class other removes all copies", []call{write,
			{"webfetch", `{"url":"http://localhost"}`, "text"}}, none},
		{"the skill tool keeps the copies", []call{write,
			{"skill", `{"name":"tests"}`, "text"}}, written},
		{"a search tool keeps the copies", []call{write,
			{"grep", `{"pattern":"x"}`, "a.py:1: x = 1"}, {"glob", `{"pattern":"*.py"}`, "a.py"}}, written},

		{"two forms of one path name one file", []call{write,
			{"write", `{"path":"./lib/../a.py","content":"y"}`, wrote}}, map[string]string{"a.py": "y"}},
		{"a change by the absolute path removes the copy of the relative path", []call{write,
			{"write", `{"path":"/work/a.py","content":"y"}`, wrote}}, map[string]string{"/work/a.py": "y"}},
		{"a change by the relative path removes the copy of the absolute path", []call{
			{"write", `{"path":"/work/a.py","content":"y"}`, wrote}, write}, written},
		{"a change of a file with a longer name keeps the copy", []call{write,
			{"write", `{"path":"/work/aa.py","content":"y"}`, wrote}},
			map[string]string{"a.py": "x = 1\nx = 2\n", "/work/aa.py": "y"}},
	} {
		t.Run(tc.name, func(t *testing.T) {
			var messages []openai.Message
			for i, call := range tc.calls {
				id := fmt.Sprintf("call_%d", i)
				result, err := json.Marshal(call.result)
				if err != nil {
					t.Fatal(err)
				}
				messages = append(messages,
					openai.Message{Role: "assistant", ToolCalls: []openai.ToolCall{{ID: id, Type: "function",
						Function: openai.FunctionCall{Name: call.tool, Arguments: call.arguments}}}},
					openai.Message{Role: "tool", ToolCallID: id, Content: result})
			}

			got := KnownText(messages, verifier.Tools{Map: profiles.Tools})

			if !maps.Equal(got, tc.want) {
				t.Errorf("got %q, want %q", got, tc.want)
			}
		})
	}
}

// A client with other names and other result forms needs a new profile only, and no new code.
func TestAnotherProfileNeedsNoNewCode(t *testing.T) {
	loaded, err := toolmap.Load(fstest.MapFS{"client.json": {Data: []byte(`{"user_agent": "client/*", "tools": {
		"open": {"class": "read", "arguments": {"path": "file", "offset": "from", "limit": "count"},
			"results": ["^<<.+ has \\d+ rows>>(\n\\d+[|].*)*$"],
			"complete_read": {"first_row": "<<<path> has <lines> rows>>", "row": "<number>|", "cut_line": "[cut]", "line_limit": 100}},
		"save": {"class": "write", "arguments": {"path": "file", "content": "body"}, "results": ["^Saved .+$"]},
		"patch": {"class": "edit", "arguments": {"path": "file", "old_text": "find", "new_text": "put", "replace_all": "every"},
			"results": ["^Patched .+$"]}}}`)}})
	if err != nil {
		t.Fatal(err)
	}
	tools := loaded[0].Tools
	var messages []openai.Message
	if err := json.Unmarshal([]byte(`[
		{"role":"assistant","tool_calls":[
			{"id":"1","type":"function","function":{"name":"open","arguments":"{\"file\":\"read.py\"}"}},
			{"id":"2","type":"function","function":{"name":"save","arguments":"{\"file\":\"saved.py\",\"body\":\"b\"}"}},
			{"id":"3","type":"function","function":{"name":"save","arguments":"{\"file\":\"patched.py\",\"body\":\"x x\"}"}},
			{"id":"4","type":"function","function":{"name":"patch",
				"arguments":"{\"file\":\"patched.py\",\"find\":\"x\",\"put\":\"y\",\"every\":true}"}}]},
		{"role":"tool","tool_call_id":"1","content":"<<read.py has 2 rows>>\n1|a\n2|b"},
		{"role":"tool","tool_call_id":"2","content":"Saved saved.py"},
		{"role":"tool","tool_call_id":"3","content":"Saved patched.py"},
		{"role":"tool","tool_call_id":"4","content":"Patched patched.py"}]`), &messages); err != nil {
		t.Fatal(err)
	}

	known := KnownText(messages, verifier.Tools{Map: tools})

	if want := map[string]string{"read.py": "a\nb", "saved.py": "b", "patched.py": "y y"}; !maps.Equal(known, want) {
		t.Errorf("got %q, want %q", known, want)
	}
	for _, tc := range []struct{ tool, arguments, want string }{
		{"save", `{"file":"a.py","body":"a\n"}`, `{"file":"a.py","body":"a\nB\n"}`},
		{"patch", `{"file":"a.py","find":"a","put":"z"}`, `{"file":"a.py","find":"b","put":"B"}`},
	} {
		call := openai.ToolCall{Function: openai.FunctionCall{Name: tc.tool, Arguments: tc.arguments}}

		got, ok := NewCall(call, "a\nb\n", "a\nB\n", tools)

		if !ok || got.Function.Arguments != tc.want {
			t.Errorf("%s: got %s, %v, want %s", tc.tool, got.Function.Arguments, ok, tc.want)
		}
	}
}

// Each result that the client really sent has a form that the shipped profile gives.
func TestEachRecordedResultHasAKnownForm(t *testing.T) {
	files, _ := filepath.Glob("../../../../tests/conformance/opencode/2.2.7-*.json")
	inFolders, _ := filepath.Glob("../../../../tests/conformance/opencode/2.2.7-*/*.json")
	results := 0
	for _, file := range append(files, inFolders...) {
		if filepath.Base(file) == "positions.json" {
			continue // It is a list of turn positions, not a request.
		}
		var request struct {
			Messages []openai.Message `json:"messages"`
		}
		readJSON(t, file, &request)
		history := transcript.Derive(request.Messages, transcript.AgentTurn, nil)
		for _, result := range history.Facts {
			call, ok := history.CallForResult(result)
			class := profiles.Tools.Class(call.Name)
			if !ok || (class != toolmap.Read && !class.ChangesFile()) {
				continue
			}
			results++
			if verifier.Succeeded(*result.Text, false) && !profiles.Tools.KnownResult(call.Name, *result.Text) {
				t.Errorf("%s, message %d: the result has no known form: %q", file, result.Message, *result.Text)
			}
		}
	}
	if results == 0 {
		t.Error("the recorded requests have no result of a read, a write or an edit")
	}
}

// A command keeps the known texts only when each of its parts is a check run or only reads.
func TestKeepsFiles(t *testing.T) {
	for command, want := range map[string]bool{
		"python3 a.py":                             true,
		"python3 a.py 2>&1":                        true,
		"python3 a.py > /dev/null":                 true,
		"cd lib && python3 -m pytest -q | tail -5": true,
		"ls -la; pwd; cat a.py; head -1 a.py; tail -1 a.py; grep x a.py; wc -l a.py; echo ok": true,
		`grep "a > b" a.py`: true,

		`python3 a.py < input.txt`:    true,
		`python3 a.py -c config.ini`:  true,
		`pytest -k "a and b" -q`:      true,
		`go test -race ./...`:         true,
		`cargo test -p core`:          true,
		`curl -d x=1 localhost:8000`:  true,
		`http localhost:8000/health`:  true,
		`python3 -m autopep8 -i a.py`: true, // the limit that the shortcut comment of keepsFiles names

		"":                                 false,
		"rm a.py":                          false,
		"npm install":                      false,
		"git checkout a.py":                false,
		"python3 a.py && rm a.py":          false,
		"cat b.py | tee a.py":              false,
		"ls\nrm a.py":                      false,
		`python3 -c "print(1)"`:            false,
		`bash -lc "rm a.py"`:               false,
		"python3 - <<'EOF'\nprint(1)\nEOF": false,
		"cat <<'EOF'\ntext\nEOF":           false,
		"echo x > a.py":                    false,
		"python3 a.py >> out.txt 2>&1":     false,
		"python3 a.py &> a.log":            false,
		"echo $(rm a.py)":                  false,
		"(cd lib && rm a.py && pytest)":    false,
		"curl -o a.py localhost:8000":      false,
		"wget localhost:8000/a.py":         false,

		`deno eval "1"`:                       false,
		`npx tsx -e '1'`:                      false,
		`Rscript -e '1'`:                      false,
		`lua -e "x"`:                          false,
		`pypy3 -c "1"`:                        false,
		`python3 < fix.py`:                    false,
		`python3 <fix.py`:                     false,
		`python3 -u < fix.py`:                 false,
		`bash < fix.sh`:                       false,
		`cat fix.py | python3 /dev/stdin`:     false,
		`http --download localhost:8000/a.py`: false,
		`http -o a.py localhost:8000/a.py`:    false,
	} {
		if got := keepsFiles(command); got != want {
			t.Errorf("%q: got %v, want %v", command, got, want)
		}
	}
}

func TestKnownTextIgnoresAResultWithoutOneCall(t *testing.T) {
	var messages []openai.Message
	if err := json.Unmarshal([]byte(`[
		{"role":"assistant","tool_calls":[
			{"id":"one","type":"function","function":{"name":"write","arguments":"{\"path\":\"a.py\",\"content\":\"x\"}"}}]},
		{"role":"tool","tool_call_id":"one","content":"Wrote file successfully: a.py"},
		{"role":"assistant","tool_calls":[
			{"id":"two","type":"function","function":{"name":"write","arguments":"{\"path\":\"a.py\",\"content\":\"y\"}"}},
			{"id":"two","type":"function","function":{"name":"shell","arguments":"{\"command\":\"rm a.py\"}"}}]},
		{"role":"tool","tool_call_id":"two","content":"Wrote file successfully: a.py"},
		{"role":"tool","tool_call_id":"unknown","content":"done"}]`), &messages); err != nil {
		t.Fatal(err)
	}

	got := KnownText(messages, verifier.Tools{Map: profiles.Tools})

	if want := map[string]string{"a.py": "x"}; !maps.Equal(got, want) {
		t.Errorf("got %q, want %q", got, want)
	}
}

// The recorded turn writes total.py six times. Each failed check must see the text of the last write before it.
func TestKnownTextBeforeEachFailedCheckOfTheRecordedTurn(t *testing.T) {
	var body struct {
		Messages []openai.Message `json:"messages"`
	}
	readJSON(t, recording+"17.json", &body)
	var rows []struct {
		Failed []int `json:"failed"`
	}
	readJSON(t, recording+"positions.json", &rows)
	var failedChecks []int
	for _, row := range rows {
		if len(row.Failed) > len(failedChecks) {
			failedChecks = row.Failed
		}
	}
	want := []string{
		"print(sum(open(\"numbers.txt\")))\n",
		"numbers = open(\"numbers.txt\").read().split()\nprint(sum(numbers))\n",
		"print(sum(int(x) for x in open(\"numbers.txt\").read().split(\",\")))\n",
		"import numbers_reader\nprint(numbers_reader.total(\"numbers.txt\"))\n",
		"total = 0\nfor line in open(\"numbers.txt\"):\n    total += line\nprint(total)\n",
		"print(sum(map(int, open(\"number.txt\"))))\n",
	}
	if len(failedChecks) != len(want) {
		t.Fatalf("positions.json names %d failed checks, want %d", len(failedChecks), len(want))
	}

	for i, check := range failedChecks {
		got := KnownText(body.Messages[:check], verifier.Tools{Map: profiles.Tools})

		if got["total.py"] != want[i] {
			t.Errorf("before message %d: got %q, want %q", check, got["total.py"], want[i])
		}
		if got["numbers.txt"] != "4\n5\n6" {
			t.Errorf("before message %d: numbers.txt is %q", check, got["numbers.txt"])
		}
	}

	// The last message starts a new turn. The texts of the turn before it stay known.
	got := KnownText(body.Messages, verifier.Tools{Map: profiles.Tools})
	if got["total.py"] != want[len(want)-1] {
		t.Errorf("in the next turn: got %q, want %q", got["total.py"], want[len(want)-1])
	}
}
