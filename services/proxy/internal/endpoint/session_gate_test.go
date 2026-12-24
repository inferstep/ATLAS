package endpoint

import (
	"context"
	"encoding/json"
	"log/slog"
	"net/http"
	"reflect"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/ledger"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
)

func typed(text string) map[string]any {
	return map[string]any{"role": "user", "content": text}
}

// sessionHits has one reply with a hit for each check. The first hit is against a rule of the user.
// The second one defines read_numbers, which the session wrote to total.py.
var sessionHits = []struct {
	check    string
	switches ChatCompletions
	messages []map[string]any
	first    openai.AssistantReply
	repaired openai.AssistantReply
	feedback string
}{
	{
		check:    "session_rule",
		switches: ChatCompletions{FormChecks: true, SessionRuleGate: true},
		messages: []map[string]any{typed("Print the sum. Never change `total.py`.")},
		first:    replyOf(write("call_0", "total.py", modelTotal)),
		repaired: replyOf(write("call_0", "sum.py", modelTotal)),
		feedback: "Call 1 goes against this sentence of the user: Never change `total.py`.\n",
	},
	{
		check:    "session_row",
		switches: ChatCompletions{FormChecks: true, SessionRowRepair: true},
		messages: append(wroteTotal(modelTotal), typed("Add a report.")),
		first:    replyOf(write("call_0", "report.py", modelTotal)),
		repaired: replyOf(write("call_0", "report.py", "from total import read_numbers\n")),
		feedback: "Call 1 defines a name of this session again: read_numbers is already in the file total.py.\n",
	},
}

func TestSessionGateGivesTheClientTheRepairedReply(t *testing.T) {
	for _, hit := range sessionHits {
		t.Run(hit.check, func(t *testing.T) {
			eachWireFormat(t, func(t *testing.T, stream bool) {
				dataDir := t.TempDir()
				h := hit.switches
				h.Sessions = session.NewStore(session.Options{DataDir: dataDir})
				x := repliesRoute(t, h, stream, hit.first, hit.repaired)

				w := x.post(recordedRequest(t, 4, stream, hit.messages...))

				got := readClient(t, w.Body.String(), stream)
				if w.Code != 200 || got.failure != "" || got.finish != "tool_calls" || !sameReply(got.message, hit.repaired) {
					t.Errorf("client got %d %q %s %+v, want the repaired reply", w.Code, got.failure, got.finish, got.message)
				}
				decisions := checkDecisions(savedOpenRequest(t, dataDir), hit.check)
				// The repaired report.py defines no name, so the name check has nothing to check.
				want := map[string][]string{
					"session_rule": {"repair c1", "attempt c2", "pass c2"},
					"session_row":  {"repair c1", "attempt c2"},
				}[hit.check]
				if !reflect.DeepEqual(decisions, want) {
					t.Errorf("the session record has the decisions %q, want %q", decisions, want)
				}
			})
		})
	}
}

func TestSessionGateLetsTheModelChoose(t *testing.T) {
	for _, hit := range sessionHits {
		t.Run(hit.check, func(t *testing.T) {
			x := repliesRoute(t, hit.switches, false, hit.first, hit.repaired)

			x.post(recordedRequest(t, 4, false, hit.messages...))

			if len(x.generations) != 2 {
				t.Fatalf("%d model requests, want 2", len(x.generations))
			}
			prompt := lastMessage(t, x.generations[1])
			for _, part := range []string{hit.feedback, "Choose a different next step.", "send the same call again"} {
				if !strings.Contains(prompt, part) {
					t.Errorf("the prompt does not have %q:\n%s", part, prompt)
				}
			}
			if strings.Contains(prompt, "Correct only the failed form") {
				t.Errorf("the prompt has the text of the form repair:\n%s", prompt)
			}
		})
	}
}

func TestSessionGateLogsNoTextOfTheUser(t *testing.T) {
	for _, hit := range sessionHits {
		x := repliesRoute(t, hit.switches, false, hit.first, hit.repaired)

		x.post(recordedRequest(t, 4, false, hit.messages...))

		log := x.log.String()
		if !strings.Contains(log, `"check":"`+hit.check+`","call":1`) {
			t.Errorf("the log has no line of the hit:\n%s", log)
		}
		if strings.Contains(log, "total.py") || strings.Contains(log, "read_numbers") {
			t.Errorf("the log has a text of the user:\n%s", log)
		}
	}
}

