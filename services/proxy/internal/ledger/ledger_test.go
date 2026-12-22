package ledger

import (
	"encoding/json"
	"reflect"
	"regexp"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/candidates"
	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

func user(text string) openai.Message {
	content, _ := json.Marshal(text)
	return openai.Message{Role: "user", Content: content}
}

func call(id, tool, arguments string) openai.Message {
	return openai.Message{Role: "assistant", ToolCalls: []openai.ToolCall{
		{ID: id, Type: "function", Function: openai.FunctionCall{Name: tool, Arguments: arguments}}}}
}

func result(id, text string) openai.Message {
	content, _ := json.Marshal(text)
	return openai.Message{Role: "tool", ToolCallID: id, Content: content}
}

func read(messages []openai.Message) Ledger {
	return Read(messages, profiles.Tools, profiles.Compaction)
}

func expect(t *testing.T, got, want any) {
	t.Helper()
	if !reflect.DeepEqual(got, want) {
		gotJSON, _ := json.MarshalIndent(got, "", " ")
		wantJSON, _ := json.MarshalIndent(want, "", " ")
		t.Errorf("got %s\nwant %s", gotJSON, wantJSON)
	}
}

func TestUserMessagesAreWordForWord(t *testing.T) {
	image := `[{"type":"image_url","image_url":{"url":"data:x"}}]`
	ledger := read([]openai.Message{
		{Role: "system", Content: json.RawMessage(`"You are a coding agent."`)},
		user("  Fix the total.\n\n\tKeep <tabs> & spaces.  "),
		{Role: "assistant", Content: json.RawMessage(`"Done."`)},
		user("Your last response hit the output token limit. Continue."),
		{Role: "assistant", Content: json.RawMessage(`"Done."`)},
		{Role: "user", Content: json.RawMessage(`[{"type":"text","text":"Now "},{"type":"text","text":"the tax."}]`)},
		{Role: "user", Content: json.RawMessage(image)},
	})

	expect(t, ledger.UserMessages, []UserMessage{
		{Place{Task: 1, Request: 1, Message: 1}, "  Fix the total.\n\n\tKeep <tabs> & spaces.  "},
		{Place{Task: 2, Request: 1, Message: 5}, "Now the tax."},
		{Place{Task: 3, Request: 1, Message: 6}, image},
	})
}

func TestRowsOfTheClientAreNoUserMessages(t *testing.T) {
	ledger := read([]openai.Message{
		user("<conversation-checkpoint>\n<summary>\nRun `pytest` after the change of `shop/total.py`.\n</summary>\n</conversation-checkpoint>"),
		user("The previous response was interrupted. Continue."),
		user("<system-update>\nThe date changed.\n</system-update>"),
		user("You MUST summarize the conversation above into a structured summary."),
	})

	expect(t, ledger, Ledger{Copies: map[string]string{}})
}

func TestTheTranscriptRowOfASummaryRequestIsNoUserMessage(t *testing.T) {
	conversation := user("[User]: Fix `shop/total.py` and run the tests.\n\n[Assistant]: Done.")

	inSummaryRequest := read([]openai.Message{conversation, user("You MUST summarize the conversation above into a structured summary.")})
	expect(t, inSummaryRequest, Ledger{Copies: map[string]string{}})

	// In each other request, a user can type such a text.
	typed := read([]openai.Message{conversation})
	expect(t, typed.UserMessages, []UserMessage{
		{Place{Task: 1, Request: 1, Message: 0}, "[User]: Fix `shop/total.py` and run the tests.\n\n[Assistant]: Done."}})
}

func TestTheNewestActionOfAFileWins(t *testing.T) {
	ledger := read([]openai.Message{
		user("Hello"),
		call("1", "write", `{"path":"a.py","content":"x = 1"}`), result("1", "Wrote file successfully: a.py"),
		call("2", "read", `{"path":"b.py"}`), result("2", "Read file b.py, lines 1-1\n1: y = 1"),
		call("3", "edit", `{"path":"./a.py","oldString":"1","newString":"2"}`), result("3", "Edited ./a.py (1 replacement)"),
		// A failed write and a failed edit change nothing.
		call("4", "write", `{"path":"b.py","content":"z"}`), result("4", `{"error":{"type":"unknown","message":"Unable to write b.py"}}`),
		call("5", "edit", `{"path":"c.py","oldString":"1","newString":"2"}`), result("5", `{"error":{"type":"unknown","message":"No match"}}`),
	})

	expect(t, ledger.Files, []File{
		{Place: Place{Task: 1, Request: 3, Message: 4}, Path: "b.py", Action: toolmap.Read},
		{Place: Place{Task: 1, Request: 4, Message: 6}, Path: "a.py", Action: toolmap.Edit, Changed: true},
	})
	expect(t, ledger.Copies, map[string]string{"a.py": "x = 2", "b.py": "y = 1"})
}

func TestAReadKeepsTheSignOfAChange(t *testing.T) {
	ledger := read([]openai.Message{
		user("Hello"),
		call("1", "write", `{"path":"a.py","content":"x = 1"}`), result("1", "Wrote file successfully: a.py"),
		user("Now read it."),
		call("2", "read", `{"path":"a.py"}`), result("2", "Read file a.py, lines 1-1\n1: x = 1"),
	})

	expect(t, ledger.Files, []File{
		{Place: Place{Task: 2, Request: 2, Message: 5}, Path: "a.py", Action: toolmap.Read, Changed: true}})
}

func TestAShellCommandCanMakeAFileOld(t *testing.T) {
	known, gone := map[string]string{"a.json": "1"}, map[string]string{}
	for _, tc := range []struct {
		command  string
		canBeOld bool
		copies   map[string]string
	}{
		{"cat a.json", false, known},
		{"PYTHONPATH=. pytest -q", false, known},
		{"sed -i s/1/2/ a.json", true, gone},
		{"mkdir -p out && python3 -m shop.report", true, gone},
		// The program can write the file again. The candidate step keeps the copy, so the mark tells that it can be old.
		{"python3 -m shop.report", true, known},
		{"cat a.json; python3 report.py", true, known},
	} {
		t.Run(tc.command, func(t *testing.T) {
			arguments, _ := json.Marshal(map[string]string{"command": tc.command})
			ledger := read([]openai.Message{user("Hello"),
				call("1", "write", `{"path":"a.json","content":"1"}`), result("1", "Wrote file successfully: a.json"),
				call("2", "shell", string(arguments)), result("2", "(no output)")})

			expect(t, ledger.Files, []File{
				{Place: Place{Task: 1, Request: 2, Message: 2}, Path: "a.json", Action: toolmap.Write, Changed: true, CanBeOld: tc.canBeOld}})
			expect(t, ledger.Copies, tc.copies)
		})
	}
}

func TestOnlyTheFullTextOfAFileEndsTheMark(t *testing.T) {
	for _, tc := range []struct {
		name     string
		call     openai.Message
		result   openai.Message
		action   toolmap.Class
		canBeOld bool
		copies   map[string]string
	}{
		{
			"a read of a part",
			call("3", "read", `{"path":"out.json","limit":1}`),
			result("3", "Read file out.json, lines 1-1\n1: new"),
			toolmap.Read, true, map[string]string{"out.json": "a\nb"},
		},
		{
			"an edit of the old copy",
			call("3", "edit", `{"path":"out.json","oldString":"a","newString":"c"}`),
			result("3", "Edited out.json (1 replacement)"),
			toolmap.Edit, true, map[string]string{"out.json": "c\nb"},
		},
		{
			"a complete read",
			call("3", "read", `{"path":"out.json"}`),
			result("3", "Read file out.json, lines 1-1\n1: new"),
			toolmap.Read, false, map[string]string{"out.json": "new"},
		},
		{
			"a write",
			call("3", "write", `{"path":"out.json","content":"new"}`),
			result("3", "Wrote file successfully: out.json"),
			toolmap.Write, false, map[string]string{"out.json": "new"},
		},
	} {
		t.Run(tc.name, func(t *testing.T) {
			ledger := read([]openai.Message{
				user("Hello"),
				call("1", "write", `{"path":"out.json","content":"a\nb"}`), result("1", "Wrote file successfully: out.json"),
				call("2", "shell", `{"command":"python3 -m shop.report"}`), result("2", "(no output)"),
				tc.call, tc.result})

			expect(t, ledger.Files, []File{
				{Place: Place{Task: 1, Request: 4, Message: 6}, Path: "out.json", Action: tc.action, Changed: true, CanBeOld: tc.canBeOld}})
			expect(t, ledger.Copies, tc.copies)
		})
	}
}

func TestCommands(t *testing.T) {
	ledger := read([]openai.Message{
		user("Hello"),
		call("1", "shell", `{"command":"pytest"}`), result("1", "1 failed\nExit code: 1"),
		call("2", "write", `{"path":"a.py","content":"x"}`), result("2", "Wrote file successfully: a.py"),
		call("3", "shell", `{"command":"pytest"}`), result("3", "3 passed"),
		// A failed write is not a write.
		call("4", "write", `{"path":"a.py","content":"y"}`), result("4", `{"error":{"type":"unknown","message":"Unable to write a.py"}}`),
	})

	expect(t, ledger.Commands, []Command{
		{Place: Place{Task: 1, Request: 2, Message: 2}, Text: "pytest", ExitLine: "Exit code: 1", WriteAfter: true},
		{Place: Place{Task: 1, Request: 4, Message: 6}, Text: "pytest"},
	})
}

func TestTheNextRunOfTheSameCommandClosesAFailure(t *testing.T) {
	messages := []openai.Message{
		user("Hello"),
		call("1", "shell", `{"command":"pytest"}`), result("1", "E  assert 1 == 2\nExit code: 1"),
		call("2", "shell", `{"command":"make"}`), result("2", `{"error":{"type":"unknown","message":"timeout"}}`),
		call("3", "shell", `{"command":"pytest"}`), result("3", "E  assert 1 == 3\nExit code: 1"),
		call("4", "shell", `{"command":"pytest -q"}`), result("4", "3 passed"),
	}
	makeFailure := Failure{Place: Place{Task: 1, Request: 3, Message: 4}, Command: "make", Error: `{"error":{"type":"unknown","message":"timeout"}}`}

	expect(t, read(messages).Failures, []Failure{makeFailure,
		{Place: Place{Task: 1, Request: 4, Message: 6}, Command: "pytest", Error: "E  assert 1 == 3\nExit code: 1"}})

	messages = append(messages, call("5", "shell", `{"command":"pytest"}`), result("5", "3 passed"))
	expect(t, read(messages).Failures, []Failure{makeFailure})
}

func TestTheErrorTextOfAFailureHasALimit(t *testing.T) {
	const exit = "\nExit code: 1"
	atLimit := strings.Repeat("é", errorLimit-len(exit)) + exit

	for _, tc := range []struct {
		text string
		cut  bool
	}{{atLimit, false}, {"first line\n" + atLimit, true}} {
		ledger := read([]openai.Message{user("Hello"), call("1", "shell", `{"command":"pytest"}`), result("1", tc.text)})
		expect(t, ledger.Failures, []Failure{
			{Place: Place{Task: 1, Request: 2, Message: 2}, Command: "pytest", Error: atLimit, Cut: tc.cut}})
	}
}

func TestObligations(t *testing.T) {
	messages := []openai.Message{
		user("Fix `shop/total.py` as docs/rules.md tells. Then run `pytest`."),
		call("1", "edit", `{"path":"/work/shop/total.py","oldString":"1","newString":"2"}`), result("1", "Edited /work/shop/total.py (1 replacement)"),
		call("2", "shell", `{"command":"pytest"}`), result("2", "1 failed\nExit code: 1"),
	}
	stated := Place{Task: 1, Request: 1, Message: 0}
	edited, tested := Place{Task: 1, Request: 2, Message: 2}, Place{Task: 1, Request: 3, Message: 4}
	rules := Obligation{Place: stated, Kind: NamedFile, File: "docs/rules.md", Status: NoChange}

	expect(t, read(messages[:1]).Obligations, []Obligation{
		{Place: stated, Kind: NamedFile, File: "shop/total.py", Status: NoChange}, rules,
		{Place: stated, Kind: TestRequest, Status: NotVerified}})
	expect(t, read(messages[:3]).Obligations, []Obligation{
		{Place: stated, Kind: NamedFile, File: "shop/total.py", Status: NotVerified, Evidence: &edited}, rules,
		{Place: stated, Kind: TestRequest, Status: NotVerified, Evidence: &edited}})
	expect(t, read(messages).Obligations, []Obligation{
		{Place: stated, Kind: NamedFile, File: "shop/total.py", Status: TestRan, Evidence: &tested}, rules,
		{Place: stated, Kind: TestRequest, Status: TestRan, Evidence: &tested}})

	// A later edit of the file sets it back.
	messages = append(messages,
		call("3", "edit", `{"path":"shop/total.py","oldString":"2","newString":"3"}`), result("3", "Edited shop/total.py (1 replacement)"))
	again := Place{Task: 1, Request: 4, Message: 6}
	expect(t, read(messages).Obligations, []Obligation{
		{Place: stated, Kind: NamedFile, File: "shop/total.py", Status: NotVerified, Evidence: &again}, rules,
		{Place: stated, Kind: TestRequest, Status: NotVerified, Evidence: &again}})
}

func TestACommandWithNoTestLeavesAnObligationOpen(t *testing.T) {
	stated := Place{Task: 1, Request: 1, Message: 0}
	for _, shellResult := range []string{
		"No module named pytest\nExit code: 1",
		"collected 0 items\n\nno tests ran in 0.01s\nExit code: 5",
		`{"error":{"type":"unknown","message":"The user rejected the command"}}`,
	} {
		ledger := read([]openai.Message{user("Run the tests."), call("1", "shell", `{"command":"pytest"}`), result("1", shellResult)})
		expect(t, ledger.Obligations, []Obligation{{Place: stated, Kind: TestRequest, Status: NotVerified}})
	}
}

func TestTheLedgerDoesNotSayThatWorkIsCorrect(t *testing.T) {
	ledger := read([]openai.Message{
		user("Change a.py and run the tests."),
		call("1", "write", `{"path":"a.py","content":"x"}`), result("1", "Wrote file successfully: a.py"),
		call("2", "shell", `{"command":"pytest"}`), result("2", "3 passed in 0.02s"),
	})

	text, err := json.Marshal(ledger)
	if err != nil {
		t.Fatal(err)
	}
	if claim := regexp.MustCompile(`(?i)pass|succe|correct|"verified`).Find(text); claim != nil {
		t.Errorf("the ledger says %q: %s", claim, text)
	}
}

func TestAnUnknownResultOrCallGivesNoFact(t *testing.T) {
	stated, written := Place{Task: 1, Request: 1, Message: 0}, Place{Task: 1, Request: 2, Message: 2}
	tested, unknown := Place{Task: 1, Request: 3, Message: 4}, Place{Task: 1, Request: 4, Message: 6}

	for _, tc := range []struct {
		name          string
		call, result  openai.Message
		fileCanBeOld  bool
		writeAfter    bool
		status        Status
		statusShownBy Place
	}{
		{"a write result of no known form makes the facts old",
			call("3", "write", `{"path":"a.py","content":"y"}`), result("3", "Something else"), true, true, NotVerified, unknown},
		{"a read result of no known form",
			call("3", "read", `{"path":"b.py"}`), result("3", "Something else"), false, false, TestRan, tested},
		{"a read with arguments that are not readable",
			call("3", "read", `{"path":`), result("3", "Read file b.py, lines 1-1\n1: y"), false, false, TestRan, tested},
		{"a read with a result that is not text",
			call("3", "read", `{"path":"b.py"}`), openai.Message{Role: "tool", ToolCallID: "3"}, false, false, TestRan, tested},
		{"a shell command with arguments that are not readable can change a file",
			call("3", "shell", `{"command":7}`), result("3", "Exit code: 1"), true, false, TestRan, tested},
		{"a tool that the profile does not name can change a file",
			call("3", "refactor", `null`), result("3", "Exit code: 1"), true, false, TestRan, tested},
		{"a result of no call",
			call("3", "write", `{"path":"a.py","content":"y"}`), result("9", "Wrote file successfully: a.py"), false, false, TestRan, tested},
	} {
		t.Run(tc.name, func(t *testing.T) {
			ledger := read([]openai.Message{user("Change a.py"),
				call("1", "write", `{"path":"a.py","content":"x"}`), result("1", "Wrote file successfully: a.py"),
				call("2", "shell", `{"command":"pytest"}`), result("2", "3 passed"),
				tc.call, tc.result})

			expect(t, ledger.Files, []File{{Place: written, Path: "a.py", Action: toolmap.Write, Changed: true, CanBeOld: tc.fileCanBeOld}})
			expect(t, ledger.Commands, []Command{{Place: tested, Text: "pytest", WriteAfter: tc.writeAfter}})
			expect(t, ledger.Failures, []Failure(nil))
			expect(t, ledger.Obligations, []Obligation{
				{Place: stated, Kind: NamedFile, File: "a.py", Status: tc.status, Evidence: &tc.statusShownBy}})
		})
	}
}

func TestTheToolNamesDoNotMatter(t *testing.T) {
	session := func(write, shell string) []openai.Message {
		return []openai.Message{user("Change a.py and run the tests."),
			call("1", write, `{"path":"a.py","content":"x"}`), result("1", "Wrote file successfully: a.py"),
			call("2", shell, `{"command":"pytest"}`), result("2", "1 failed\nExit code: 1")}
	}
	otherNames := toolmap.Map{"create_file": profiles.Tools["write"], "terminal": profiles.Tools["shell"]}

	want := read(session("write", "shell"))
	expect(t, Read(session("create_file", "terminal"), otherNames, profiles.Compaction), want)
	if len(want.Files) != 1 || len(want.Commands) != 1 || len(want.Failures) != 1 || len(want.Obligations) != 2 {
		t.Errorf("the session does not fill the ledger: %+v", want)
	}
}

func TestTheSameMessagesGiveTheSameLedger(t *testing.T) {
	messages := []openai.Message{user("Compare a.py, b.py and c.py."),
		call("1", "write", `{"path":"a.py","content":"x"}`), result("1", "Wrote file successfully: a.py"),
		call("2", "write", `{"path":"b.py","content":"x"}`), result("2", "Wrote file successfully: b.py"),
		call("3", "write", `{"path":"c.py","content":"x"}`), result("3", "Wrote file successfully: c.py")}

	first := read(messages)
	for range 20 {
		expect(t, read(messages), first)
	}
	expect(t, first.Copies, candidates.KnownText(messages, verifier.Tools{Map: profiles.Tools}))
}

func TestNamedFiles(t *testing.T) {
	for text, want := range map[string][]string{
		"Fix `shop/total.py`, \"./web/app.ts\" and /srv/a.go.":    {"shop/total.py", "web/app.ts", "/srv/a.go"},
		"Fix a.py. Then read a.py again (see docs/rules.md:12).":  {"a.py", "docs/rules.md"},
		"Run `python3 -m shop.report` with version 3.5x, e.g. 3.": nil,
		"Read https://example.com/guide.html and data/part-*.csv": nil,
		"Change each *_test.py and <name>.csv":                    nil,
		"Use response.json() and os.path":                         nil,
	} {
		expect(t, namedFiles(text), want)
	}
}

func TestAsksForTest(t *testing.T) {
	for text, want := range map[string]bool{
		"Run `python3 -m shop.report` to write `out/a.json` and run `pytest`.": true,
		"Do not print the rows. Run the full test suite.":                      true,
		"Fix the total and verify with\n`pytest`.":                             true,
		"Please add a regression test for the tax.":                            true,
		"Make sure that all tests pass.":                                       true,
		"Check it with python3 -m unittest.":                                   true,
		"Do not run the tests.":                                                false,
		"Fix the total, but don't write tests.":                                false,
		"The tests fail. What is wrong?":                                       false,
		"Run the latest report.":                                               false,
	} {
		if got := asksForTest(text); got != want {
			t.Errorf("asksForTest(%q) = %t, want %t", text, got, want)
		}
	}
}

func TestEachTaskHasItsOwnFilesAndReply(t *testing.T) {
	reply := func(text string) openai.Message {
		content, _ := json.Marshal(text)
		return openai.Message{Role: "assistant", Content: content}
	}
	textWithCall := call("5", "read", `{"path":"a.py"}`)
	textWithCall.Content = json.RawMessage(`"I read the file first."`)

	ledger := read([]openai.Message{
		reply("Hello."), // No task has it.
		user("Fix a.py."),
		call("1", "read", `{"path":"a.py"}`), result("1", "Read file a.py, lines 1-1\n1: x = 1"),
		call("2", "read", `{"path":"b.py"}`), result("2", "Read file b.py, lines 1-1\n1: y = 1"),
		call("3", "edit", `{"path":"/work/a.py"}`), result("3", "Edited /work/a.py (1 replacement)"),
		call("4", "write", `{"path":"c.py","content":"z"}`), result("4", `{"error":{"type":"unknown","message":"Unable to write c.py"}}`),
		reply("I fixed a.py."),
		user("Explain a.py."),
		textWithCall, result("5", "Read file a.py, lines 1-1\n1: x = 2"),
	})

	expect(t, ledger.Tasks, []Task{
		{Place: Place{Task: 1, Request: 1, Message: 1}, Written: []string{"/work/a.py"}, OnlyRead: []string{"b.py"},
			LastChange: 7, Reply: "I fixed a.py."},
		{Place: Place{Task: 2, Request: 1, Message: 11}, OnlyRead: []string{"a.py"}},
	})
}

func TestMarkedSentences(t *testing.T) {
	text := "Fix total.py. NEVER change the tests! Use Go\n- Don’t add a file\n- Run it each time\n- Nevertheless, whenever you can"

	expect(t, MarkedSentences(text), []string{"NEVER change the tests", "Don’t add a file", "Run it each time"})
	for _, marker := range []string{"always", "never", "from now on", "do not", "don't", "each time", "every time"} {
		if len(MarkedSentences("Please "+marker+" stop.")) != 1 {
			t.Errorf("%q marks no sentence", marker)
		}
	}
}
