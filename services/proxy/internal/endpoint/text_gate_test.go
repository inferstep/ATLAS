package endpoint

import (
	"context"
	"encoding/json"
	"net/http"
	"reflect"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/gates"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

// The first two messages of the recorded request are the system message and the task of the user. The third and the
// fourth message are a tool call and its result. So a request with two messages has no tool run, and one with four has one.
const (
	announcement  = "I'll look into the contact form."
	deferral      = "The two files disagree. I will now check total.py."
	contentToCome = "I found the cause. I will now provide the exact line."
	fullAnswer    = "The form posts to /contact, and app.py stores each message."
)

func textReply(text string) openai.AssistantReply {
	return openai.AssistantReply{Role: "assistant", Content: &text}
}

// textRoute gives the route with the given switches. The model gives the next reply for each request.
func textRoute(t *testing.T, h ChatCompletions, stream bool, replies ...openai.AssistantReply) *formExchange {
	t.Helper()
	return switchedRoute(t, h, func(n int, _ *http.Request) (*http.Response, error) {
		if n > len(replies) {
			t.Fatalf("the model got request %d, want at most %d", n, len(replies))
		}
		finish := "stop"
		if len(replies[n-1].ToolCalls) > 0 {
			finish = "tool_calls"
		}
		return wireResponse(200, engineWire(t, replies[n-1], finish, openai.Usage{PromptTokens: 9, CompletionTokens: 4}, stream)), nil
	})
}

func TestTextGateGivesTheClientTheToolCallOfTheRepair(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		dataDir := t.TempDir()
		read := replyOf(call("call_0", "read", `{"path":"total.py"}`))
		x := textRoute(t, ChatCompletions{FormChecks: true, TextGates: true, Sessions: session.NewStore(session.Options{DataDir: dataDir})},
			stream, textReply(announcement), read)

		w := x.post(recordedRequest(t, 2, stream))

		got := readClient(t, w.Body.String(), stream)
		if w.Code != 200 || got.finish != "tool_calls" || !sameReply(got.message, read) {
			t.Errorf("client got %d %s %+v, want the tool call", w.Code, got.finish, got.message)
		}
		if len(x.generations) != 2 {
			t.Fatalf("%d model requests, want 2", len(x.generations))
		}
		for _, want := range []string{"promises work and then stops", "make the tool call now", "give the complete answer",
			"already a complete answer, send it again", announcement} {
			if !strings.Contains(string(x.generations[1]), want) {
				t.Errorf("the repair request does not have %q", want)
			}
		}
		if decisions := checkDecisions(savedOpenRequest(t, dataDir), "text"); !reflect.DeepEqual(decisions, []string{"repair c1", "attempt c2", "pass c2"}) {
			t.Errorf("the session record has the text decisions %q", decisions)
		}
		if log := x.log.String(); !strings.Contains(log, `"check":"announced_tool"`) || strings.Contains(log, "contact form") {
			t.Errorf("the log must have the name of the check and no text of the reply:\n%s", log)
		}
	})
}

func TestTextGateGivesTheClientTheCompleteAnswerOfTheRepair(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		x := textRoute(t, ChatCompletions{FormChecks: true, TextGates: true}, stream, textReply(deferral), textReply(fullAnswer))

		w := x.post(recordedRequest(t, 4, stream))

		got := readClient(t, w.Body.String(), stream)
		if w.Code != 200 || got.finish != "stop" || !sameReply(got.message, textReply(fullAnswer)) || len(x.generations) != 2 {
			t.Errorf("client got %d %s %+v after %d model requests, want the complete answer after 2", w.Code, got.finish, got.message, len(x.generations))
		}
	})
}

