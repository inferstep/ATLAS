package candidates

import (
	"encoding/json"
	"fmt"
	"maps"
	"reflect"
	"slices"
	"strconv"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/verifier"
	"github.com/itigges22/atlas-proxy/internal/wire"
)

// The recorded turn writes short programs. The replies of these tests write a file that is large enough for V3.
const (
	task     = "Write total.py so that it prints the sum of the numbers in numbers.txt. Run it to check it."
	newTotal = `def read_numbers(path):
    numbers = []
    with open(path) as lines:
        for line in lines:
            if line.strip():
                numbers.append(int(line))
    return numbers


if __name__ == "__main__":
    print(sum(read_numbers("numbers.txt")))
`
)

var clientTools = verifier.Tools{Map: profiles.Tools, ClientRows: profiles.Compaction.ClientRows}

func recordedMessages(t *testing.T) []openai.Message {
	t.Helper()
	var body struct {
		Messages []openai.Message `json:"messages"`
	}
	readJSON(t, recording+"17.json", &body)
	return body.Messages
}

// failedTurn gives the recorded turn with pytest in place of the program run, because only a failed test command starts a repair.
// It leaves out messages 8 to 11, which repeat the first run. The first failed check is message 7 and the second is message 11.
func failedTurn(t *testing.T) []openai.Message {
	t.Helper()
	recorded := recordedMessages(t)
	turn := slices.Concat(recorded[:8], recorded[12:])
	for i, message := range turn {
		if len(message.ToolCalls) == 1 && message.ToolCalls[0].Function.Name == "shell" {
			turn[i].ToolCalls = callReply("shell", `{"command":"pytest"}`).ToolCalls
			turn[i].ToolCalls[0].ID = message.ToolCalls[0].ID
		}
	}
	return turn
}

func callReply(tool, arguments string) openai.AssistantReply {
	return openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
		{ID: "call_new", Type: "function", Function: openai.FunctionCall{Name: tool, Arguments: arguments}}}}
}

// firstRequest gives the V3 request for the first call of a reply. A reply with no call gives no request.
func firstRequest(messages []openai.Message, reply openai.AssistantReply, limits *wire.V3Limits) (wire.V3GenerateRequest, bool) {
	if len(reply.ToolCalls) == 0 {
		return wire.V3GenerateRequest{}, false
	}
	return NewChainWalk(messages, clientTools).Request(reply.ToolCalls[0], limits)
}

// The V3 service reads the same file in tests/v3-service/pipeline/test_turn_stage.py.
// The request of the endpoint has one more field: the empty stages object, which switches no stage off
// and makes the service send its stage events.
func TestNewRequestOfAFailedTurnIsTheSharedRequest(t *testing.T) {
	var want map[string]any
	readJSON(t, "../../../v3-service/testdata/candidate_request.json", &want)
	want["stages"] = map[string]any{}
	messages := failedTurn(t)[:12] // up to the second failed check
	reply := callReply("write", `{"path":"total.py","content":`+strconv.Quote(newTotal)+`}`)

	request, ok := firstRequest(messages, reply, &wire.V3Limits{ModelCalls: 20, Candidates: 3, Repairs: 1})

	if !ok {
		t.Fatal("got no request")
	}
	data, err := json.Marshal(request)
	if err != nil {
		t.Fatal(err)
	}
	var got map[string]any
	if err := json.Unmarshal(data, &got); err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(got, want) {
		t.Errorf("got %s\nwant %v", data, want)
	}
}

func TestNewRequestOfAnEditHasTheTextBeforeTheEdit(t *testing.T) {
	const written = "print(sum(open(\"numbers.txt\")))\n"
	messages := failedTurn(t)[:8] // up to the first failed check
	reply := callReply("edit", `{"path":"./total.py","oldString":`+strconv.Quote(written)+`,"newString":`+strconv.Quote(newTotal)+`}`)

	got, ok := firstRequest(messages, reply, nil)

	if !ok || got.Turn == nil || got.Turn.StartStage != "pr_cot" || len(got.Turn.Failures) != 1 {
		t.Fatalf("got %+v, %v, want a repair request with one failure", got, ok)
	}
	if got.FilePath != "./total.py" || got.BaselineCode != written || got.Turn.Failures[0].Code != written {
		t.Errorf("got path %q, baseline %q and failed code %q", got.FilePath, got.BaselineCode, got.Turn.Failures[0].Code)
	}
	if want := map[string]string{"numbers.txt": "4\n5\n6"}; got.UserMessage != task || !maps.Equal(got.ProjectContext, want) {
		t.Errorf("got task %q and other files %q, want %q", got.UserMessage, got.ProjectContext, want)
	}
}

