package endpoint

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/events"
	"github.com/itigges22/atlas-proxy/internal/gates"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

const repairTools = `[{"type":"function","function":{"name":"act","parameters":{"type":"object","properties":{"path":{"type":"string"},"command":{"type":"string"}},"required":["path"],"additionalProperties":false}}}]`

func repairRequest(t *testing.T, stream bool) []byte {
	return wireJSON(t, map[string]any{
		"messages": []map[string]string{{"role": "user", "content": "private task"}}, "tools": json.RawMessage(repairTools),
		"stream": stream, "stream_options": openai.StreamOptions{IncludeUsage: true},
		"temperature": 0.25, "max_completion_tokens": 50, "unknown_engine_field": json.RawMessage(`9007199254740993`),
	})
}
func repairMessage(args string) openai.AssistantReply {
	return openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
		{ID: "sibling", Type: "function", Function: openai.FunctionCall{Name: "act", Arguments: ` { "path" : "sibling" } `}},
		{ID: "failed", Type: "function", Function: openai.FunctionCall{Name: "act", Arguments: args}},
	}}
}

const cutArgs = `{"path":"private-file","command":"check"`
const fixedArgs = cutArgs + "}"

func TestRegisteredRepairLimit(t *testing.T) {
	for _, stream := range []bool{false, true} {
		for _, success := range []int{2, 3, 0} {
			t.Run(fmt.Sprintf("stream=%t/success=%d", stream, success), func(t *testing.T) {
				checkRepairExchange(t, stream, success)
			})
		}
	}
}

func checkRepairExchange(t *testing.T, stream bool, success int) {
	t.Helper()
	storeDir := t.TempDir()
	x := scriptedRoute(t, true, session.NewStore(session.Options{DataDir: storeDir}), func(call int, _ *http.Request) (*http.Response, error) {
		msg, finish := repairMessage(cutArgs), "length"
		if call == success {
			msg, finish = repairMessage(fixedArgs), "tool_calls"
			msg.ToolCalls[0].ID = "regenerated-0"
			msg.ToolCalls[1].ID = "regenerated-1"
		}
		return wireResponse(200, engineWire(t, msg, finish, openai.Usage{CompletionTokens: 5 * call}, stream)), nil
	})
	request := repairRequest(t, stream)
	sub := events.Default.Subscribe()
	defer events.Default.Unsubscribe(sub)
	response := x.post(request)
	got := readClient(t, response.Body.String(), stream)
	// A repair that passes goes to the client with the call identifiers of the first reply.
	want, wantFinish, wantTokens, wantCalls, outcome := repairMessage(fixedArgs), "tool_calls", 5*success, success, "complete"
	if success == 0 {
		// No repair passes: the client gets the first reply, as with the checks off.
		want, wantFinish, wantTokens, wantCalls, outcome = repairMessage(cutArgs), "length", 5, 3, "unrepaired"
	}
	if response.Code != http.StatusOK || got.failure != "" || !reflect.DeepEqual(got.message.ToolCalls, want.ToolCalls) ||
		got.message.Content != nil || got.finish != wantFinish || got.usage == nil || got.usage.CompletionTokens != wantTokens {
		t.Fatalf("status %d, failure %q, finish %q: wrong delivered reply or usage", response.Code, got.failure, got.finish)
	}
	if len(x.generations) != wantCalls {
		t.Fatalf("generations = %d", len(x.generations))
	}
	for i, body := range x.generations[1:] {
		remaining := []int{45, 35}[i]
		checkRepairPrompt(t, body, request, remaining)
	}
	checkRepairLog(t, x.log.String(), levelDowns(t, sub), wantCalls-1, outcome)
	checkStoredMessages(t, storeDir, got)
}

func checkRepairLog(t *testing.T, log string, downs, repairs int, outcome string) {
	t.Helper()
	final := fmt.Sprintf(`"repairs":%d,"outcome":"%s"`, repairs, outcome)
	if !strings.Contains(log, `"check":"length"`) || !strings.Contains(log, final) || downs != 0 {
		t.Fatal("wrong repair log")
	}
	for _, secret := range []string{"private task", "private-file", "smaller step", "interrupted the arguments"} {
		if strings.Contains(log, secret) {
			t.Fatal("private feedback appeared in log")
		}
	}
}