// One repair request corrects the hits of both checks.
func TestSessionGateRepairsBothChecksOneTime(t *testing.T) {
	h := ChatCompletions{FormChecks: true, SessionRuleGate: true, SessionRowRepair: true}
	first := replyOf(write("call_0", "report.py", modelTotal))
	repaired := replyOf(write("call_0", "sum.py", "import total\n"))
	x := repliesRoute(t, h, false, first, repaired)

	w := x.post(recordedRequest(t, 4, false, append(wroteTotal(modelTotal), typed("Never change report.py."))...))

	got := readClient(t, w.Body.String(), false)
	if !sameReply(got.message, repaired) || len(x.generations) != 2 {
		t.Fatalf("client got %+v after %d model requests, want the repaired reply after 2", got.message, len(x.generations))
	}
	if prompt := lastMessage(t, x.generations[1]); !strings.Contains(prompt, "Never change report.py") || !strings.Contains(prompt, "already in the file total.py") {
		t.Errorf("the repair request does not have both hits:\n%s", prompt)
	}
}

func TestSessionGateKeepsTheReplyWhenTheRepairIsNotGood(t *testing.T) {
	for _, hit := range sessionHits {
		for name, repaired := range map[string]openai.AssistantReply{
			"the model keeps the call": hit.first,
			"arguments with no end":    replyOf(call("call_0", "shell", `{"command":"ls"`)),
			"a tool with no name":      replyOf(call("call_0", "", `{}`)),
			"an empty reply":           {Role: "assistant"},
		} {
			t.Run(hit.check+", "+name, func(t *testing.T) {
				eachWireFormat(t, func(t *testing.T, stream bool) {
					dataDir := t.TempDir()
					h := hit.switches
					h.Sessions = session.NewStore(session.Options{DataDir: dataDir})
					x := repliesRoute(t, h, stream, hit.first, repaired)

					w := x.post(recordedRequest(t, 4, stream, hit.messages...))

					got := readClient(t, w.Body.String(), stream)
					if w.Code != 200 || got.failure != "" || got.finish != "tool_calls" || !sameReply(got.message, hit.first) || len(x.generations) != 2 {
						t.Errorf("client got %d %q %s %+v after %d model requests, want the first reply after 2",
							w.Code, got.failure, got.finish, got.message, len(x.generations))
					}
					if decisions := checkDecisions(savedOpenRequest(t, dataDir), hit.check); !reflect.DeepEqual(decisions, []string{"repair c1", "attempt c2", "reject c2"}) {
						t.Errorf("the session record has the decisions %q", decisions)
					}
				})
			})
		}
	}
}

func TestSessionGateKeepsTheReplyWhenTheOutputLimitCutsTheRepair(t *testing.T) {
	hit := sessionHits[0]
	x := switchedRoute(t, hit.switches, func(n int, _ *http.Request) (*http.Response, error) {
		if n == 1 {
			return wireResponse(200, engineWire(t, hit.first, "tool_calls", openai.Usage{CompletionTokens: 4}, false)), nil
		}
		return wireResponse(200, engineWire(t, hit.repaired, "length", openai.Usage{CompletionTokens: 4}, false)), nil
	})

	w := x.post(recordedRequest(t, 4, false, hit.messages...))

	got := readClient(t, w.Body.String(), false)
	if got.finish != "tool_calls" || !sameReply(got.message, hit.first) || len(x.generations) != 2 {
		t.Errorf("client got %s %+v after %d model requests, want the first reply after 2", got.finish, got.message, len(x.generations))
	}
}

