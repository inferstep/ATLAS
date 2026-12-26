package endpoint

import (
	"encoding/json"
	"net/http"
	"reflect"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/candidates"
	"github.com/itigges22/atlas-proxy/internal/events"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

// In these tests the client wrote modelTotal to total.py, so the endpoint knows the text of the file.
const (
	editOfMissingText = `{"path":"total.py","oldString":"append(row)","newString":"append(int(row))"}`
	editOfTotal       = `{"path":"total.py","oldString":"append(line)","newString":"append(int(line))"}`
	// "numbers" is in modelTotal more than one time.
	editOfRepeatedText = `{"path":"total.py","oldString":"numbers","newString":"values"}`
)

func call(id, name, arguments string) openai.ToolCall {
	return openai.ToolCall{ID: id, Type: "function", Function: openai.FunctionCall{Name: name, Arguments: arguments}}
}

func replyOf(calls ...openai.ToolCall) openai.AssistantReply {
	return openai.AssistantReply{Role: "assistant", ToolCalls: calls}
}

// sameReply compares the text and the calls. The reasoning of a stream also holds the status lines of ATLAS.
func sameReply(got, want openai.AssistantReply) bool {
	return reflect.DeepEqual(got.Content, want.Content) && reflect.DeepEqual(got.ToolCalls, want.ToolCalls)
}

// applyRoute gives the route with the apply gate on. The model gives the next reply for each request.
func applyRoute(t *testing.T, store *session.Store, stream bool, replies ...openai.AssistantReply) *formExchange {
	t.Helper()
	return repliesRoute(t, ChatCompletions{FormChecks: true, ApplyGate: true, Sessions: store}, stream, replies...)
}

// repliesRoute gives the route with the given switches. The model gives the next reply for each request.
func repliesRoute(t *testing.T, h ChatCompletions, stream bool, replies ...openai.AssistantReply) *formExchange {
	t.Helper()
	return switchedRoute(t, h, func(n int, _ *http.Request) (*http.Response, error) {
		if n > len(replies) {
			t.Fatalf("the model got request %d, want at most %d", n, len(replies))
		}
		return wireResponse(200, engineWire(t, replies[n-1], "tool_calls", openai.Usage{PromptTokens: 9, CompletionTokens: 4}, stream)), nil
	})
}

func TestApplyGateGivesTheClientTheRepairedEdit(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		dataDir := t.TempDir()
		check := call("call_1", "shell", `{"command":"python3 total.py"}`)
		first := replyOf(call("call_0", "edit", editOfMissingText), check)
		second := replyOf(call("new_0", "edit", editOfTotal), call("new_1", "shell", check.Function.Arguments))
		x := applyRoute(t, session.NewStore(session.Options{DataDir: dataDir}), stream, first, second)

		w := x.post(recordedRequest(t, 4, stream, wroteTotal(modelTotal)...))

		got := readClient(t, w.Body.String(), stream)
		want := []openai.ToolCall{call("call_0", "edit", editOfTotal), check} // With the call identifiers of the first reply.
		if w.Code != 200 || got.finish != "tool_calls" || !reflect.DeepEqual(got.message.ToolCalls, want) {
			t.Errorf("client got %d %s %+v, want %+v", w.Code, got.finish, got.message.ToolCalls, want)
		}
		if len(x.generations) != 2 || !strings.Contains(string(x.generations[1]), `Call 1, check apply, field \"/oldString\": the old text is not in the file.`) {
			t.Errorf("%d model requests, want 2, and the second one must tell the call and the cause", len(x.generations))
		}
		if decisions := checkDecisions(savedOpenRequest(t, dataDir), "apply"); !reflect.DeepEqual(decisions, []string{"repair c1", "attempt c2", "pass c2"}) {
			t.Errorf("the session record has the apply decisions %q", decisions)
		}
		for _, private := range []string{"total.py", "append(", "Write total"} {
			if strings.Contains(x.log.String(), private) {
				t.Errorf("the log holds %q", private)
			}
		}
	})
}