func checkStoredMessages(t *testing.T, storeDir string, delivered clientReply) {
	t.Helper()
	files, _ := filepath.Glob(filepath.Join(storeDir, "sessions", "*", "messages"))
	if len(files) != 1 {
		t.Fatal("missing transcript")
	}
	data, err := os.ReadFile(files[0])
	if err != nil {
		t.Fatal(err)
	}
	rows := bytes.Split(bytes.TrimSpace(data), []byte("\n"))
	wantRows := 1
	if delivered.failure == "" {
		wantRows = 2
	}
	if len(rows) != wantRows || bytes.Contains(data, []byte("smaller step")) {
		t.Fatal("private repair entered transcript")
	}
	var stored struct{ Message openai.Message }
	if json.Unmarshal(rows[0], &stored) != nil || stored.Message.Role != "user" || string(stored.Message.Content) != `"private task"` {
		t.Fatal("stored client message changed")
	}
	if len(rows) == 2 {
		if json.Unmarshal(rows[1], &stored) != nil || stored.Message.Role != "assistant" || !reflect.DeepEqual(stored.Message.ToolCalls, delivered.message.ToolCalls) {
			t.Fatal("stored reply differs from delivery")
		}
	}
}

func checkRepairPrompt(t *testing.T, body, original []byte, remaining int) {
	t.Helper()
	var fields, base map[string]json.RawMessage
	if json.Unmarshal(body, &fields) != nil || json.Unmarshal(original, &base) != nil {
		t.Fatal("invalid engine request")
	}
	for _, key := range []string{"tools", "temperature", "unknown_engine_field", "stream", "stream_options"} {
		if !bytes.Equal(fields[key], base[key]) {
			t.Fatalf("private generation changed %s", key)
		}
	}
	if string(fields["max_completion_tokens"]) != fmt.Sprint(remaining) {
		t.Fatal("wrong remaining output budget")
	}
	var messages []struct{ Role, Content string }
	if json.Unmarshal(fields["messages"], &messages) != nil || len(messages) != 2 || messages[0].Content != "private task" {
		t.Fatal("changed client transcript")
	}
	for _, want := range []string{"Call 2, check length", "smaller step", "private-file", "sibling"} {
		if !strings.Contains(messages[1].Content, want) {
			t.Errorf("repair prompt missing %q", want)
		}
	}
}

func TestRepairCannotChangeTheOperation(t *testing.T) {
	for _, stream := range []bool{false, true} {
		for _, edit := range []string{"add call", "rename file", "replace command", "change sibling", "swap calls"} {
			t.Run(fmt.Sprintf("%t/%s", stream, edit), func(t *testing.T) {
				x := scriptedRoute(t, true, nil, func(n int, _ *http.Request) (*http.Response, error) {
					msg := repairMessage(cutArgs)
					if n > 1 {
						msg = scopeChange(edit)
					}
					return wireResponse(200, engineWire(t, msg, "tool_calls", openai.Usage{CompletionTokens: 1}, stream)), nil
				})
				w := x.post(repairRequest(t, stream))
				got := readClient(t, w.Body.String(), stream)
				// Both repairs fail the scope check, so the client gets the first reply and no part of a repair.
				if len(x.generations) != 3 || w.Code != http.StatusOK || got.failure != "" || got.finish != "tool_calls" ||
					!reflect.DeepEqual(got.message.ToolCalls, repairMessage(cutArgs).ToolCalls) {
					t.Fatal("unsafe repair reached client")
				}
			})
		}
	}
}

func scopeChange(edit string) openai.AssistantReply {
	msg := repairMessage(fixedArgs)
	switch edit {
	case "add call":
		msg.ToolCalls = append(msg.ToolCalls, msg.ToolCalls[1])
	case "rename file":
		msg.ToolCalls[1].Function.Arguments = `{"path":"elsewhere","command":"check"}`
	case "replace command":
		msg.ToolCalls[1].Function.Arguments = `{"path":"private-file","command":"another"}`
	case "change sibling":
		msg.ToolCalls[0].Function.Arguments = `{"path":"another"}`
	case "swap calls":
		msg.ToolCalls[0], msg.ToolCalls[1] = msg.ToolCalls[1], msg.ToolCalls[0]
	}
	return msg
}

