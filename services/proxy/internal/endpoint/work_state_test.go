package endpoint

import (
	"bytes"
	"encoding/json"
	"log/slog"
	"net/http"
	"path/filepath"
	"reflect"
	"regexp"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/logsafe"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

// These words, or words with the same meaning, would say that the work or a test has a good result.
// "finished" is not in the list: the request for a test has "before you report this work as finished".
var forbiddenWords = regexp.MustCompile(`(?i)\b(?:pass(?:ed|es)?|verified|verifies|complete[ds]?|correct|succe\w+|successful(?:ly)?|done|works|working|fixed|solved|green|ok)\b`)

const testSentence = "Before you report this work as finished, run a test of the current request with your tools: a test of the project or, if there is none, a command with assert statements that compare the result with the request.\n"

func TestWorkStateText(t *testing.T) {
	twelve := strings.Fields("a.py b.py c.py d.py e.py f.py g.py h.py i.py j.py k.py l.py")
	for _, test := range []struct {
		name  string
		facts verifier.WorkFacts
		want  string
	}{
		{"a change with no test", verifier.WorkFacts{ChangedFiles: []string{"b.py", "a.py"}},
			"- Changed files: b.py, a.py\n- Test command after the last change: none recognized\n" + testSentence},
		{"more than ten files", verifier.WorkFacts{ChangedFiles: twelve},
			"- Changed files: a.py, b.py, c.py, d.py, e.py, f.py, g.py, h.py, i.py, j.py and 2 more\n" +
				"- Test command after the last change: none recognized\n" + testSentence},
		{"a test with an error", verifier.WorkFacts{ChangedFiles: []string{"a.py"}, ShellCommands: 1, Tests: 1,
			LastTest: &verifier.TestRun{ExitLine: "Exit code: 1", ErrorLine: "E   assert 3 == 4", Collected: true}},
			"- Changed files: a.py\n- Test command after the last change: recognized\n- Last test command: Exit code: 1\n" +
				"- First error line of that test: E   assert 3 == 4\n"},
		{"a test with no exit line", verifier.WorkFacts{ChangedFiles: []string{"a.py"}, ShellCommands: 1, Tests: 1,
			LastTest: &verifier.TestRun{Collected: true}},
			"- Changed files: a.py\n- Test command after the last change: recognized\n- Last test command: the client gave no exit line\n"},
		{"a hidden status", verifier.WorkFacts{ChangedFiles: []string{"a.py"}, ShellCommands: 1, Tests: 1,
			LastTest: &verifier.TestRun{ExitLine: "Exit code: 1", StatusHidden: true, Collected: true}},
			"- Changed files: a.py\n- Test command after the last change: recognized\n" +
				"- Last test command: the exit status is hidden by a later command\n"},
		{"a test that collected no test", verifier.WorkFacts{ChangedFiles: []string{"a.py"}, ShellCommands: 1, Tests: 1, EmptyTests: 1,
			LastTest: &verifier.TestRun{ExitLine: "Exit code: 5"}},
			"- Changed files: a.py\n- Test command after the last change: recognized\n- Last test command: Exit code: 5\n" +
				"- That test command collected no test.\n" + testSentence},
		{"three shell commands and no test", verifier.WorkFacts{ChangedFiles: []string{"a.py"}, ShellCommands: 3},
			"- Changed files: a.py\n- Test command after the last change: none recognized\n"},
	} {
		t.Run(test.name, func(t *testing.T) {
			got := workStateText(test.facts) + testRequest(test.facts)

			if want := "Work state of this turn (facts from the messages):\n" + test.want; got != want {
				t.Errorf("got\n%s\nwant\n%s", got, want)
			}
			if word := forbiddenWords.FindString(got); word != "" {
				t.Errorf("the block says %q", word)
			}
		})
	}
}

// toolStep is one assistant tool call and its result.
func toolStep(id, tool, argument, value, result string) []any {
	arguments, _ := json.Marshal(map[string]string{argument: value})
	return []any{
		map[string]any{"role": "assistant", "content": nil, "tool_calls": []any{map[string]any{
			"id": id, "type": "function", "function": map[string]any{"name": tool, "arguments": string(arguments)},
		}}},
		map[string]any{"role": "tool", "tool_call_id": id, "content": result},
	}
}

const changedBlock = "\n\nWork state of this turn (facts from the messages):\n- Changed files: a.py\n" +
	"- Test command after the last change: none recognized\n" + testSentence

// With the switch off, the engine and the client get equal bytes. With the switch on, only the last message changes.
func TestWorkStateSwitch(t *testing.T) {
	const applied = "Edit applied successfully."
	const whole = `{"choices":[{"message":{"role":"assistant","content":"done"}}],"engine_extension":1.00}`
	const streamed = `data: {"choices":[{"delta":{"content":"done"}}],"engine_extension":1.00}` + "\n\ndata: [DONE]\n\n"
	for _, test := range []struct {
		name          string
		on, stream    bool
		reply, result string // The reply of the engine, and the last message that the engine must get.
	}{
		{"off", false, false, whole, applied},
		{"off stream", false, true, streamed, applied},
		{"on", true, false, whole, applied + changedBlock},
		{"on stream", true, true, streamed, applied + changedBlock},
	} {
		t.Run(test.name, func(t *testing.T) {
			request := func(result string) []byte {
				body := agentRequest(toolStep("call_1", "edit", "path", "a.py", result))
				body["stream"] = test.stream
				return marshal(t, body)
			}
			engine, chats := startEngine(t, http.StatusOK, test.reply)
			server := newChatServer(t, ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.DiscardHandler),
				Masking: true, ContextTokens: 32768, EvidenceChain: test.on,
			})

			resp, got := postChat(t, server, "Bearer client", request(applied))

			if resp.StatusCode != http.StatusOK || got != test.reply {
				t.Errorf("client received %s %q", resp.Status, got)
			}
			if sent, want := <-chats, request(test.result); !bytes.Equal(sent, want) {
				t.Errorf("engine received\n%s\nwant\n%s", sent, want)
			}
		})
	}
}

