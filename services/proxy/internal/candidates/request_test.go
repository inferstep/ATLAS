package candidates

import (
	"encoding/json"
	"fmt"
	"maps"
	"reflect"
	"slices"
	"strconv"
	"strings"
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

func callReply(tool, arguments string) openai.AssistantReply {
	return openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
		{ID: "call_new", Type: "function", Function: openai.FunctionCall{Name: tool, Arguments: arguments}}}}
}

// firstRequest gives the V3 request for the first call of a reply. A reply with no call gives no request.
func firstRequest(messages []openai.Message, reply openai.AssistantReply, gate GateResult, limits *wire.V3Limits) (wire.V3GenerateRequest, bool) {
	if len(reply.ToolCalls) == 0 {
		return wire.V3GenerateRequest{}, false
	}
	return NewWalk(messages, clientTools).Request(reply.ToolCalls[0], gate, limits)
}

// The V3 service reads the same file in tests/v3-service/pipeline/test_turn_stage.py.
// The request of the endpoint has one more field: the empty stages object, which switches no stage off
// and makes the service send its stage events.
func TestNewRequestOfAFailedTurnIsTheSharedRequest(t *testing.T) {
	var want map[string]any
	readJSON(t, "../../../v3-service/testdata/candidate_request.json", &want)
	want["stages"] = map[string]any{}
	messages := recordedMessages(t)[:16] // up to the second failed check
	reply := callReply("write", `{"path":"total.py","content":`+strconv.Quote(newTotal)+`}`)

	request, ok := firstRequest(messages, reply, GateResult{Passed: true},
		&wire.V3Limits{ModelCalls: 20, Candidates: 3, Repairs: 1})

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

func TestNewRequestOfAFirstReply(t *testing.T) {
	score, threshold := 1.5, -0.5
	reply := callReply("write", `{"path":"./total.py","content":`+strconv.Quote(newTotal)+`}`)
	for _, tc := range []struct {
		name string
		gate GateResult
		want wire.V3FirstReply
	}{
		{"passed gates with a score", GateResult{true, &score, &threshold},
			wire.V3FirstReply{Code: newTotal, GatesPassed: true, Score: &score, DeliverThreshold: &threshold}},
		{"failed gates", GateResult{}, wire.V3FirstReply{Code: newTotal}},
		{"a score with no threshold", GateResult{true, &score, nil}, wire.V3FirstReply{Code: newTotal, GatesPassed: true}},
		{"a threshold with no score", GateResult{true, nil, &threshold}, wire.V3FirstReply{Code: newTotal, GatesPassed: true}},
	} {
		// After 4 messages the client has read numbers.txt, and no message shows total.py.
		got, ok := firstRequest(recordedMessages(t)[:4], reply, tc.gate, nil)

		want := wire.V3GenerateRequest{FilePath: "./total.py", ProjectContext: map[string]string{"numbers.txt": "4\n5\n6"},
			UserMessage: task, Tier: 2, FirstReply: &tc.want, Stages: map[string]bool{}}
		if !ok || !reflect.DeepEqual(got, want) {
			t.Errorf("%s: got %+v, %v, want %+v", tc.name, got, ok, want)
		}
		data, err := json.Marshal(got)
		if err != nil {
			t.Fatal(err)
		}
		var keys map[string]any
		if err := json.Unmarshal(data, &keys); err != nil {
			t.Fatal(err)
		}
		if stages, sent := keys["stages"]; !sent || len(stages.(map[string]any)) != 0 {
			t.Errorf("%s: the request has stages %v, want the empty object", tc.name, stages)
		}
		if _, sent := keys["limits"]; sent {
			t.Errorf("%s: the request has limits, but the caller gave none", tc.name)
		}
	}
}

func TestNewRequestOfAnEditHasTheTextAfterTheEdit(t *testing.T) {
	messages := recordedMessages(t)[:6] // after the first write of total.py
	reply := callReply("edit", `{"path":"total.py","oldString":"print(sum(open(\"numbers.txt\")))\n","newString":`+
		strconv.Quote(newTotal)+`}`)

	got, ok := firstRequest(messages, reply, GateResult{Passed: true}, nil)

	if !ok || got.FirstReply == nil || got.Turn != nil {
		t.Fatalf("got %+v, %v, want a request with a first reply only", got, ok)
	}
	if got.BaselineCode != "print(sum(open(\"numbers.txt\")))\n" || got.FirstReply.Code != newTotal {
		t.Errorf("got baseline %q and reply %q", got.BaselineCode, got.FirstReply.Code)
	}
}

func TestNewRequestGivesNoRequest(t *testing.T) {
	messages := recordedMessages(t)
	write := callReply("write", `{"path":"total.py","content":`+strconv.Quote(newTotal)+`}`)
	text := "The program is complete."
	for _, tc := range []struct {
		name     string
		messages []openai.Message
		reply    openai.AssistantReply
	}{
		{"a text reply", messages[:4], openai.AssistantReply{Role: "assistant", Content: &text}},
		{"a call of another tool", messages[:4], callReply("shell", `{"command":"python3 total.py"}`)},
		{"a file that is not a code file", messages[:4],
			callReply("write", `{"path":"notes.md","content":`+strconv.Quote(newTotal)+`}`)},
		{"a short code file", messages[:4], callReply("write", `{"path":"total.py","content":"print(15)\n"}`)},
		{"a write with no path", messages[:4], callReply("write", `{"content":`+strconv.Quote(newTotal)+`}`)},
		{"an edit of a file with no known text", messages[:4],
			callReply("edit", `{"path":"total.py","oldString":"print","newString":`+strconv.Quote(newTotal)+`}`)},
		{"an edit that does not apply", messages[:6],
			callReply("edit", `{"path":"total.py","oldString":"absent","newString":`+strconv.Quote(newTotal)+`}`)},
		{"a turn with six failed checks", messages[:32], write},
	} {
		if got, ok := firstRequest(tc.messages, tc.reply, GateResult{Passed: true}, nil); ok {
			t.Errorf("%s: got %+v, want no request", tc.name, got)
		}
	}
}

// A command changes total.py between the write and its failed check, so the failed text is not known.
func TestNewRequestLeavesOutAFailureWithNoKnownText(t *testing.T) {
	recorded := recordedMessages(t)
	command := callReply("shell", `{"command":"sed -i s/open/print/ total.py"}`)
	messages := slices.Concat(recorded[:6],
		[]openai.Message{{Role: "assistant", ToolCalls: command.ToolCalls},
			{Role: "tool", ToolCallID: "call_new", Content: json.RawMessage(`"done"`)}},
		recorded[6:8])
	if failed := TurnPosition(messages, clientTools).Failed; len(failed) != 1 {
		t.Fatalf("got failed checks %v, want one", failed)
	}
	reply := callReply("write", `{"path":"total.py","content":`+strconv.Quote(newTotal)+`}`)

	got, ok := firstRequest(messages, reply, GateResult{Passed: true}, nil)

	if !ok || got.Turn != nil || got.FirstReply == nil || got.FirstReply.Code != newTotal {
		t.Errorf("got %+v, %v, want a request with a first reply only", got, ok)
	}

	got, ok = firstRequest(slices.Concat(messages, recorded[12:16]), reply, GateResult{Passed: true}, nil)

	if !ok || got.Turn == nil || got.FirstReply != nil {
		t.Fatalf("got %+v, %v, want a request with a turn only", got, ok)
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

		got, ok := firstRequest(append(recordedMessages(t)[:4], row), reply, GateResult{Passed: true}, nil)

		if !ok || got.UserMessage != task || !maps.Equal(got.ProjectContext, map[string]string{"numbers.txt": "4\n5\n6"}) {
			t.Errorf("%q: got %+v, %v", start, got, ok)
		}
	}
}

func TestWalkGivesALaterCallTheTextThatAnEarlierCallLeaves(t *testing.T) {
	write := callReply("write", `{"path":"total.py","content":`+strconv.Quote(newTotal)+`}`).ToolCalls[0]
	run := callReply("shell", `{"command":"python3 total.py"}`).ToolCalls[0]
	edit := callReply("edit", `{"path":"total.py","oldString":"numbers.append(int(line))","newString":"numbers.append(float(line))"}`).ToolCalls[0]
	walk := NewWalk(recordedMessages(t)[:4], clientTools)

	first, firstOK := walk.Request(write, GateResult{Passed: true}, nil)
	walk.Deliver(write)
	_, runOK := walk.Request(run, GateResult{Passed: true}, nil)
	walk.Deliver(run)
	second, secondOK := walk.Request(edit, GateResult{Passed: true}, nil)

	if !firstOK || runOK || !secondOK {
		t.Fatalf("requests: write %v, shell %v, edit %v; want true, false, true", firstOK, runOK, secondOK)
	}
	if first.FirstReply.Code != newTotal || second.BaselineCode != newTotal {
		t.Errorf("the edit must start from the text of the write: got baseline %q", second.BaselineCode)
	}
	if want := strings.Replace(newTotal, "int(line)", "float(line)", 1); second.FirstReply.Code != want {
		t.Errorf("first reply of the edit: got %q, want %q", second.FirstReply.Code, want)
	}
}

// The first edit starts from a text that is not known, so the text after it is not known.
func TestWalkGivesNoRequestForAnEditAfterAnEditOfUnknownText(t *testing.T) {
	blind := callReply("edit", `{"path":"total.py","oldString":"print","newString":"return"}`).ToolCalls[0]
	edit := callReply("edit", `{"path":"total.py","oldString":"return","newString":`+strconv.Quote(newTotal)+`}`).ToolCalls[0]
	walk := NewWalk(recordedMessages(t)[:4], clientTools)

	walk.Deliver(blind)
	got, ok := walk.Request(edit, GateResult{Passed: true}, nil)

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
		walk := NewWalk(nil, clientTools)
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
		walk := NewWalk(nil, clientTools)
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

	got, ok := NewChainWalk(messages, clientTools).Request(next, GateResult{Passed: true}, limits)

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

		got, ok := NewChainWalk(tc.messages, clientTools).Request(next, GateResult{Passed: true}, nil)

		if ok {
			t.Errorf("%s: got the request %+v, want none", name, got)
		}
	}
}