func TestSessionGateKeepsTheReplyWhenTheEngineRefusesTheRepair(t *testing.T) {
	hit := sessionHits[0]
	eachWireFormat(t, func(t *testing.T, stream bool) {
		x := switchedRoute(t, hit.switches, func(n int, _ *http.Request) (*http.Response, error) {
			if n == 2 {
				return wireResponse(http.StatusServiceUnavailable, `{"error":{"message":"engine detail"}}`), nil
			}
			return wireResponse(200, engineWire(t, hit.first, "tool_calls", openai.Usage{CompletionTokens: 4}, stream)), nil
		})

		w := x.post(recordedRequest(t, 4, stream, hit.messages...))

		got := readClient(t, w.Body.String(), stream)
		if w.Code != 200 || got.failure != "" || !sameReply(got.message, hit.first) || len(x.generations) != 2 {
			t.Errorf("client got %d %q %+v after %d model requests, want the first reply after 2", w.Code, got.failure, got.message, len(x.generations))
		}
	})
}

// Two form repairs use the limit, so the hit gets no repair.
func TestSessionGateStartsNoRepairAfterTwoFormRepairs(t *testing.T) {
	hit := sessionHits[0]
	malformed := replyOf(call("call_0", "write", strings.TrimSuffix(hit.first.ToolCalls[0].Function.Arguments, "}")))
	x := repliesRoute(t, hit.switches, false, malformed, malformed, hit.first)

	w := x.post(recordedRequest(t, 4, false, hit.messages...))

	got := readClient(t, w.Body.String(), false)
	if w.Code != 200 || !sameReply(got.message, hit.first) || len(x.generations) != 3 {
		t.Errorf("client got %d %+v after %d model requests, want the reply of the second form repair after 3", w.Code, got.message, len(x.generations))
	}
}

func TestSessionGateStartsNoRepairWithNoTokensLeft(t *testing.T) {
	hit := sessionHits[0]
	x := repliesRoute(t, hit.switches, false, hit.first)
	var request map[string]any
	if err := json.Unmarshal(recordedRequest(t, 4, false, hit.messages...), &request); err != nil {
		t.Fatal(err)
	}
	request["max_completion_tokens"] = 4 // The first reply uses 4 tokens.

	w := x.post(wireJSON(t, request))

	got := readClient(t, w.Body.String(), false)
	if w.Code != 200 || !sameReply(got.message, hit.first) || len(x.generations) != 1 {
		t.Errorf("client got %d %+v after %d model requests, want the first reply after 1", w.Code, got.message, len(x.generations))
	}
}

// The model keeps an edit that is against the rule and that the client cannot apply. The apply gate then has the second repair.
// The rejected reply is c2, so the reply of the apply gate is c3. The three replies use 12 of the 13 tokens.
func TestTheApplyGateRepairsTheReplyThatTheSessionGateKept(t *testing.T) {
	dataDir := t.TempDir()
	h := ChatCompletions{FormChecks: true, SessionRuleGate: true, ApplyGate: true,
		Sessions: session.NewStore(session.Options{DataDir: dataDir})}
	missing, applies := replyOf(call("call_0", "edit", editOfMissingText)), replyOf(call("call_0", "edit", editOfTotal))
	x := repliesRoute(t, h, false, missing, missing, applies)
	var request map[string]any
	messages := append(wroteTotal(modelTotal), typed("Never change total.py."))
	if err := json.Unmarshal(recordedRequest(t, 4, false, messages...), &request); err != nil {
		t.Fatal(err)
	}
	request["max_completion_tokens"] = 13

	w := x.post(wireJSON(t, request))

	got := readClient(t, w.Body.String(), false)
	if !sameReply(got.message, applies) || len(x.generations) != 3 {
		t.Fatalf("client got %+v after %d model requests, want the edit that applies after 3", got.message, len(x.generations))
	}
	saved := savedOpenRequest(t, dataDir)
	if rule := checkDecisions(saved, "session_rule"); !reflect.DeepEqual(rule, []string{"repair c1", "attempt c2", "reject c2"}) {
		t.Errorf("the session record has the rule decisions %q", rule)
	}
	if apply := checkDecisions(saved, "apply"); !reflect.DeepEqual(apply, []string{"repair c1", "attempt c3", "pass c3"}) {
		t.Errorf("the session record has the apply decisions %q", apply)
	}
	var last map[string]any
	if err := json.Unmarshal(x.generations[2], &last); err != nil {
		t.Fatal(err)
	}
	if last["max_completion_tokens"] != 5.0 {
		t.Errorf("the last model request can use %v tokens, want 5", last["max_completion_tokens"])
	}
}