// The session store keeps the messages of the client, and the second request of a turn holds one block.
func TestWorkStateDoesNotAccumulate(t *testing.T) {
	first := agentRequest(toolStep("call_1", "edit", "path", "a.py", "Edit applied successfully."))
	second := agentRequest(toolStep("call_1", "edit", "path", "a.py", "Edit applied successfully."),
		toolStep("call_2", "shell", "command", "ls", "a.py"))
	engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
	dir := t.TempDir()
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL, Masking: true, ContextTokens: 32768, EvidenceChain: true,
		Sessions: session.NewStore(session.Options{DataDir: dir}),
	})
	var original openai.Request
	if err := json.Unmarshal(marshal(t, second), &original); err != nil {
		t.Fatal(err)
	}

	postChat(t, server, "Bearer client", marshal(t, first))
	postChat(t, server, "Bearer client", marshal(t, second))

	for i := range 2 {
		if sent := <-chats; bytes.Count(sent, []byte("Work state of this turn")) != 1 {
			t.Errorf("request %d does not hold one block:\n%s", i, sent)
		}
	}
	stored := filepath.Join(dir, "sessions", session.Identify("", http.Header{}, original.Messages).String(), "messages")
	if got := storedMessages(t, stored); !reflect.DeepEqual(got, original.Messages) {
		t.Errorf("the session holds %+v, want the messages of the client", got)
	}
}

// The facts come from the messages before masking: the block names the file of a call whose result is masked.
func TestWorkStateReadsTheMessagesBeforeMasking(t *testing.T) {
	body := marshal(t, agentRequest(toolStep("call_1", "edit", "path", "a.py", "Edit applied successfully."),
		readStep("call_2", "big.go", strings.Repeat("old line\n", 2000)),
		readStep("call_3", "b.go", "b\n"), readStep("call_4", "c.go", "c\n"), readStep("call_5", "d.go", "d\n")))
	engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.DiscardHandler),
		Masking: true, ContextTokens: 32768, EvidenceChain: true,
	})

	postChat(t, server, "Bearer client", body)

	sent := <-chats
	if !bytes.Contains(sent, []byte("[result removed: edit of a.py")) || !bytes.Contains(sent, []byte("- Changed files: a.py")) {
		t.Errorf("want a masked edit and a block that names its file:\n%s", sent)
	}
}

func TestRequestsWithNoWorkState(t *testing.T) {
	changed := func(change func(body map[string]any)) []byte {
		body := agentRequest(toolStep("call_1", "edit", "path", "a.py", "Edit applied successfully."))
		change(body)
		return marshal(t, body)
	}
	messages := func(body map[string]any) []any { return body["messages"].([]any) }
	for name, body := range map[string][]byte{
		"a compaction request": changed(func(body map[string]any) {
			body["messages"] = append(messages(body), map[string]any{"role": "user", "content": profiles.Compaction.SummaryPrompts[0] + "."})
		}),
		"a title request": changed(func(body map[string]any) {
			messages(body)[0] = map[string]any{"role": "system", "content": profiles.TitlePrompt}
			delete(body, "tools")
		}),
		"a request at Level 0": []byte(`{"messages":"not a list","tools":[{}]}`),
		"a turn whose only edit failed": changed(func(body map[string]any) {
			messages(body)[3] = map[string]any{"role": "tool", "tool_call_id": "call_1", "content": `{"error":{"message":"missing"}}`}
		}),
		"a new typed message": changed(func(body map[string]any) {
			body["messages"] = append(messages(body), map[string]any{"role": "user", "content": "What did you change?"})
		}),
	} {
		t.Run(name, func(t *testing.T) {
			engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
			server := newChatServer(t, ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.DiscardHandler), Masking: true, ContextTokens: 32768,
				EvidenceChain: true, TitleSystemPrompt: profiles.TitlePrompt, CompactionPrompts: profiles.Compaction.SummaryPrompts,
			})

			postChat(t, server, "Bearer client", body)

			if sent := <-chats; bytes.Contains(sent, []byte("Work state of this turn")) {
				t.Errorf("the engine received a block:\n%s", sent)
			}
		})
	}
}