// checkDecisions gives the gate decisions and the repair of one check in a session record, each with its candidate.
func checkDecisions(saved session.SavedRequest, check string) []string {
	var decisions []string
	for _, event := range saved.Events {
		if event.Payload["gate"] != check {
			continue
		}
		decision, ok := event.Payload["decision"].(string)
		if !ok {
			decision = "attempt"
		}
		decisions = append(decisions, decision+" "+event.Payload["candidate_id"].(string))
	}
	return decisions
}

func TestApplyGateTellsTheModelTheNumberOfPlaces(t *testing.T) {
	x := applyRoute(t, nil, false, replyOf(call("call_0", "edit", editOfRepeatedText)), replyOf(call("call_0", "edit", editOfTotal)))

	x.post(recordedRequest(t, 4, false, wroteTotal(modelTotal)...))

	if len(x.generations) != 2 || !strings.Contains(string(x.generations[1]), "the old text is in the file 6 times, and the call does not ask to replace all") {
		t.Errorf("%d model requests, want 2, and the second one must tell the number of places", len(x.generations))
	}
}

// The client gets the first reply, and the engine gets one repair request.
func TestApplyGateKeepsTheReplyWhenTheRepairIsNotGood(t *testing.T) {
	text := "Now I change the file."
	run := call("call_1", "shell", `{"command":"python3 total.py"}`)
	first := replyOf(call("call_0", "edit", editOfMissingText), run)
	withText := replyOf(call("call_0", "edit", editOfTotal), run)
	withText.Content = &text
	for name, repaired := range map[string]openai.AssistantReply{
		"the same edit":         first,
		"another path":          replyOf(call("call_0", "edit", strings.Replace(editOfTotal, "total.py", "sum.py", 1)), run),
		"replace all":           replyOf(call("call_0", "edit", strings.Replace(editOfTotal, "}", `,"replaceAll":true}`, 1)), run),
		"no new text":           replyOf(call("call_0", "edit", `{"path":"total.py","oldString":"append(line)"}`), run),
		"empty old text":        replyOf(call("call_0", "edit", `{"path":"total.py","oldString":"","newString":"x"}`), run),
		"another tool":          replyOf(call("call_0", "write", `{"path":"total.py","content":"print(15)"}`), run),
		"another sibling call":  replyOf(call("call_0", "edit", editOfTotal), call("call_1", "shell", `{"command":"rm total.py"}`)),
		"one more call":         replyOf(call("call_0", "edit", editOfTotal), run, run),
		"one call less":         replyOf(call("call_0", "edit", editOfTotal)),
		"visible text":          withText,
		"arguments with no end": replyOf(call("call_0", "edit", strings.TrimSuffix(editOfTotal, "}")), run),
	} {
		t.Run(name, func(t *testing.T) {
			eachWireFormat(t, func(t *testing.T, stream bool) {
				dataDir := t.TempDir()
				x := applyRoute(t, session.NewStore(session.Options{DataDir: dataDir}), stream, first, repaired)

				w := x.post(recordedRequest(t, 4, stream, wroteTotal(modelTotal)...))

				got := readClient(t, w.Body.String(), stream)
				if w.Code != 200 || got.failure != "" || got.finish != "tool_calls" || !sameReply(got.message, first) {
					t.Errorf("client got %d %q %s %+v, want the first reply", w.Code, got.failure, got.finish, got.message)
				}
				if len(x.generations) != 2 {
					t.Errorf("%d model requests, want 2", len(x.generations))
				}
				if decisions := checkDecisions(savedOpenRequest(t, dataDir), "apply"); !reflect.DeepEqual(decisions, []string{"repair c1", "attempt c2", "reject c2"}) {
					t.Errorf("the session record has the apply decisions %q", decisions)
				}
			})
		})
	}
}

func TestApplyGateKeepsTheReplyWhenTheEngineRefusesTheRepair(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		first := replyOf(call("call_0", "edit", editOfMissingText))
		x := switchedRoute(t, ChatCompletions{FormChecks: true, ApplyGate: true}, func(n int, _ *http.Request) (*http.Response, error) {
			if n == 2 {
				return wireResponse(http.StatusServiceUnavailable, `{"error":{"message":"engine detail"}}`), nil
			}
			return wireResponse(200, engineWire(t, first, "tool_calls", openai.Usage{CompletionTokens: 4}, stream)), nil
		})

		w := x.post(recordedRequest(t, 4, stream, wroteTotal(modelTotal)...))

		got := readClient(t, w.Body.String(), stream)
		if w.Code != 200 || got.failure != "" || !sameReply(got.message, first) || len(x.generations) != 2 {
			t.Errorf("client got %d %q %+v after %d model requests, want the first reply after 2", w.Code, got.failure, got.message, len(x.generations))
		}
	})
}