func TestNewRequestGivesNoRequest(t *testing.T) {
	failed := failedTurn(t)[:8] // up to the first failed check
	sixFailed := failed
	for number := range 5 {
		sixFailed = slices.Concat(sixFailed, writeAndTest(number, "print(14)\n", "1 failed\n\nExit code: 1"))
	}
	unknown := slices.Concat(failed, changedByACommand())
	write := callReply("write", `{"path":"total.py","content":`+strconv.Quote(newTotal)+`}`)
	text := "The program is complete."
	for _, tc := range []struct {
		name     string
		messages []openai.Message
		reply    openai.AssistantReply
	}{
		{"a text reply", failed, openai.AssistantReply{Role: "assistant", Content: &text}},
		{"a call of another tool", failed, callReply("shell", `{"command":"python3 total.py"}`)},
		{"a file that is not a code file", failed,
			callReply("write", `{"path":"notes.md","content":`+strconv.Quote(newTotal)+`}`)},
		{"a short code file", failed, callReply("write", `{"path":"total.py","content":"print(15)\n"}`)},
		{"a write with no path", failed, callReply("write", `{"content":`+strconv.Quote(newTotal)+`}`)},
		{"an edit of a file with no known text", unknown,
			callReply("edit", `{"path":"total.py","oldString":"print","newString":`+strconv.Quote(newTotal)+`}`)},
		{"an edit that does not apply", failed,
			callReply("edit", `{"path":"total.py","oldString":"absent","newString":`+strconv.Quote(newTotal)+`}`)},
		{"a turn with six failed checks", sixFailed, write},
	} {
		if got, ok := firstRequest(tc.messages, tc.reply, nil); ok {
			t.Errorf("%s: got %+v, want no request", tc.name, got)
		}
	}
}

// changedByACommand gives the messages of a command that changes total.py, so its text is not known after them.
func changedByACommand() []openai.Message {
	return []openai.Message{
		{Role: "assistant", ToolCalls: callReply("shell", `{"command":"sed -i s/open/print/ total.py"}`).ToolCalls},
		{Role: "tool", ToolCallID: "call_new", Content: json.RawMessage(`"done"`)},
	}
}

// A command changes total.py between the write and its failed check, so the failed text is not known.
func TestNewRequestLeavesOutAFailureWithNoKnownText(t *testing.T) {
	turn := failedTurn(t)
	messages := slices.Concat(turn[:6], changedByACommand(), turn[6:8])
	if failed := ChainPosition(messages, clientTools).Failed; len(failed) != 1 {
		t.Fatalf("got failed checks %v, want one", failed)
	}
	reply := callReply("write", `{"path":"total.py","content":`+strconv.Quote(newTotal)+`}`)

	got, ok := firstRequest(messages, reply, nil)

	if ok {
		t.Errorf("got %+v, want no request: no failed text is known", got)
	}

	got, ok = firstRequest(slices.Concat(messages, turn[8:12]), reply, nil)

	if !ok || got.Turn == nil {
		t.Fatalf("got %+v, %v, want a repair request", got, ok)
	}
	if got.Turn.StartStage != "refinement" || len(got.Turn.Failures) != 1 || got.Turn.Failures[0].Code != got.BaselineCode {
		t.Errorf("got turn %+v, want a refinement turn with the second failure only", got.Turn)
	}
}

func TestNewRequestNeverTakesAClientRowAsTheTask(t *testing.T) {
	if len(clientTools.ClientRows) == 0 {
		t.Fatal("the client profile has no client rows")
	}
	reply := callReply("write", `{"path":"total.py","content":`+strconv.Quote(newTotal)+`}`)
	for _, start := range clientTools.ClientRows {
		row := openai.Message{Role: "user", Content: json.RawMessage(strconv.Quote(start + " more text"))}

		got, ok := firstRequest(append(failedTurn(t)[:8], row), reply, nil)

		if !ok || got.UserMessage != task || !maps.Equal(got.ProjectContext, map[string]string{"numbers.txt": "4\n5\n6"}) {
			t.Errorf("%q: got %+v, %v", start, got, ok)
		}
	}
}

func TestWalkGivesALaterCallTheTextThatAnEarlierCallLeaves(t *testing.T) {
	write := callReply("write", `{"path":"total.py","content":`+strconv.Quote(newTotal)+`}`).ToolCalls[0]
	run := callReply("shell", `{"command":"python3 total.py"}`).ToolCalls[0]
	edit := callReply("edit", `{"path":"total.py","oldString":"numbers.append(int(line))","newString":"numbers.append(float(line))"}`).ToolCalls[0]
	walk := NewChainWalk(failedTurn(t)[:8], clientTools)

	first, firstOK := walk.Request(write, nil)
	walk.Deliver(write)
	_, runOK := walk.Request(run, nil)
	walk.Deliver(run)
	second, secondOK := walk.Request(edit, nil)

	if !firstOK || runOK || !secondOK {
		t.Fatalf("requests: write %v, shell %v, edit %v; want true, false, true", firstOK, runOK, secondOK)
	}
	if first.BaselineCode == newTotal || second.BaselineCode != newTotal {
		t.Errorf("only the edit starts from the text of the write: got baselines %q and %q", first.BaselineCode, second.BaselineCode)
	}
}