// Each row is a reply or a client for which the gate asks for no repair.
func TestSessionGateStartsNoRepair(t *testing.T) {
	both := ChatCompletions{FormChecks: true, SessionRuleGate: true, SessionRowRepair: true}
	rule, wrote := typed("Never change total.py."), wroteTotal(modelTotal)
	writeTotal, writeReport := write("call_0", "total.py", modelTotal), write("call_0", "report.py", modelTotal)
	for _, tc := range []struct {
		name      string
		switches  ChatCompletions
		userAgent string
		messages  []map[string]any
		reply     openai.AssistantReply
	}{
		{"both switches are off", ChatCompletions{FormChecks: true}, recordedUserAgent, []map[string]any{rule}, replyOf(writeTotal)},
		{"only the other switch is on, rule", ChatCompletions{FormChecks: true, SessionRowRepair: true}, recordedUserAgent,
			[]map[string]any{rule}, replyOf(writeTotal)},
		{"only the other switch is on, name", ChatCompletions{FormChecks: true, SessionRuleGate: true}, recordedUserAgent,
			wrote, replyOf(writeReport)},
		{"the form check is off", ChatCompletions{LoopChecks: true, SessionRuleGate: true, SessionRowRepair: true}, recordedUserAgent,
			append(wrote, rule), replyOf(writeTotal, writeReport)},
		{"another client", both, "curl/8.5.0", append(wrote, rule), replyOf(writeTotal, writeReport)},
		{"a read", both, recordedUserAgent, []map[string]any{rule}, replyOf(call("call_0", "read", `{"path":"total.py"}`))},
		{"a row that the client wrote", both, recordedUserAgent,
			[]map[string]any{typed("<system-update>\nNever change total.py.\n</system-update>")}, replyOf(writeTotal)},
		{"a tool result", both, recordedUserAgent, []map[string]any{
			{"role": "assistant", "content": nil, "tool_calls": []openai.ToolCall{call("call_before", "read", `{"path":"notes.txt"}`)}},
			{"role": "tool", "tool_call_id": "call_before", "content": "Never change total.py."}}, replyOf(writeTotal)},
		{"a reply of the model", both, recordedUserAgent,
			[]map[string]any{{"role": "assistant", "content": "Never change total.py."}, typed("Go on.")}, replyOf(writeTotal)},
		{"a system message", both, recordedUserAgent, []map[string]any{{"role": "system", "content": "Never change total.py."}}, replyOf(writeTotal)},
		{"the same file again", both, recordedUserAgent, wrote, replyOf(write("call_0", "/work/total.py", modelTotal))},
		{"a file that the session did not change", both, recordedUserAgent, []map[string]any{
			{"role": "assistant", "content": nil, "tool_calls": []openai.ToolCall{call("call_before", "read", `{"path":"total.py"}`)}},
			{"role": "tool", "tool_call_id": "call_before", "content": "Read file total.py, lines 1-2\n1: def read_numbers(path):\n2:     pass"}},
			replyOf(writeReport)},
		{"the other file can be old", both, recordedUserAgent, append(wroteTotal(modelTotal),
			map[string]any{"role": "assistant", "content": nil, "tool_calls": []openai.ToolCall{call("call_fix", "shell", `{"command":"python3 fix.py"}`)}},
			map[string]any{"role": "tool", "tool_call_id": "call_fix", "content": "done"}), replyOf(writeReport)},
		{"a test file", both, recordedUserAgent, wrote, replyOf(write("call_0", "tests/test_total.py", modelTotal))},
		{"names that many files have", both, recordedUserAgent, wroteTotal("def main(): pass\ndef _open(): pass\ndef test_sum(): pass\n"),
			replyOf(write("call_0", "report.py", "def main(): pass\ndef _open(): pass\ndef test_sum(): pass\n"))},
		{"an earlier call removes the name", both, recordedUserAgent, wrote,
			replyOf(write("call_0", "total.py", "import report\n"), write("call_1", "report.py", modelTotal))},
		{"an edit of a file with no known text", both, recordedUserAgent, wrote, replyOf(call("call_0", "edit",
			`{"path":"report.py","oldString":"import total","newString":"def read_numbers(path):\n    pass"}`))},
	} {
		t.Run(tc.name, func(t *testing.T) {
			eachWireFormat(t, func(t *testing.T, stream bool) {
				x := repliesRoute(t, tc.switches, stream, tc.reply)

				w := x.postFrom(tc.userAgent, recordedRequest(t, 4, stream, tc.messages...))

				got := readClient(t, w.Body.String(), stream)
				if w.Code != 200 || !sameReply(got.message, tc.reply) {
					t.Errorf("client got %d %+v, want the reply of the model", w.Code, got.message)
				}
			})
		})
	}
}

