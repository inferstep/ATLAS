package endpoint

import (
	"bytes"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"slices"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/compiler"
	"github.com/itigges22/atlas-proxy/internal/ledger"
	"github.com/itigges22/atlas-proxy/internal/logsafe"
)

// oldTotal is an old command. It has no word of the query, so the rank alone does not choose it.
var oldTotal = toolStep("call_total", "shell", "command", "./show", "def cart_total(): pass")

// writesAgain gives a session with the old steps, and newRequest at its end.
// The newest model message has the text, and its call reads a file with the result.
func writesAgain(text, result string, oldSteps ...[]any) map[string]any {
	steps := append(oldSteps, sixSteps(bigResult)...)
	newest := toolStep("call_6", "read", "path", "f.go", result)
	newest[0].(map[string]any)["content"] = text
	steps[len(steps)-1] = newest
	return agentRequest(append(steps, newRequest)...)
}

// recallHandler has the three switches on.
func recallHandler(engine *recallEngine, log io.Writer) ChatCompletions {
	return ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewTextHandler(log, nil)),
		Masking: true, ContextTokens: 32768, CompiledPrompt: true, SessionRank: true, SessionRecall: true,
	}
}

// recallEngine counts each byte as one token. It keeps the newest chat request and the number of token counts.
type recallEngine struct {
	*httptest.Server
	chat   []byte
	counts int
	failed int // The token count that fails. With zero, no count fails.
}

func startRecallEngine(t *testing.T) *recallEngine {
	engine := &recallEngine{}
	engine.Server = httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case chatPath:
			engine.chat, _ = io.ReadAll(r.Body)
			_, _ = io.WriteString(w, `{"choices":[]}`)
		case "/apply-template":
			engine.counts++
			if engine.counts == engine.failed {
				w.WriteHeader(http.StatusInternalServerError)
				return
			}
			countTokensByByte(w, r)
		default:
			countTokensByByte(w, r)
		}
	}))
	t.Cleanup(engine.Close)
	return engine
}

// sentBy gives the request that the engine gets from the handler, and the number of token counts before it.
func (e *recallEngine) sentBy(t *testing.T, handler ChatCompletions, request map[string]any) (chat []byte, counts int) {
	t.Helper()
	e.chat, e.counts = nil, 0
	resp, _ := postChatFrom(t, newChatServer(t, handler), "Bearer client", recordedUserAgent, marshal(t, request))
	if resp.StatusCode != http.StatusOK || e.chat == nil {
		t.Fatalf("status %d and the request %q, want 200 and a request", resp.StatusCode, e.chat)
	}
	return e.chat, e.counts
}

func TestTheRecallBringsBackARegionWithTheName(t *testing.T) {
	// The three old regions with the word hello fill the packet. The recalled region then takes the place of one of them.
	hello := func(id string) []any {
		return toolStep(id, "shell", "command", "echo hello "+id, strings.Repeat("z", 1800))
	}
	request := writesAgain("Now I change cart_total.", "1: f", oldTotal, hello("a"), hello("b"), hello("c"))
	engine := startRecallEngine(t)
	for _, contextTokens := range []int{32768, 13000} {
		t.Run(fmt.Sprintf("a slot of %d tokens", contextTokens), func(t *testing.T) {
			handler := recallHandler(engine, io.Discard)
			handler.ContextTokens = contextTokens
			on, _ := engine.sentBy(t, handler, request)
			again, _ := engine.sentBy(t, handler, request)
			handler.SessionRecall = false
			off, _ := engine.sentBy(t, handler, request)

			_, packet := messagesOf(t, on)
			_, packetOff := messagesOf(t, off)
			if !strings.Contains(packet, "shell \n./show\n\ndef cart_total(): pass\n") || strings.Contains(packetOff, "cart_total") {
				t.Errorf("only the packet with the switch on must have the old region:\n%s\nwith the switch off:\n%s", packet, packetOff)
			}
			_, section := regionsOf(t, packet)
			_, sectionOff := regionsOf(t, packetOff)
			if strings.Replace(packet, section, "", 1) != strings.Replace(packetOff, sectionOff, "", 1) {
				t.Errorf("the packet lost another part:\n%s\nwith the switch off:\n%s", packet, packetOff)
			}
			alone := marshal(t, map[string]any{"messages": []any{map[string]any{"role": "user", "content": packet}}})
			if len(alone) > packetTokens || len(on) > min(compiledPromptTokens, contextTokens-4096) {
				t.Errorf("the packet has %d tokens and the request has %d", len(alone), len(on))
			}
			if !bytes.Equal(on, again) {
				t.Errorf("the same request gave\n%s\nand before\n%s", again, on)
			}
		})
	}
}

