package endpoint

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"path/filepath"
	"reflect"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

// noteOfChange is the note of a turn that changed a.py and ran no test.
// tests/e2e/test_phase0.py holds the same text for the function that removes the note.
const noteOfChange = "ATLAS note: changed files: a.py. No test command was recognized after the last change."

// text is the text of a reply, and "" for a reply with no text.
func (got clientReply) text() string {
	if got.message.Content == nil {
		return ""
	}
	return *got.message.Content
}

func TestNoteText(t *testing.T) {
	exit := func(run verifier.TestRun) verifier.WorkFacts {
		return verifier.WorkFacts{ChangedFiles: []string{"b.py", "a.py"}, ShellCommands: 1, Tests: 1, LastTest: &run}
	}
	for _, test := range []struct {
		name  string
		facts verifier.WorkFacts
		want  string
	}{
		{"no recognized test", verifier.WorkFacts{ChangedFiles: []string{"a.py"}}, noteOfChange},
		{"an exit line", exit(verifier.TestRun{ExitLine: "Exit code: 1", ErrorLine: "E   assert 3 == 4", Collected: true}),
			`ATLAS note: changed files: b.py, a.py. The last test command after the last change ended with "Exit code: 1".`},
		{"no exit line", exit(verifier.TestRun{Collected: true}),
			"ATLAS note: changed files: b.py, a.py. The client gave no exit line for the last test command after the last change."},
		{"a hidden status", exit(verifier.TestRun{ExitLine: "Exit code: 0", StatusHidden: true, Collected: true}),
			"ATLAS note: changed files: b.py, a.py. The exit status of the last test command after the last change is hidden by a later command."},
		{"a command that collected no test", exit(verifier.TestRun{ExitLine: "Exit code: 5"}),
			`ATLAS note: changed files: b.py, a.py. The last test command after the last change ended with "Exit code: 5". That command collected no test.`},
		{"more than ten files", verifier.WorkFacts{ChangedFiles: strings.Fields("a b c d e f g h i j k l")},
			"ATLAS note: changed files: a, b, c, d, e, f, g, h, i, j and 2 more. No test command was recognized after the last change."},
		{"a file name with a new line", verifier.WorkFacts{ChangedFiles: []string{"a\n\nb.py"}},
			"ATLAS note: changed files: a  b.py. No test command was recognized after the last change."},
	} {
		t.Run(test.name, func(t *testing.T) {
			got := noteText(test.facts)

			if got != test.want {
				t.Errorf("got\n%s\nwant\n%s", got, test.want)
			}
			if word := forbiddenWords.FindString(got); word != "" {
				t.Errorf("the note says %q", word)
			}
		})
	}
}

func TestFinalReplyHasTheNoteOnce(t *testing.T) {
	change := toolStep("call_1", "edit", "path", "a.py", "Edit applied successfully.")
	earlierTest := toolStep("call_0", "shell", "command", "pytest", "1 passed\n\nExit code: 0")
	laterTest := toolStep("call_2", "shell", "command", "pytest", "1 failed\n\nExit code: 1")
	exitNote := `ATLAS note: changed files: a.py. The last test command after the last change ended with "Exit code: 1".`
	for _, test := range []struct {
		name  string
		steps [][]any
		text  string // The text of the model.
		want  string
	}{
		{"a change with no test", [][]any{change}, "Ready.", "Ready.\n\n" + noteOfChange},
		{"a test only before the change", [][]any{earlierTest, change}, "Ready.", "Ready.\n\n" + noteOfChange},
		{"a test after the change", [][]any{change, laterTest}, "Ready.\n", "Ready.\n\n\n" + exitNote},
		{"a reply with no text", [][]any{change}, "", noteOfChange},
	} {
		for _, stream := range []bool{false, true} {
			t.Run(fmt.Sprintf("%s/stream=%t", test.name, stream), func(t *testing.T) {
				usage := openai.Usage{PromptTokens: 7, CompletionTokens: 5, TotalTokens: 12}
				wire := engineWire(t, openai.AssistantReply{Role: "assistant", Content: &test.text}, "stop", usage, stream)
				x := switchedRoute(t, ChatCompletions{FormChecks: true, EvidenceChain: true}, func(int, *http.Request) (*http.Response, error) {
					return wireResponse(http.StatusOK, wire), nil
				})
				request := agentRequest(test.steps...)
				request["stream"] = stream
				request["stream_options"] = map[string]bool{"include_usage": true}

				w := x.post(marshal(t, request))

				got := readClient(t, w.Body.String(), stream)
				if got.text() != test.want || got.finish != "stop" {
					t.Errorf("client got %s, want the text\n%s", w.Body.String(), test.want)
				}
				if !reflect.DeepEqual(got.usage, &usage) {
					t.Errorf("client got the usage %+v, want %+v", got.usage, usage)
				}
			})
		}
	}
}