func TestUnsupportedSchemaForwardsOriginalExchange(t *testing.T) {
	for _, tc := range []struct{ checks, stream bool }{
		{false, false}, {true, false}, {false, true}, {true, true},
	} {
		body := bytes.Replace(repairRequest(t, tc.stream), []byte(`"path":{"type":"string"}`),
			[]byte(`"path":{"type":"string","pattern":"^(?!/etc)"}`), 1)
		reply := engineWire(t, repairMessage(fixedArgs), "tool_calls", openai.Usage{CompletionTokens: 4}, tc.stream)
		x := scriptedRoute(t, tc.checks, nil, func(int, *http.Request) (*http.Response, error) {
			return wireResponse(http.StatusOK, reply), nil
		})
		sub := events.Default.Subscribe()
		got := x.post(body)
		downs := levelDowns(t, sub)
		events.Default.Unsubscribe(sub)
		if got.Code != http.StatusOK || got.Body.String() != reply {
			t.Errorf("checks=%t stream=%t: changed engine reply (status %d)", tc.checks, tc.stream, got.Code)
		}
		if len(x.generations) != 1 || !bytes.Equal(x.generations[0], body) {
			t.Errorf("checks=%t stream=%t: expected one unchanged request", tc.checks, tc.stream)
		}
		if (downs == 1) != tc.checks || downs > 1 {
			t.Errorf("checks=%t stream=%t: %d level_down events", tc.checks, tc.stream, downs)
		}
	}
}

func TestRepairFeedbackMatchesAcrossFormats(t *testing.T) {
	const thinking = "discarded draft reasoning"
	var prompts []json.RawMessage
	for _, stream := range []bool{false, true} {
		x := scriptedRoute(t, true, nil, func(call int, _ *http.Request) (*http.Response, error) {
			msg, finish := repairMessage(fixedArgs), "tool_calls"
			if call == 1 {
				msg, finish = repairMessage(cutArgs), "length"
				msg.ReasoningContent = thinking
			}
			return wireResponse(http.StatusOK, engineWire(t, msg, finish, openai.Usage{CompletionTokens: 5}, stream)), nil
		})
		body := repairRequest(t, stream)
		x.post(body)
		if len(x.generations) != 2 {
			t.Fatalf("stream=%t: got %d generations", stream, len(x.generations))
		}
		repair := x.generations[1]
		checkRepairPrompt(t, repair, body, 45)
		var request struct{ Messages []json.RawMessage }
		if err := json.Unmarshal(repair, &request); err != nil {
			t.Fatal(err)
		}
		prompt := request.Messages[1]
		if bytes.Contains(prompt, []byte(thinking)) || bytes.Contains(prompt, []byte("reasoning_content")) {
			t.Errorf("stream=%t: repair includes discarded reasoning", stream)
		}
		prompts = append(prompts, prompt)
	}
	if !bytes.Equal(prompts[0], prompts[1]) {
		t.Error("complete and stream formats sent different private repair messages")
	}
}

func TestRegisteredValidatorFault(t *testing.T) {
	for _, stream := range []bool{false, true} {
		msg := repairMessage(fixedArgs)
		body := bytes.Replace(repairRequest(t, stream), []byte(repairTools), []byte(`[{"type":"function","function":{"name":"act","parameters":{"anyOf":[{"type":"string"},{"$ref":"#"}]}}}]`), 1)
		x := scriptedRoute(t, true, nil, func(int, *http.Request) (*http.Response, error) {
			return wireResponse(200, engineWire(t, msg, "tool_calls", openai.Usage{}, stream)), nil
		})
		sub := events.Default.Subscribe()
		got := readClient(t, x.post(body).Body.String(), stream)
		downs := levelDowns(t, sub)
		events.Default.Unsubscribe(sub)
		if !reflect.DeepEqual(got.message.ToolCalls, msg.ToolCalls) || len(x.generations) != 1 || downs != 1 {
			t.Fatal("schema fault did not deliver the Level 0 reply")
		}
	}
}