// In each case the request to the engine is the same as with SessionRecall off, and there is no more token count.
func TestTheRecallKeepsTheRequestWithNoMissingName(t *testing.T) {
	const text = "Now I change cart_total."
	again := writesAgain(text, "1: f", oldTotal)
	kept := toolStep("call_kept", "shell", "command", "./list", "cart_total")
	keptMessage := writesAgain(text, "1: f", oldTotal)
	messages := keptMessage["messages"].([]any)
	// Now the older messages of the kept part have the result with the name, in the place of the call before the newest one.
	keptMessage["messages"] = append(append(messages[:len(messages)-5:len(messages)-5], kept...), messages[len(messages)-3:]...)
	chosenRegion := writesAgain(text, "1: f", toolStep("call_total", "shell", "command", "echo hello", "def cart_total(): pass"))

	for _, tc := range []struct {
		name                        string
		compiledPrompt, sessionRank bool
		request                     map[string]any
	}{
		{"CompiledPrompt is off", false, true, again},
		{"SessionRank is off", true, false, again},
		{"the newest result has the name", true, true, writesAgain(text, "1: cart_total", oldTotal)},
		{"an older kept message has the name", true, true, keptMessage},
		{"a chosen region has the name", true, true, chosenRegion},
		{"no old region has the name", true, true, writesAgain("Now I change new_total.", "1: f", oldTotal)},
	} {
		t.Run(tc.name, func(t *testing.T) {
			engine := startRecallEngine(t)
			handler := recallHandler(engine, io.Discard)
			handler.CompiledPrompt, handler.SessionRank = tc.compiledPrompt, tc.sessionRank
			on, countsOn := engine.sentBy(t, handler, tc.request)
			handler.SessionRecall = false
			off, countsOff := engine.sentBy(t, handler, tc.request)

			if !bytes.Equal(on, off) || countsOn != countsOff {
				t.Errorf("with the switch on, the engine made %d counts and received\n%s\nwant %d counts and\n%s", countsOn, on, countsOff, off)
			}
		})
	}
}

func TestARecalledRegionThatDoesNotFitStaysOut(t *testing.T) {
	large := toolStep("call_total", "shell", "command", "./show", "cart_total "+strings.Repeat("x", packetTokens))
	request := writesAgain("Now I change cart_total.", "1: f", large, toolStep("call_hello", "shell", "command", "echo hello", "first"))
	engine := startRecallEngine(t)
	var log bytes.Buffer
	handler := recallHandler(engine, &log)
	on, _ := engine.sentBy(t, handler, request)
	handler.SessionRecall = false
	off, _ := engine.sentBy(t, handler, request)

	if _, packet := messagesOf(t, on); !strings.Contains(packet, "echo hello\n\nfirst\n") || !bytes.Equal(on, off) {
		t.Errorf("want the first choice of the regions:\n%s\nwith the switch off:\n%s", on, off)
	}
	if !strings.Contains(log.String(), "names_missing=1 regions_recalled=0\n") {
		t.Errorf("the log does not have the counts:\n%s", log.String())
	}
}

func TestAFailedCountOfTheRecallKeepsTheFirstChoice(t *testing.T) {
	request := writesAgain("Now I change cart_total.", "1: f", oldTotal, toolStep("call_hello", "shell", "command", "echo hello", "first"))
	engine := startRecallEngine(t)
	handler := recallHandler(engine, io.Discard)
	_, allCounts := engine.sentBy(t, handler, request)
	handler.SessionRecall = false
	off, firstCounts := engine.sentBy(t, handler, request)
	handler.SessionRecall = true
	if allCounts != firstCounts+3 { // The packet with one region, the packet with both regions, and the complete request.
		t.Fatalf("the endpoint made %d counts, want %d and 3 more", allCounts, firstCounts)
	}

	for failed := firstCounts + 1; failed <= allCounts; failed++ {
		engine.failed = failed
		if on, _ := engine.sentBy(t, handler, request); !bytes.Equal(on, off) {
			t.Errorf("count %d failed, and the engine received\n%s\nwant\n%s", failed, on, off)
		}
	}
}

func TestTwoNamesOfOneRegionAndTheLog(t *testing.T) {
	private := toolStep("call_total", "shell", "command", "./show", "cart_total old_rate")
	engine := startRecallEngine(t)
	var log bytes.Buffer
	handler := recallHandler(engine, logsafe.Writer{W: &log})

	sent, _ := engine.sentBy(t, handler, writesAgain("Now I change cart_total and old_rate.", "1: f", private))

	if _, packet := messagesOf(t, sent); strings.Count(packet, "cart_total old_rate") != 1 {
		t.Errorf("want the region one time:\n%s", packet)
	}
	if !strings.Contains(log.String(), "names_missing=2 regions_recalled=1\n") {
		t.Errorf("the log does not have the counts:\n%s", log.String())
	}
	for _, private := range []string{"cart_total", "old_rate", "./show"} {
		if strings.Contains(log.String(), private) {
			t.Errorf("the log has the text %q of the session:\n%s", private, log.String())
		}
	}
}