// The note changes only the text of a complete reply.
func TestNoteKeepsTheUnknownFieldsOfTheEngine(t *testing.T) {
	const wire = `{"choices":[{"finish_reason":"stop","logprobs":{"n":1.00},"message":{"content":"Ready.%s","extra":[1],"role":"assistant"}}],"engine_extension":9007199254740993}`
	x := switchedRoute(t, ChatCompletions{FormChecks: true, EvidenceChain: true}, func(int, *http.Request) (*http.Response, error) {
		return wireResponse(http.StatusOK, fmt.Sprintf(wire, "")), nil
	})

	w := x.post(marshal(t, agentRequest(toolStep("call_1", "edit", "path", "a.py", "Edit applied successfully."))))

	if want := fmt.Sprintf(wire, `\n\n`+noteOfChange); w.Body.String() != want {
		t.Errorf("client got\n%s\nwant\n%s", w.Body.String(), want)
	}
}

func TestRepliesWithNoNote(t *testing.T) {
	text := "Ready."
	answer := openai.AssistantReply{Role: "assistant", Content: &text}
	call := oneCall("read", `{}`)
	call.Content = &text
	changed := toolStep("call_1", "edit", "path", "a.py", "Edit applied successfully.")
	for _, test := range []struct {
		name   string
		change func(request map[string]any)
		reply  openai.AssistantReply
		finish string
	}{
		{"a turn with no change", func(request map[string]any) {
			request["messages"] = agentRequest(readStep("call_1", "a.py", "text"))["messages"]
		}, answer, "stop"},
		{"a reply with a tool call", func(map[string]any) {}, call, "tool_calls"},
		{"a reply with a tool call and the finish reason stop", func(map[string]any) {}, call, "stop"},
		{"a summary request", func(request map[string]any) {
			request["messages"] = append(request["messages"].([]any),
				map[string]any{"role": "user", "content": profiles.Compaction.SummaryPrompts[0] + "."})
		}, answer, "stop"},
		{"the finish reason length", func(map[string]any) {}, answer, "length"},
		{"a title request", func(request map[string]any) {
			request["messages"].([]any)[0] = map[string]any{"role": "system", "content": profiles.TitlePrompt}
			delete(request, "tools")
		}, answer, "stop"},
		{"a fallback before the engine call", func(request map[string]any) {
			// The validator cannot compile this pattern.
			request["tools"] = json.RawMessage(strings.Replace(readTools, `{"type":"string"}`, `{"type":"string","pattern":"^(?!/etc)"}`, 1))
		}, answer, "stop"},
	} {
		for _, stream := range []bool{false, true} {
			t.Run(fmt.Sprintf("%s/stream=%t", test.name, stream), func(t *testing.T) {
				x := switchedRoute(t, ChatCompletions{FormChecks: true, EvidenceChain: true, TitleSystemPrompt: profiles.TitlePrompt,
					CompactionPrompts: profiles.Compaction.SummaryPrompts}, func(int, *http.Request) (*http.Response, error) {
					return wireResponse(http.StatusOK, engineWire(t, test.reply, test.finish, openai.Usage{CompletionTokens: 5}, stream)), nil
				})
				request := agentRequest(changed)
				request["stream"] = stream
				test.change(request)

				w := x.post(marshal(t, request))

				got := readClient(t, w.Body.String(), stream)
				if got.text() != text {
					t.Errorf("client got %s, want the text of the model", w.Body.String())
				}
			})
		}
	}
}

// The form check faults on the call of the engine reply, so the client gets that reply at Level 0.
func TestNoNoteAfterACheckFault(t *testing.T) {
	reply, text := oneCall("act", `{}`), "Done."
	reply.Content = &text
	x := switchedRoute(t, ChatCompletions{FormChecks: true, EvidenceChain: true}, func(int, *http.Request) (*http.Response, error) {
		return wireResponse(http.StatusOK, engineWire(t, reply, "stop", openai.Usage{CompletionTokens: 5}, false)), nil
	})
	request := agentRequest(toolStep("call_1", "edit", "path", "a.py", "Edit applied successfully."))
	request["tools"] = json.RawMessage(faultTools)

	w := x.post(marshal(t, request))

	if got := readClient(t, w.Body.String(), false); got.text() != text || len(x.generations) != 1 {
		t.Errorf("client got %s after %d engine calls, want the text of the model after one", w.Body.String(), len(x.generations))
	}
}