func TestSessionGateRecordsNoDecisionWithNothingToCheck(t *testing.T) {
	dataDir := t.TempDir()
	h := ChatCompletions{FormChecks: true, SessionRuleGate: true, SessionRowRepair: true,
		Sessions: session.NewStore(session.Options{DataDir: dataDir})}
	x := repliesRoute(t, h, false, replyOf(write("call_0", "notes.txt", "text")))

	x.post(recordedRequest(t, 4, false))

	saved := savedOpenRequest(t, dataDir)
	if rule, row := checkDecisions(saved, "session_rule"), checkDecisions(saved, "session_row"); len(rule) != 0 || len(row) != 0 {
		t.Errorf("the session record has the decisions %q and %q, want none", rule, row)
	}
}

func TestSessionGateKeepsTheReplyAfterAnInternalError(t *testing.T) {
	readLedger = func([]openai.Message, toolmap.Map, session.CompactionRules) ledger.Ledger { panic("forced") }
	defer func() { readLedger = ledger.Read }()
	hit := sessionHits[0]
	x := repliesRoute(t, hit.switches, false, hit.first)

	w := x.post(recordedRequest(t, 4, false, hit.messages...))

	got := readClient(t, w.Body.String(), false)
	if w.Code != 200 || got.failure != "" || !sameReply(got.message, hit.first) {
		t.Errorf("client got %d %q %+v, want the first reply", w.Code, got.failure, got.message)
	}
	if strings.Count(x.log.String(), `"msg":"session check failed"`) != 1 || !strings.Contains(x.log.String(), `"outcome":"complete"`) {
		t.Errorf("the log has not one line of the internal error, or the request is not complete:\n%s", x.log.String())
	}
}

func TestSessionGateEndsWhenTheClientLeaves(t *testing.T) {
	hit := sessionHits[0]
	ctx, cancel := context.WithCancel(t.Context())
	x := switchedRoute(t, hit.switches, func(n int, _ *http.Request) (*http.Response, error) {
		if n == 2 {
			cancel()
			return nil, ctx.Err()
		}
		return wireResponse(200, engineWire(t, hit.first, "tool_calls", openai.Usage{CompletionTokens: 4}, true)), nil
	})

	w, done := startFormStream(ctx, x.handler, recordedRequest(t, 4, true, hit.messages...))
	<-done

	if strings.Contains(w.Body.String(), "total.py") || !strings.Contains(x.log.String(), `"outcome":"client_gone"`) {
		t.Errorf("the client got a tool call after it left, or the log has no outcome client_gone:\n%s\n%s", w.Body.String(), x.log.String())
	}
}

// A carried message comes from the session store, which kept it over a compaction of the client.
func TestSessionGateReadsACarriedMessage(t *testing.T) {
	hit := sessionHits[0]
	run := formRun{ChatCompletions: hit.switches, fields: &chatFields{carried: []string{"Never change total.py."}}}
	run.Logger = slog.New(slog.DiscardHandler)

	result := run.checkRules(ledger.Ledger{UserMessages: []ledger.UserMessage{{Text: "Go on."}}}, hit.first.ToolCalls)

	if len(result.failures) != 1 {
		t.Errorf("%d failures, want 1", len(result.failures))
	}
}