func TestRegisteredRefusedRepairDeliversFirstReply(t *testing.T) {
	for _, stream := range []bool{false, true} {
		for _, status := range []int{http.StatusBadRequest, http.StatusServiceUnavailable} {
			t.Run(fmt.Sprintf("stream=%t/status=%d", stream, status), func(t *testing.T) {
				checkRefusedRepair(t, stream, status)
			})
		}
	}
}

func checkRefusedRepair(t *testing.T, stream bool, status int) {
	t.Helper()
	x := scriptedRoute(t, true, nil, func(call int, _ *http.Request) (*http.Response, error) {
		if call == 1 {
			return wireResponse(200, engineWire(t, repairMessage(cutArgs), "length", openai.Usage{CompletionTokens: 5}, stream)), nil
		}
		return wireResponse(status, `{"error":{"message":"engine detail"}}`), nil
	})
	w := x.post(repairRequest(t, stream))
	got := readClient(t, w.Body.String(), stream)
	// The engine refused the repair request, so the client gets the first reply, as with the checks off.
	if w.Code != http.StatusOK || got.failure != "" || got.finish != "length" || got.usage == nil || got.usage.CompletionTokens != 5 ||
		!reflect.DeepEqual(got.message.ToolCalls, repairMessage(cutArgs).ToolCalls) {
		t.Fatalf("status %d, failure %q, %d calls, finish %q", w.Code, got.failure, len(got.message.ToolCalls), got.finish)
	}
	if len(x.generations) != 2 {
		t.Fatalf("generations = %d, want 2", len(x.generations))
	}
	log := x.log.String()
	if !strings.Contains(log, `"msg":"form repair failed"`) || !strings.Contains(log, `"repairs":1,"outcome":"unrepaired"`) {
		t.Error("missing repair failure log")
	}
	if strings.Contains(log, "private") || strings.Contains(log, "engine detail") {
		t.Error("log holds private text or the engine body")
	}
}

func TestChecksBypassSideCallsAndOffForwardsErrors(t *testing.T) {
	for _, on := range []bool{false, true} {
		for _, stream := range []bool{false, true} {
			body := wireJSON(t, map[string]any{"stream": stream, "unknown": json.RawMessage(`{"number":9007199254740993}`)})
			const rejection = `{"error":{"message":"engine detail","code":"engine_code"}}`
			x := scriptedRoute(t, on, nil, func(int, *http.Request) (*http.Response, error) { return wireResponse(422, rejection), nil })
			got := x.post(body)
			if got.Code != 422 || got.Body.String() != rejection || x.probes != 0 || len(x.generations) != 1 || !bytes.Equal(x.generations[0], body) {
				t.Fatal("side call changed")
			}
			if !on {
				body = repairRequest(t, stream)
				got = x.post(body)
				if got.Code != 422 || got.Body.String() != rejection || x.probes != 0 || len(x.generations) != 2 || !bytes.Equal(x.generations[1], body) {
					t.Fatal("checks off changed rejection")
				}
			}
		}
	}
}

func TestRepairQuotesWithoutChangingTheCommand(t *testing.T) {
	for _, tc := range []struct {
		initial, corrected, check string
		safe                      bool
	}{
		{`{"command":"print("sample")"}`, `{"command":"print(\"sample\")"}`, "json", true},
		{`{"command":"list","extra":"next"}`, `{"command":"list\",\"extra\":\"next"}`, "additionalProperties", false},
		{`{"command":"list","path":"a","extra":1}`, `{"command":"list"}`, "additionalProperties", false},
		{`{"command":"list","extra":1}`, `{"command":"next","command":"list"}`, "additionalProperties", false},
	} {
		initial, corrected := openai.FunctionCall{Arguments: tc.initial}, openai.FunctionCall{Arguments: tc.corrected}
		if sameArguments(initial, corrected, gates.Failure{Check: tc.check}) != tc.safe {
			t.Errorf("unexpected scope verdict for %s", tc.corrected)
		}
	}
}