// The first reply has arguments with no end. The form repair closes them, but its edit cannot apply.
func TestApplyGateKeepsTheFormRepairWhenItsOwnRepairFails(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		malformed := replyOf(call("call_0", "edit", strings.TrimSuffix(editOfMissingText, "}")))
		formRepaired := replyOf(call("call_0", "edit", editOfMissingText))
		x := applyRoute(t, nil, stream, malformed, formRepaired, formRepaired)

		w := x.post(recordedRequest(t, 4, stream, wroteTotal(modelTotal)...))

		got := readClient(t, w.Body.String(), stream)
		if w.Code != 200 || got.failure != "" || !sameReply(got.message, formRepaired) || len(x.generations) != 3 {
			t.Errorf("client got %d %q %+v after %d model requests, want the reply of the form repair after 3",
				w.Code, got.failure, got.message, len(x.generations))
		}
	})
}

// Two form repairs use the limit, so the edit gets no repair.
func TestApplyGateStartsNoRepairAfterTwoFormRepairs(t *testing.T) {
	malformed := replyOf(call("call_0", "edit", strings.TrimSuffix(editOfMissingText, "}")))
	formRepaired := replyOf(call("call_0", "edit", editOfMissingText))
	x := applyRoute(t, nil, false, malformed, malformed, formRepaired)

	w := x.post(recordedRequest(t, 4, false, wroteTotal(modelTotal)...))

	got := readClient(t, w.Body.String(), false)
	if w.Code != 200 || !sameReply(got.message, formRepaired) || len(x.generations) != 3 {
		t.Errorf("client got %d %+v after %d model requests, want the reply of the second form repair after 3", w.Code, got.message, len(x.generations))
	}
}

func TestApplyGateStartsNoRepairWithNoTokensLeft(t *testing.T) {
	first := replyOf(call("call_0", "edit", editOfMissingText))
	x := applyRoute(t, nil, false, first)
	var request map[string]any
	if err := json.Unmarshal(recordedRequest(t, 4, false, wroteTotal(modelTotal)...), &request); err != nil {
		t.Fatal(err)
	}
	request["max_completion_tokens"] = 4 // The first reply uses 4 tokens.

	w := x.post(wireJSON(t, request))

	got := readClient(t, w.Body.String(), false)
	if w.Code != 200 || !sameReply(got.message, first) || len(x.generations) != 1 {
		t.Errorf("client got %d %+v after %d model requests, want the first reply after 1", w.Code, got.message, len(x.generations))
	}
}

// Each row is a reply or a client for which the gate asks for no repair. The messages show the text of total.py.
func TestApplyGateStartsNoRepair(t *testing.T) {
	missing := call("call_0", "edit", editOfMissingText)
	off := ChatCompletions{FormChecks: true}
	on := ChatCompletions{FormChecks: true, ApplyGate: true}
	for _, tc := range []struct {
		name      string
		switches  ChatCompletions
		userAgent string
		reply     openai.AssistantReply
	}{
		{"the switch is off", off, recordedUserAgent, replyOf(missing)},
		{"the form check is off", ChatCompletions{LoopChecks: true, ApplyGate: true}, recordedUserAgent, replyOf(missing)},
		{"another client", on, "curl/8.5.0", replyOf(missing)},
		{"the edit applies", on, recordedUserAgent, replyOf(call("call_0", "edit", editOfTotal))},
		{"the text of the file is not known", on, recordedUserAgent,
			replyOf(call("call_0", "edit", strings.Replace(editOfMissingText, "total.py", "other.py", 1)))},
		{"a command before the edit can change the file", on, recordedUserAgent,
			replyOf(call("call_0", "shell", `{"command":"python3 fix.py > total.py"}`), missing)},
		{"the first edit makes the text of the second edit", on, recordedUserAgent, replyOf(
			call("call_0", "edit", strings.Replace(editOfTotal, "append(int(line))", "append(row)", 1)), missing)},
	} {
		t.Run(tc.name, func(t *testing.T) {
			eachWireFormat(t, func(t *testing.T, stream bool) {
				x := switchedRoute(t, tc.switches, func(int, *http.Request) (*http.Response, error) {
					return wireResponse(200, engineWire(t, tc.reply, "tool_calls", openai.Usage{CompletionTokens: 4}, stream)), nil
				})

				w := x.postFrom(tc.userAgent, recordedRequest(t, 4, stream, wroteTotal(modelTotal)...))

				got := readClient(t, w.Body.String(), stream)
				if w.Code != 200 || !sameReply(got.message, tc.reply) || len(x.generations) != 1 {
					t.Errorf("client got %d %+v after %d model requests, want the reply of the model after 1", w.Code, got.message, len(x.generations))
				}
			})
		})
	}
}