// The repair of a wrong call ends in an internal error, so the engine answers the client body again at Level 0.
// That body holds no returned note, and the reply gets none.
func TestNoNoteAfterAFaultOfARepair(t *testing.T) {
	x := switchedRoute(t, ChatCompletions{FormChecks: true, EvidenceChain: true}, func(number int, _ *http.Request) (*http.Response, error) {
		reply, finish := finalAnswer, "stop"
		if number < 3 {
			// The first arguments are not JSON. The second arguments make the validator fault.
			reply, finish = oneCall("act", []string{`{"x":`, `{}`}[number-1]), "tool_calls"
		}
		return wireResponse(http.StatusOK, engineWire(t, reply, finish, openai.Usage{CompletionTokens: 5}, false)), nil
	})
	request := agentRequest([]any{map[string]any{"role": "assistant", "content": "Hello.\n\n" + noteOfChange}},
		toolStep("call_1", "edit", "path", "a.py", "Edit applied successfully."))
	request["tools"] = json.RawMessage(faultTools)

	w := x.post(marshal(t, request))

	if got := readClient(t, w.Body.String(), false); got.text() != answerText {
		t.Errorf("client got %s, want the text of the model", w.Body.String())
	}
	if len(x.generations) != 3 || bytes.Contains(x.generations[2], []byte("ATLAS note")) {
		t.Errorf("the engine got %d requests, or a note in the last one", len(x.generations))
	}
}

func TestReturnedNoteDoesNotReachTheEngine(t *testing.T) {
	const checkpoint = "<conversation-checkpoint>\n<summary>\nA flag.\n</summary>\n<recent-context>\n"
	uncompilable := strings.Replace(readTools, `{"type":"string"}`, `{"type":"string","pattern":"^(?!/etc)"}`, 1)
	text := func(role, content string) string {
		return string(marshal(t, map[string]string{"role": role, "content": content}))
	}
	part := func(content string) string {
		return `{"role":"assistant","content":[{"type":"text","text":"First."},` + string(marshal(t, map[string]string{"type": "text", "text": content})) + `]}`
	}
	summaryPrompt := text("user", profiles.Compaction.SummaryPrompts[0]+".")
	for _, test := range []struct {
		name, tools, row, want string
		last                   string // The last message of the request.
	}{
		{"a string", readTools, text("assistant", "Ready.\n\n"+noteOfChange), text("assistant", "Ready."), text("user", "Thanks.")},
		{"a reply that was only the note", readTools, text("assistant", noteOfChange), text("assistant", ""), text("user", "Thanks.")},
		{"text parts", readTools, part("Ready.\n\n" + noteOfChange), part("Ready."), text("user", "Thanks.")},
		{"a summary request with no tools", "", text("assistant", "Ready.\n\n"+noteOfChange), text("assistant", "Ready."), summaryPrompt},
		{"a request with no tools", "", text("assistant", "Ready.\n\n"+noteOfChange), text("assistant", "Ready."), text("user", "Thanks.")},
		{"a fallback to the client body", uncompilable, text("assistant", "Ready.\n\n"+noteOfChange), text("assistant", "Ready."), text("user", "Thanks.")},
		{"a checkpoint row", readTools,
			text("user", checkpoint+"[Assistant]: Ready.\n\n"+noteOfChange+"\n\n[Assistant]: "+noteOfChange+"\n\n[User]: Go on.\n</recent-context>"),
			text("user", checkpoint+"[Assistant]: Ready.\n\n[Assistant]: \n\n[User]: Go on.\n</recent-context>"), text("user", "Thanks.")},
		{"a typed row with the words of the note", readTools, text("user", "Why?\n\n"+noteOfChange), text("user", "Why?\n\n"+noteOfChange), text("user", "Thanks.")},
	} {
		t.Run(test.name, func(t *testing.T) {
			x := switchedRoute(t, ChatCompletions{FormChecks: true, EvidenceChain: true, CompactionPrompts: profiles.Compaction.SummaryPrompts,
				Sessions: session.NewStore(session.Options{DataDir: t.TempDir(), Compaction: profiles.Compaction})}, answerEngine(t, false))
			request := func(row string) string {
				tools := ""
				if test.tools != "" {
					tools = `,"tools":` + test.tools
				}
				return `{"model":"test-model","engine_option":9007199254740993` + tools + `,"messages":[` + text("user", "Add a flag.") + "," + row + "," + test.last + `]}`
			}

			w := x.post([]byte(request(test.row)))

			if w.Code != http.StatusOK || len(x.generations) != 1 {
				t.Fatalf("status %d, %d generations", w.Code, len(x.generations))
			}
			if !sameJSON(t, x.generations[0], request(test.want)) {
				t.Errorf("engine got\n%s\nwant\n%s", x.generations[0], request(test.want))
			}
		})
	}
}