// Each row is a rule with and without a tool run, or a reply that no rule matches.
func TestTextGateAsksAgainOnlyForAnUnfinishedReply(t *testing.T) {
	const noToolRan, toolRan = 2, 4 // The number of messages in the request.
	for _, tc := range []struct {
		name     string
		messages int
		text     string
		requests int
	}{
		{"announced tool, no tool ran", noToolRan, announcement, 2},
		{"announced tool, a tool ran", toolRan, announcement + "\n\n" + fullAnswer, 1},
		{"deferred reply, no tool ran", noToolRan, "The two files disagree. Please wait.", 1},
		{"deferred reply, a tool ran", toolRan, "The two files disagree. Please wait.", 2},
		{"promised content, no tool ran", noToolRan, contentToCome, 2},
		{"promised content, a tool ran", toolRan, contentToCome, 2},
		{"inability", toolRan, "Please wait. I could not determine the cause.", 1},
		{"answer", toolRan, fullAnswer, 1},
	} {
		t.Run(tc.name, func(t *testing.T) {
			x := textRoute(t, ChatCompletions{FormChecks: true, TextGates: true}, false, textReply(tc.text), textReply(fullAnswer))

			x.post(recordedRequest(t, tc.messages, false))

			if len(x.generations) != tc.requests {
				t.Errorf("%d model requests, want %d", len(x.generations), tc.requests)
			}
		})
	}
}

// A row that the client writes itself starts no new task, so the tool result before it still counts.
func TestTextGateCountsNoClientRowAsAMessageOfTheUser(t *testing.T) {
	for name, tc := range map[string]struct {
		lastRow  string
		requests int // The deferred-reply rule needs a tool run.
	}{
		"client row": {profiles.Compaction.ClientRows[0], 2},
		"typed row":  {"Now explain the result.", 1},
	} {
		t.Run(name, func(t *testing.T) {
			store := session.NewStore(session.Options{Disabled: true, Compaction: profiles.Compaction})
			x := textRoute(t, ChatCompletions{FormChecks: true, TextGates: true, Sessions: store}, false,
				textReply("The two files disagree. Please wait."), textReply(fullAnswer))

			x.post(recordedRequest(t, 4, false,
				map[string]any{"role": "assistant", "content": "The total is 15."},
				map[string]any{"role": "user", "content": tc.lastRow}))

			if len(x.generations) != tc.requests {
				t.Errorf("%d model requests, want %d", len(x.generations), tc.requests)
			}
		})
	}
}

// The client gets the first reply, and the engine gets one repair request.
func TestTextGateKeepsTheReplyWhenTheRepairIsNotGood(t *testing.T) {
	for name, repaired := range map[string]struct {
		reply  openai.AssistantReply
		finish string
	}{
		"the same promise":        {textReply(announcement), "stop"},
		"another promise":         {textReply(contentToCome), "stop"},
		"no text":                 {textReply(""), "stop"},
		"a tool that nobody has":  {replyOf(call("call_0", "launch", `{}`)), "tool_calls"},
		"an answer that is cut":   {textReply(fullAnswer), "length"},
		"a tool call with no end": {replyOf(call("call_0", "read", `{"path":"tot`)), "length"},
	} {
		t.Run(name, func(t *testing.T) {
			eachWireFormat(t, func(t *testing.T, stream bool) {
				dataDir := t.TempDir()
				h := ChatCompletions{FormChecks: true, TextGates: true, Sessions: session.NewStore(session.Options{DataDir: dataDir})}
				replies := []string{
					engineWire(t, textReply(announcement), "stop", openai.Usage{CompletionTokens: 4}, stream),
					engineWire(t, repaired.reply, repaired.finish, openai.Usage{CompletionTokens: 4}, stream),
				}
				x := switchedRoute(t, h, func(n int, _ *http.Request) (*http.Response, error) {
					return wireResponse(200, replies[n-1]), nil
				})

				w := x.post(recordedRequest(t, 2, stream))

				got := readClient(t, w.Body.String(), stream)
				if w.Code != 200 || got.finish != "stop" || !sameReply(got.message, textReply(announcement)) || len(x.generations) != 2 {
					t.Errorf("client got %d %q %s %+v after %d model requests, want the first reply after 2",
						w.Code, got.failure, got.finish, got.message, len(x.generations))
				}
				saved := session.SavedRequest{Events: savedTurns(t, dataDir)[0].Events}
				if decisions := checkDecisions(saved, "text"); !reflect.DeepEqual(decisions, []string{"repair c1", "attempt c2", "reject c2"}) {
					t.Errorf("the session record has the text decisions %q", decisions)
				}
			})
		})
	}
}