func TestApplyGateKeepsTheReplyAfterAnInternalError(t *testing.T) {
	startWalk = func([]openai.Message, verifier.Tools) *candidates.Walk { panic("forced") }
	defer func() { startWalk = candidates.NewChainWalk }()
	first := replyOf(call("call_0", "edit", editOfMissingText))
	x := applyRoute(t, nil, false, first)

	w := x.post(recordedRequest(t, 4, false, wroteTotal(modelTotal)...))

	got := readClient(t, w.Body.String(), false)
	if w.Code != 200 || got.failure != "" || !sameReply(got.message, first) || len(x.generations) != 1 {
		t.Errorf("client got %d %q %+v after %d model requests, want the first reply after 1", w.Code, got.failure, got.message, len(x.generations))
	}
	if !strings.Contains(x.log.String(), `"msg":"apply check failed"`) || !strings.Contains(x.log.String(), `"outcome":"complete"`) {
		t.Errorf("the log has no line of the internal error, or the request is not complete:\n%s", x.log.String())
	}
}

// The repair request cannot be counted. The client gets the reply from before the gate,
// and the request stays at Level 1: there is no level_down in the log, on /events or in the record.
func TestApplyGateStaysAtLevel1WhenTheRepairCannotBeCounted(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		dataDir := t.TempDir()
		first := replyOf(call("call_0", "edit", editOfMissingText))
		engine := &recordingEngine{
			replies:        []string{engineWire(t, first, "tool_calls", openai.Usage{CompletionTokens: 4}, stream)},
			countFailsFrom: 3,
		} // The first request counts its tokens one time with two counting requests, so the count of the repair request fails.
		x := recordingRoute(ChatCompletions{FormChecks: true, ApplyGate: true, Masking: true, ContextTokens: 1 << 20,
			Sessions: session.NewStore(session.Options{DataDir: dataDir})}, engine)
		sub := events.Default.Subscribe()
		defer events.Default.Unsubscribe(sub)

		w := x.post(recordedRequest(t, 4, stream, wroteTotal(modelTotal)...))

		got := readClient(t, w.Body.String(), stream)
		if w.Code != 200 || got.failure != "" || !sameReply(got.message, first) {
			t.Errorf("client got %d %q %+v, want the first reply", w.Code, got.failure, got.message)
		}
		if len(engine.chats) != 1 {
			t.Errorf("the engine got %d chat requests, want 1", len(engine.chats))
		}
		all := drainEvents(t, sub)
		if downs := stageEvents(all, "level", "level_down"); len(downs) != 0 || strings.Contains(x.log.String(), `"msg":"level_down"`) {
			t.Errorf("level_down events = %d, and the log holds level_down %t, want none:\n%s",
				len(downs), strings.Contains(x.log.String(), `"msg":"level_down"`), x.log.String())
		}
		saved := savedOpenRequest(t, dataDir)
		if downs, masks := stageEvents(saved.Events, "level", "level_down"), stageEvents(saved.Events, "mask", "count_failed"); len(downs) != 0 || len(masks) != 1 {
			t.Errorf("the saved record has %d level_down and %d mask count_failed, want 0 and 1", len(downs), len(masks))
		}
		if decisions := checkDecisions(saved, "apply"); !reflect.DeepEqual(decisions, []string{"repair c1"}) {
			t.Errorf("the session record has the apply decisions %q, want [repair c1]", decisions)
		}
	})
}