// The request "fix it" names no file. The packet must have the facts of the newest task that changed one.
// SessionScope gives the card, and SessionRecall gives a region of the file.
func TestARequestWithoutANameGetsTheFileOfTheNewestTask(t *testing.T) {
	user := func(text string) []any { return []any{map[string]any{"role": "user", "content": text}} }
	model := func(text string) []any { return []any{map[string]any{"role": "assistant", "content": text}} }
	edit := toolStep("call_edit", "edit", "path", "shop/total.py", "Edited shop/total.py (1 replacement)")
	edit[0].(map[string]any)["tool_calls"].([]any)[0].(map[string]any)["function"].(map[string]any)["arguments"] =
		`{"path":"shop/total.py","oldString":"return 1","newString":"return price * count"}`
	write := toolStep("call_write", "write", "path", "shop/total.py", "Wrote file successfully: shop/total.py")
	write[0].(map[string]any)["tool_calls"].([]any)[0].(map[string]any)["function"].(map[string]any)["arguments"] =
		`{"path":"shop/total.py","content":"return price * count\n"}`

	for name, change := range map[string][]any{"a write": write, "an edit": edit} {
		t.Run(name, func(t *testing.T) {
			steps := [][]any{
				toolStep("call_first", "write", "path", "shop/first.py", "Wrote file successfully: shop/first.py"),
				model("I made the first file."),
				user("Correct the sum in shop/total.py."),
				change,
			}
			steps = append(steps, sixSteps(bigResult)...)
			steps[len(steps)-1] = toolStep("call_6", "shell", "command", "python -m pytest", "1 failed\nExit code: 1")
			steps = append(steps, model("The sum is correct now."), user("fix it"))
			engine := startRecallEngine(t)
			handler := recallHandler(engine, io.Discard)
			handler.SessionScope = true

			sent, _ := engine.sentBy(t, handler, agentRequest(steps...))

			_, packet := messagesOf(t, sent)
			for _, want := range []string{
				"Correct the sum in shop/total.py.\n```\n\nThe work for that message, as the messages of the session show it:\n" +
					"- Files that a tool wrote or edited: \"shop/total.py\"\n",
				"return price * count",
			} {
				if !strings.Contains(packet, want) {
					t.Errorf("the packet does not have:\n%s\nthe packet:\n%s", want, packet)
				}
			}
		})
	}
}

// An ended task has a card with its last reply. That copy is not known text, but each other row of the card is.
func TestTheCardOfTheNewestReplyDoesNotStopTheRecall(t *testing.T) {
	const reply = "I changed cart_total."
	const oldRegion = "shell \n./show\n\ndef cart_total(): pass\n"
	for _, tc := range []struct {
		name     string
		oldSteps [][]any
		recalled bool
	}{
		{"only the reply has the name", [][]any{oldTotal}, true},
		{"a command row of the same card has the name", [][]any{oldTotal, toolStep("call_list", "shell", "command", "./list cart_total", "done")}, false},
	} {
		t.Run(tc.name, func(t *testing.T) {
			steps := append(tc.oldSteps, sixSteps(bigResult)...)
			steps = append(steps,
				[]any{map[string]any{"role": "assistant", "content": reply}},
				[]any{map[string]any{"role": "user", "content": "Now write the notes."}})
			engine := startRecallEngine(t)
			handler := recallHandler(engine, io.Discard)
			handler.SessionScope = true
			on, _ := engine.sentBy(t, handler, agentRequest(steps...))
			handler.SessionRecall = false
			off, _ := engine.sentBy(t, handler, agentRequest(steps...))

			_, packet := messagesOf(t, on)
			if !strings.Contains(packet, "it can be wrong:\n```\n"+reply+"\n```\n") {
				t.Errorf("the card does not have the reply:\n%s", packet)
			}
			if strings.Contains(packet, oldRegion) != tc.recalled {
				t.Errorf("the packet has the old region: %t, want %t:\n%s", !tc.recalled, tc.recalled, packet)
			}
			if bytes.Equal(on, off) == tc.recalled {
				t.Errorf("the switch changed the request: %t, want %t", !tc.recalled, tc.recalled)
			}
		})
	}
}

func TestLinkedFiles(t *testing.T) {
	first, second := ledger.Task{Written: []string{"first.py"}}, ledger.Task{Written: []string{"second.py"}}
	noChange := ledger.Task{OnlyRead: []string{"read.py"}}
	for _, tc := range []struct {
		name, request string
		tasks         []ledger.Task
		want          []string
	}{
		{"the newest task that changed a file", "fix it", []ledger.Task{first, second, noChange, noChange}, []string{"second.py"}},
		{"the current task changed a file", "fix it", []ledger.Task{first, second}, nil},
		{"the request names a file", "fix first.py", []ledger.Task{first, second, noChange}, nil},
		{"no earlier change", "fix it", []ledger.Task{noChange, noChange}, nil},
	} {
		packet := compiler.Packet{Ledger: ledger.Ledger{Tasks: tc.tasks, UserMessages: []ledger.UserMessage{{Text: tc.request}}}}
		if got := linkedFiles(packet); !slices.Equal(got, tc.want) {
			t.Errorf("%s: got %q, want %q", tc.name, got, tc.want)
		}
	}
}