func TestTextGateKeepsTheReplyWhenTheEngineRefusesTheRepair(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		x := switchedRoute(t, ChatCompletions{FormChecks: true, TextGates: true}, func(n int, _ *http.Request) (*http.Response, error) {
			if n == 2 {
				return wireResponse(http.StatusServiceUnavailable, `{"error":{"message":"engine detail"}}`), nil
			}
			return wireResponse(200, engineWire(t, textReply(announcement), "stop", openai.Usage{CompletionTokens: 4}, stream)), nil
		})

		w := x.post(recordedRequest(t, 2, stream))

		got := readClient(t, w.Body.String(), stream)
		if w.Code != 200 || got.failure != "" || !sameReply(got.message, textReply(announcement)) || len(x.generations) != 2 {
			t.Errorf("client got %d %q %+v after %d model requests, want the first reply after 2", w.Code, got.failure, got.message, len(x.generations))
		}
	})
}

func TestTextGateStartsNoRepairWithNoTokensLeft(t *testing.T) {
	x := textRoute(t, ChatCompletions{FormChecks: true, TextGates: true}, false, textReply(announcement))
	var request map[string]any
	if err := json.Unmarshal(recordedRequest(t, 2, false), &request); err != nil {
		t.Fatal(err)
	}
	request["max_completion_tokens"] = 4 // The first reply uses 4 tokens.

	w := x.post(wireJSON(t, request))

	got := readClient(t, w.Body.String(), false)
	if w.Code != 200 || !sameReply(got.message, textReply(announcement)) || len(x.generations) != 1 {
		t.Errorf("client got %d %+v after %d model requests, want the first reply after 1", w.Code, got.message, len(x.generations))
	}
}

// Two form repairs of an empty reply use the limit, so the announcement gets no repair.
func TestTextGateStartsNoRepairAfterTwoFormRepairs(t *testing.T) {
	x := textRoute(t, ChatCompletions{FormChecks: true, TextGates: true}, false, textReply(""), textReply(""), textReply(announcement))

	w := x.post(recordedRequest(t, 2, false))

	got := readClient(t, w.Body.String(), false)
	if w.Code != 200 || !sameReply(got.message, textReply(announcement)) || len(x.generations) != 3 {
		t.Errorf("client got %d %+v after %d model requests, want the reply of the second form repair after 3", w.Code, got.message, len(x.generations))
	}
}

func TestTextGateStartsNoRepair(t *testing.T) {
	on := ChatCompletions{FormChecks: true, TextGates: true}
	summary := on
	summary.CompactionPrompts = []string{"Write a summary"}
	for _, tc := range []struct {
		name      string
		switches  ChatCompletions
		userAgent string
		finish    string
		more      []map[string]any
	}{
		{"the switch is off", ChatCompletions{FormChecks: true}, recordedUserAgent, "stop", nil},
		{"the form check is off", ChatCompletions{LoopChecks: true, TextGates: true}, recordedUserAgent, "stop", nil},
		{"another client", on, "curl/8.5.0", "stop", nil},
		{"the output limit cut the reply", on, recordedUserAgent, "length", nil},
		{"the client asks for a summary", summary, recordedUserAgent, "stop", []map[string]any{{"role": "user", "content": "Write a summary of the work."}}},
	} {
		t.Run(tc.name, func(t *testing.T) {
			eachWireFormat(t, func(t *testing.T, stream bool) {
				x := switchedRoute(t, tc.switches, func(int, *http.Request) (*http.Response, error) {
					return wireResponse(200, engineWire(t, textReply(announcement), tc.finish, openai.Usage{CompletionTokens: 4}, stream)), nil
				})

				w := x.postFrom(tc.userAgent, recordedRequest(t, 2, stream, tc.more...))

				got := readClient(t, w.Body.String(), stream)
				if w.Code != 200 || got.finish != tc.finish || !sameReply(got.message, textReply(announcement)) || len(x.generations) != 1 {
					t.Errorf("client got %d %s %+v after %d model requests, want the reply of the model after 1", w.Code, got.finish, got.message, len(x.generations))
				}
			})
		})
	}
}