func TestRepairUsesReportedZeroAndStopsOnMissingUsage(t *testing.T) {
	for _, tc := range []struct {
		stream, counted bool
		calls           int
	}{
		{false, true, 3}, {true, true, 3}, {false, false, 1}, {true, false, 1},
	} {
		stream, counted := tc.stream, tc.counted
		msg := repairMessage(fixedArgs)
		msg.ToolCalls[1].Function.Arguments = `{"command":"check"}`
		bad := engineWire(t, msg, "tool_calls", openai.Usage{}, stream)
		if !counted {
			bad = strings.ReplaceAll(bad, `"completion_tokens":0,`, "")
		}
		x := scriptedRoute(t, true, nil, func(int, *http.Request) (*http.Response, error) { return wireResponse(200, bad), nil })
		body := bytes.Replace(repairRequest(t, stream), []byte("max_completion_tokens"), []byte("max_tokens"), 1)
		body = bytes.Replace(body, []byte(`"include_usage":true`), []byte(`"include_usage":false`), 1)
		w := x.post(body)
		got := readClient(t, w.Body.String(), stream)
		// With a reported zero, two repairs repeat the call. With no usage, no repair starts.
		// In both cases the client gets the first reply, as with the checks off.
		if len(x.generations) != tc.calls || w.Code != http.StatusOK || got.failure != "" || got.finish != "tool_calls" ||
			!reflect.DeepEqual(got.message.ToolCalls, msg.ToolCalls) {
			t.Fatalf("%d generations, status %d, failure %q, finish %q", len(x.generations), w.Code, got.failure, got.finish)
		}
		if counted {
			if !bytes.Contains(x.generations[1], []byte(`"max_tokens":50`)) || !bytes.Contains(x.generations[1], []byte("/path")) {
				t.Fatal("repair lost the field path or budget")
			}
		}
	}
}

func TestRepairCanUseTheRequestedScalarType(t *testing.T) {
	const tools = `[{"type":"function","function":{"name":"act","parameters":{"type":"object","properties":{"path":{"type":"string"},"limit":{"type":"integer"}}}}}]`
	body := bytes.Replace(repairRequest(t, false), []byte(repairTools), []byte(tools), 1)
	x := scriptedRoute(t, true, nil, func(call int, _ *http.Request) (*http.Response, error) {
		args := `{"path":"a","limit":"1"}`
		if call == 2 {
			args = `{"path":"a","limit":1}`
		}
		return wireResponse(200, engineWire(t, repairMessage(args), "tool_calls", openai.Usage{CompletionTokens: 1}, false)), nil
	})
	reply := readClient(t, x.post(body).Body.String(), false)
	if len(x.generations) != 2 || !bytes.Contains(x.generations[1], []byte("/limit")) || len(reply.message.ToolCalls) != 2 || reply.message.ToolCalls[1].Function.Arguments != `{"path":"a","limit":1}` {
		t.Fatal("failed field or selected repair changed")
	}
}

// TestRepairWithoutClientLimit sends a request with no output limit. Each reply has no visible text and no tool call.
// With no limit to spend, the endpoint makes both repair calls, and then it delivers the first reply.
func TestRepairWithoutClientLimit(t *testing.T) {
	const request = `{"messages":[{"role":"user","content":"task"}],"tools":[{"type":"function","function":{"name":"read"}}],"stream":true}`
	x := scriptedRoute(t, true, nil, func(int, *http.Request) (*http.Response, error) {
		empty := openai.AssistantReply{Role: "assistant"}
		return wireResponse(200, engineWire(t, empty, "length", openai.Usage{CompletionTokens: 28416}, true)), nil
	})
	got := readClient(t, x.post([]byte(request)).Body.String(), true)
	if len(x.generations) != 3 {
		t.Fatalf("engine calls = %d, want the first call and two repairs", len(x.generations))
	}
	for i, body := range x.generations {
		if bytes.Contains(body, []byte("max_tokens")) || bytes.Contains(body, []byte("max_completion_tokens")) {
			t.Errorf("engine call %d has an output limit", i+1)
		}
	}
	if !strings.Contains(x.log.String(), `"check":"empty"`) || !strings.Contains(x.log.String(), `"repairs":2,"outcome":"unrepaired"`) {
		t.Error("wrong form log")
	}
	if got.failure != "" || got.finish != "length" {
		t.Errorf("failure %q, finish %q: want the first reply", got.failure, got.finish)
	}
}