// The first edit starts from a text that is not known, so the text after it is not known.
func TestWalkGivesNoRequestForAnEditAfterAnEditOfUnknownText(t *testing.T) {
	blind := callReply("edit", `{"path":"total.py","oldString":"print","newString":"return"}`).ToolCalls[0]
	edit := callReply("edit", `{"path":"total.py","oldString":"return","newString":`+strconv.Quote(newTotal)+`}`).ToolCalls[0]
	walk := NewChainWalk(slices.Concat(failedTurn(t)[:8], changedByACommand()), clientTools)

	walk.Deliver(blind)
	got, ok := walk.Request(edit, nil)

	if ok {
		t.Errorf("got %+v, want no request", got)
	}
}

// The client wrote notes.md. Its text is the text of the row, and the reply edits it.
func TestCheckEditFollowsTheEditRuleOfTheClient(t *testing.T) {
	applies := func(matches int) EditCheck { return EditCheck{Checked: true, Applies: true, Matches: matches} }
	fails := func(matches int) EditCheck { return EditCheck{Checked: true, Matches: matches} }
	for _, tc := range []struct {
		name, text, edit string
		want             EditCheck
	}{
		{"one place", "a\nb\n", `{"path":"notes.md","oldString":"b","newString":"c"}`, applies(1)},
		{"no place", "a\nb\n", `{"path":"notes.md","oldString":"x","newString":"c"}`, fails(0)},
		{"no place, replace all", "a\nb\n", `{"path":"notes.md","oldString":"x","newString":"c","replaceAll":true}`, fails(0)},
		{"two places", "b\nb\n", `{"path":"notes.md","oldString":"b","newString":"c"}`, fails(2)},
		{"two places, replace all", "b\nb\n", `{"path":"notes.md","oldString":"b","newString":"c","replaceAll":true}`, applies(2)},
		{"two places that overlap", "aaa", `{"path":"notes.md","oldString":"aa","newString":"c"}`, applies(1)},
		{"spaces at a line end of the file", "a  \nb\n", `{"path":"notes.md","oldString":"a\nb","newString":"c"}`, applies(0)},
		{"spaces at a line end of the old text", "a\nb\n", `{"path":"notes.md","oldString":"a \t\nb","newString":"c"}`, applies(0)},
		{"other spaces at a line start", "a\n  b\n", `{"path":"notes.md","oldString":"a\n    b","newString":"c"}`, fails(0)},
		{"typographic quote, dash and space", "it\u2019s 1\u20132\u00a0m", `{"path":"notes.md","oldString":"it's 1-2 m","newString":"c"}`, applies(0)},
		{"Windows line ends", "a\r\nb\r\n", `{"path":"notes.md","oldString":"a\nb","newString":"c"}`, applies(0)},
		{"a final newline that a read does not show", "a\nb", `{"path":"notes.md","oldString":"b\n","newString":"c\n"}`, applies(1)},
		{"a last line with no newline that repeats the old text", "x = 1\ny = 2\nx = 1", `{"path":"notes.md","oldString":"x = 1\n","newString":"c\n"}`, applies(1)},
		{"two places before such a last line", "b\nb\nb", `{"path":"notes.md","oldString":"b\n","newString":"c\n"}`, fails(2)},
		{"a second final newline that a read does not show", "a\n", `{"path":"notes.md","oldString":"a\n\n","newString":"c\n"}`, applies(1)},
		{"another file", "a", `{"path":"other.md","oldString":"x","newString":"c"}`, EditCheck{}},
		{"no path", "a", `{"oldString":"x","newString":"c"}`, EditCheck{}},
		{"no old text", "a", `{"path":"notes.md","newString":"c"}`, EditCheck{}},
		{"empty old text", "a", `{"path":"notes.md","oldString":"","newString":"c"}`, EditCheck{}},
		{"no new text", "a", `{"path":"notes.md","oldString":"x"}`, EditCheck{}},
	} {
		walk := NewChainWalk(nil, clientTools)
		walk.Deliver(callReply("write", `{"path":"notes.md","content":`+strconv.Quote(tc.text)+`}`).ToolCalls[0])

		got := walk.CheckEdit(callReply("edit", tc.edit).ToolCalls[0])

		if got != tc.want {
			t.Errorf("%s: got %+v, want %+v", tc.name, got, tc.want)
		}
	}
}