// The cut reasoning comes first and the block after it. Over the budget, the block goes first, and the cut reasoning stays when it fits.
func TestWorkStateAfterCutReasoningAndOverTheBudget(t *testing.T) {
	limitRow := profiles.Compaction.ClientRows[0] + " (stop reason: length)."
	request := func(added string) []byte {
		body := agentRequest(toolStep("call_1", "edit", "path", "a.py", "Edit applied successfully."))
		body["messages"] = append(body["messages"].([]any),
			map[string]any{"role": "assistant", "content": "", "reasoning_content": "step 1"},
			map[string]any{"role": "user", "content": limitRow + added})
		return marshal(t, body)
	}
	reasoning := "\n\n" + cutReasoningLine + "\nstep 1"
	withBlock, withoutBlock := request(reasoning+changedBlock), request(reasoning)
	for _, test := range []struct {
		name    string
		budget  int
		want    []byte
		outcome string
	}{
		{"the block fits", len(withBlock), withBlock, "outcome=added"},
		{"the block does not fit", len(withBlock) - 1, withoutBlock, "outcome=over_budget"},
		{"the block and the cut reasoning do not fit", len(withoutBlock) - 1, request(""), "outcome=over_budget"},
	} {
		t.Run(test.name, func(t *testing.T) {
			engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
			var log bytes.Buffer
			server := newChatServer(t, ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewTextHandler(&log, nil)),
				Masking: true, ContextTokens: 4096 + test.budget, ReturnCutReasoning: true, EvidenceChain: true,
			})

			postChat(t, server, "Bearer client", request(""))

			if sent := <-chats; !bytes.Equal(sent, test.want) {
				t.Errorf("engine received\n%s\nwant\n%s", sent, test.want)
			}
			if !strings.Contains(log.String(), "stage=work_state "+test.outcome) {
				t.Errorf("the log does not hold %s:\n%s", test.outcome, log.String())
			}
		})
	}
}

// A request that repairs a wrong tool call ends with a message of ATLAS, so it gets no block.
func TestARepairRequestHasNoWorkState(t *testing.T) {
	reply := engineWire(t, repairMessage(cutArgs), "length", openai.Usage{CompletionTokens: 5}, false)
	engine, chats := startEngine(t, http.StatusOK, reply)
	body := agentRequest(toolStep("call_1", "edit", "path", "a.py", "Edit applied successfully."))
	body["tools"] = json.RawMessage(repairTools)
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.DiscardHandler),
		Masking: true, ContextTokens: 32768, FormChecks: true, EvidenceChain: true,
	})

	postChat(t, server, "Bearer client", marshal(t, body))

	if len(chats) != 3 {
		t.Fatalf("the engine received %d requests, want the request and two repairs", len(chats))
	}
	for i, want := range []int{1, 0, 0} {
		if sent := <-chats; bytes.Count(sent, []byte("Work state of this turn")) != want {
			t.Errorf("request %d does not hold %d blocks:\n%s", i, want, sent)
		}
	}
}

func TestWorkStateLogHoldsOnlyNumbers(t *testing.T) {
	body := agentRequest(toolStep("call_1", "edit", "path", "private-name.py", "Edit applied successfully."),
		toolStep("call_2", "shell", "command", "pytest private-folder", "no tests ran\nValueError: private-result"))
	engine, _ := startEngine(t, http.StatusOK, `{"choices":[]}`)
	var log bytes.Buffer
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewTextHandler(logsafe.Writer{W: &log}, nil)),
		Masking: true, ContextTokens: 32768, EvidenceChain: true,
	})

	postChat(t, server, "Bearer client", marshal(t, body))

	want := regexp.MustCompile(`msg="chat request" request_id=\S+ stage=work_state outcome=added changed_files=1 ` +
		`checks_after_change=1 none_collected=1 asked=true added_chars=[1-9]\d+\n`)
	if !want.MatchString(log.String()) {
		t.Errorf("the log does not hold the line of the block:\n%s", log.String())
	}
	if strings.Contains(log.String(), "private-") {
		t.Errorf("the log holds a private text:\n%s", log.String())
	}
}