// The second request holds the first reply with its note. The store finds its saved reply in it, so one path continues.
func TestSessionFollowsAReplyWithANote(t *testing.T) {
	dir := t.TempDir()
	x := switchedRoute(t, ChatCompletions{FormChecks: true, EvidenceChain: true,
		Sessions: session.NewStore(session.Options{DataDir: dir})}, answerEngine(t, true))
	first := agentRequest(toolStep("call_1", "edit", "path", "a.py", "Edit applied successfully."))
	first["stream"] = true

	reply := readClient(t, x.post(marshal(t, first)).Body.String(), true)
	if reply.text() != "Done.\n\n"+noteOfChange {
		t.Fatalf("the first reply is %+v, want a note", reply.message)
	}
	second := agentRequest(toolStep("call_1", "edit", "path", "a.py", "Edit applied successfully."), []any{
		map[string]any{"role": "assistant", "content": reply.text()}, map[string]any{"role": "user", "content": "Thanks."}})
	second["stream"] = true
	x.post(marshal(t, second))

	stored, err := filepath.Glob(filepath.Join(dir, "sessions", "*", "messages"))
	if err != nil || len(stored) != 1 {
		t.Fatalf("%d sessions, want 1 (%v)", len(stored), err)
	}
	var rows []string
	for _, message := range storedMessages(t, stored[0]) {
		rows = append(rows, message.Role+" "+textOf(message.Content))
	}
	want := []string{"system help", "user hello", "assistant ", "tool Edit applied successfully.", "assistant Done.", "user Thanks.", "assistant Done."}
	if strings.Join(rows, "|") != strings.Join(want, "|") {
		t.Errorf("the session holds %q, want %q", rows, want)
	}
}

func TestSwitchOffKeepsTheBytesOfANote(t *testing.T) {
	for _, test := range []struct {
		name           string
		checks, stream bool
	}{{"plain", false, false}, {"plain stream", false, true}, {"checked", true, false}, {"checked stream", true, true}} {
		t.Run(test.name, func(t *testing.T) {
			request := agentRequest([]any{map[string]any{"role": "assistant", "content": "Hello.\n\n" + noteOfChange}},
				toolStep("call_1", "edit", "path", "a.py", "Edit applied successfully."))
			request["stream"] = test.stream
			if test.stream {
				request["stream_options"] = map[string]bool{"include_usage": true} // The checked path adds this option.
			}
			body := marshal(t, request)
			answer := "Ready."
			wire := engineWire(t, openai.AssistantReply{Role: "assistant", Content: &answer}, "stop", openai.Usage{CompletionTokens: 5}, test.stream)
			x := switchedRoute(t, ChatCompletions{FormChecks: test.checks}, func(int, *http.Request) (*http.Response, error) {
				return wireResponse(http.StatusOK, wire), nil
			})

			w := x.post(body)

			if len(x.generations) != 1 || !bytes.Equal(x.generations[0], body) {
				t.Errorf("engine got\n%s\nwant\n%s", x.generations, body)
			}
			// The checked path writes each stream again with its own frames, so there only the text is equal.
			sameBytes := w.Body.String() == wire || test.checks && test.stream
			if got := readClient(t, w.Body.String(), test.stream); got.text() != answer || !sameBytes {
				t.Errorf("client got\n%s\nwant\n%s", w.Body.String(), wire)
			}
		})
	}
}

func TestNoteLogHoldsOnlyNumbers(t *testing.T) {
	x := switchedRoute(t, ChatCompletions{FormChecks: true, EvidenceChain: true}, answerEngine(t, false))

	x.post(marshal(t, agentRequest(toolStep("call_1", "edit", "path", "private-name.py", "Edit applied successfully."),
		toolStep("call_2", "shell", "command", "pytest private-folder", "ValueError: private-result\n\nExit code: 1"))))

	if want := `"stage":"completion_note","outcome":"added","changed_files":1,"checks_after_change":1}`; !strings.Contains(x.log.String(), want) {
		t.Errorf("the log does not hold %s:\n%s", want, x.log.String())
	}
	if strings.Contains(x.log.String(), "private-") {
		t.Errorf("the log holds a private text:\n%s", x.log.String())
	}
}