// Each row gives the calls between the write of notes.md and an edit of the text "new" in it.
func TestCheckEditUsesTheTextThatTheEarlierCallsLeave(t *testing.T) {
	const makesNew = `{"path":"notes.md","oldString":"old","newString":"new"}`
	const cannotApply = `{"path":"notes.md","oldString":"missing","newString":"new"}`
	for _, tc := range []struct {
		name  string
		calls []openai.ToolCall
		want  EditCheck
	}{
		{"no call", nil, EditCheck{Checked: true}},
		{"an edit that makes the text", callReply("edit", makesNew).ToolCalls, EditCheck{Checked: true, Applies: true, Matches: 1}},
		{"an edit that cannot apply", callReply("edit", cannotApply).ToolCalls, EditCheck{}},
		{"a command that can change files", callReply("shell", `{"command":"sed -i s/old/new/ notes.md"}`).ToolCalls, EditCheck{}},
		{"a command that only reads", callReply("shell", `{"command":"cat notes.md"}`).ToolCalls, EditCheck{Checked: true}},
	} {
		walk := NewChainWalk(nil, clientTools)
		walk.Deliver(callReply("write", `{"path":"notes.md","content":"old"}`).ToolCalls[0])
		for _, call := range tc.calls {
			walk.Deliver(call)
		}

		got := walk.CheckEdit(callReply("edit", `{"path":"notes.md","oldString":"new","newString":"newer"}`).ToolCalls[0])

		if got != tc.want {
			t.Errorf("%s: got %+v, want %+v", tc.name, got, tc.want)
		}
	}
}

// writeAndTest gives the messages of write number of total.py and of one test run after it.
func writeAndTest(number int, content, testResult string) []openai.Message {
	arguments, _ := json.Marshal(map[string]string{"path": "total.py", "content": content})
	write := callReply("write", string(arguments)).ToolCalls
	write[0].ID = fmt.Sprintf("write_%d", number)
	test := callReply("shell", `{"command":"pytest"}`).ToolCalls
	test[0].ID = fmt.Sprintf("test_%d", number)
	return []openai.Message{
		{Role: "assistant", ToolCalls: write},
		{Role: "tool", ToolCallID: write[0].ID, Content: json.RawMessage(`"Wrote file successfully: total.py"`)},
		{Role: "assistant", ToolCalls: test},
		{Role: "tool", ToolCallID: test[0].ID, Content: json.RawMessage(strconv.Quote(testResult))},
	}
}

func TestChainWalkSendsTheCodeAndTheResultOfEachFailedCheck(t *testing.T) {
	const firstResult, secondResult = "E   assert '4' == 15\n1 failed\n\nExit code: 1", "E   assert 14 == 15\n1 failed\n\nExit code: 1"
	messages := slices.Concat([]openai.Message{{Role: "user", Content: json.RawMessage(strconv.Quote(task))}},
		writeAndTest(1, "print('4')\n", firstResult), writeAndTest(2, "print(14)\n", secondResult))
	limits := &wire.V3Limits{ModelCalls: 40, Candidates: 6, Repairs: 2}
	next := callReply("write", `{"path":"total.py","content":`+strconv.Quote(newTotal)+`}`).ToolCalls[0]

	got, ok := NewChainWalk(messages, clientTools).Request(next, limits)

	want := wire.V3GenerateRequest{FilePath: "total.py", BaselineCode: "print(14)\n", ProjectContext: map[string]string{},
		UserMessage: task, Tier: 2, Limits: limits, Stages: map[string]bool{},
		Turn: &wire.V3Turn{StartStage: "refinement", Failures: []wire.V3Failure{
			{Code: "print('4')\n", Error: firstResult}, {Code: "print(14)\n", Error: secondResult}}}}
	if !ok || !reflect.DeepEqual(got, want) {
		t.Errorf("got %+v with turn %+v, %v\nwant %+v with turn %+v", got, got.Turn, ok, want, want.Turn)
	}
}

func TestChainWalkGivesNoRequestWithoutAFailedCheckOfAKnownFile(t *testing.T) {
	start := []openai.Message{{Role: "user", Content: json.RawMessage(strconv.Quote(task))}}
	for name, tc := range map[string]struct {
		messages []openai.Message
		path     string
	}{
		"no failed check":                       {slices.Concat(start, writeAndTest(1, "print(15)\n", "1 passed")), "total.py"},
		"the messages do not show the old code": {slices.Concat(start, writeAndTest(1, "print(14)\n", "1 failed\n\nExit code: 1")), "other.py"},
	} {
		next := callReply("write", `{"path":"`+tc.path+`","content":`+strconv.Quote(newTotal)+`}`).ToolCalls[0]

		got, ok := NewChainWalk(tc.messages, clientTools).Request(next, nil)

		if ok {
			t.Errorf("%s: got the request %+v, want none", name, got)
		}
	}
}