func TestTextGateKeepsTheReplyAfterAnInternalError(t *testing.T) {
	unfinishedText = func(string, bool) string { panic("forced") }
	defer func() { unfinishedText = gates.UnfinishedText }()
	x := textRoute(t, ChatCompletions{FormChecks: true, TextGates: true}, false, textReply(announcement))

	w := x.post(recordedRequest(t, 2, false))

	got := readClient(t, w.Body.String(), false)
	if w.Code != 200 || got.failure != "" || !sameReply(got.message, textReply(announcement)) || len(x.generations) != 1 {
		t.Errorf("client got %d %q %+v after %d model requests, want the first reply after 1", w.Code, got.failure, got.message, len(x.generations))
	}
	if !strings.Contains(x.log.String(), `"msg":"text check failed"`) || !strings.Contains(x.log.String(), `"outcome":"complete"`) {
		t.Errorf("the log has no line of the internal error, or the request is not complete:\n%s", x.log.String())
	}
}

// The new reply has an edit that the client cannot apply, so the apply gate corrects it with the second repair.
func TestTheApplyGateChecksTheReplyOfTheTextGate(t *testing.T) {
	badEdit, goodEdit := replyOf(call("call_0", "edit", editOfMissingText)), replyOf(call("call_0", "edit", editOfTotal))
	x := textRoute(t, ChatCompletions{FormChecks: true, TextGates: true, ApplyGate: true}, false, textReply(deferral), badEdit, goodEdit)

	w := x.post(recordedRequest(t, 4, false, wroteTotal(modelTotal)...))

	got := readClient(t, w.Body.String(), false)
	if w.Code != 200 || !sameReply(got.message, goodEdit) || len(x.generations) != 3 {
		t.Errorf("client got %d %+v after %d model requests, want the corrected edit after 3", w.Code, got.message, len(x.generations))
	}
}

func TestTextGateEndsTheRequestOfAClientThatLeft(t *testing.T) {
	ctx, leave := context.WithCancel(t.Context())
	x := switchedRoute(t, ChatCompletions{FormChecks: true, TextGates: true}, func(n int, _ *http.Request) (*http.Response, error) {
		if n == 2 {
			leave() // The client leaves during the repair.
			return nil, context.Canceled
		}
		return wireResponse(200, engineWire(t, textReply(announcement), "stop", openai.Usage{CompletionTokens: 4}, true)), nil
	})

	_, done := startFormStream(ctx, x.handler, recordedRequest(t, 2, true))
	<-done

	if !strings.Contains(x.log.String(), `"outcome":"client_gone"`) || len(x.generations) != 2 {
		t.Errorf("%d model requests, want 2 and the outcome client_gone:\n%s", len(x.generations), x.log.String())
	}
}

// The repair request cannot be counted. The client gets the first reply, and the request stays at Level 1.
func TestTextGateStaysAtLevel1WhenTheRepairCannotBeCounted(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		dataDir := t.TempDir()
		engine := &recordingEngine{
			replies:        []string{engineWire(t, textReply(deferral), "stop", openai.Usage{CompletionTokens: 4}, stream)},
			countFailsFrom: 3,
		} // The first request counts its tokens one time with two counting requests, so the count of the repair request fails.
		x := recordingRoute(ChatCompletions{FormChecks: true, TextGates: true, Masking: true, ContextTokens: 1 << 20,
			Sessions: session.NewStore(session.Options{DataDir: dataDir})}, engine)

		w := x.post(recordedRequest(t, 4, stream))

		got := readClient(t, w.Body.String(), stream)
		if w.Code != 200 || got.failure != "" || !sameReply(got.message, textReply(deferral)) || len(engine.chats) != 1 {
			t.Errorf("client got %d %q %+v after %d model requests, want the first reply after 1", w.Code, got.failure, got.message, len(engine.chats))
		}
		saved := savedTurns(t, dataDir)[0]
		if downs, masks := stageEvents(saved.Events, "level", "level_down"), stageEvents(saved.Events, "mask", "count_failed"); len(downs) != 0 || len(masks) != 1 {
			t.Errorf("the saved record has %d level_down and %d mask count_failed, want 0 and 1", len(downs), len(masks))
		}
	})
}
