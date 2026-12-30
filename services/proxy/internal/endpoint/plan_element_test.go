package endpoint

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"regexp"
	"strings"
	"sync/atomic"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/logsafe"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

// The engine of these tests counts each byte of a request as one token. startEngineWithReplies fails the test when the
// endpoint makes more chat calls than there are replies, so the number of replies is also the number of allowed calls.

const planHeading = "\n# Plan\nThe model wrote this plan earlier in this session."

// engineText gives an engine reply with a text. The usage number 4321 must not reach the client from a plan call.
func engineText(t *testing.T, text, finish string, stream bool) string {
	t.Helper()
	return engineWire(t, openai.AssistantReply{Role: "assistant", Content: &text}, finish, openai.Usage{CompletionTokens: 4321}, stream)
}

// planHandler gives the handler of these tests with both switches on.
func planHandler(engine *httptest.Server, sessions *session.Store) ChatCompletions {
	return ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.DiscardHandler), Sessions: sessions,
		Masking: true, ContextTokens: 32768, CompiledPrompt: true, PlanElement: true,
	}
}

// packetWithoutPlan gives the engine body of the request with CompiledPrompt on and PlanElement off.
func packetWithoutPlan(t *testing.T, request []byte, formChecks bool) []byte {
	t.Helper()
	stream := bytes.Contains(request, []byte(`"stream":true`))
	engine, chats := startEngineWithReplies(t, engineText(t, "Ready.", "stop", stream))
	h := planHandler(engine, nil)
	h.PlanElement, h.FormChecks = false, formChecks
	postChatFrom(t, newChatServer(t, h), "Bearer client", recordedUserAgent, request)
	body := <-chats
	if _, packet := messagesOf(t, body); packet == "" || strings.Contains(packet, "# Plan") {
		t.Fatalf("want a packet without a plan:\n%s", packet)
	}
	return body
}

func TestPlanElementActsOnlyWithBothSwitches(t *testing.T) {
	request := marshal(t, agentRequest(sixSteps(bigResult)...))
	for _, tc := range []struct {
		name                        string
		compiledPrompt, planElement bool
	}{
		{"both off", false, false},
		{"only the compiled prompt", true, false},
		{"only the plan element", false, true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			// One reply: the endpoint makes one chat call.
			engine, chats := startEngineWithReplies(t, `{"choices":[]}`)
			h := planHandler(engine, nil)
			h.CompiledPrompt, h.PlanElement = tc.compiledPrompt, tc.planElement

			postChatFrom(t, newChatServer(t, h), "Bearer client", recordedUserAgent, request)

			// TestCompiledPromptSwitchOffKeepsTheMaskedBytes has the complete masked request.
			sent := <-chats
			if bytes.Contains(sent, []byte("# Plan")) || bytes.Contains(sent, []byte(packetStart)) != tc.compiledPrompt {
				t.Errorf("the engine received\n%s", sent)
			}
		})
	}
}

// The plan call is the request with the packet and one more message. The model cannot think or call a tool in it.
func TestThePlanCallAddsOneQuestionToTheRequest(t *testing.T) {
	for _, tc := range []struct {
		name               string
		stream, formChecks bool
	}{
		{"plain complete reply", false, false},
		{"plain stream", true, false},
		{"checked complete reply", false, true},
		{"checked stream", true, true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			client := agentRequest(sixSteps(bigResult)...)
			client["stream"] = tc.stream
			request := marshal(t, client)
			var want struct {
				fields   map[string]json.RawMessage
				messages []json.RawMessage
			}
			without := packetWithoutPlan(t, request, tc.formChecks)
			if json.Unmarshal(without, &want.fields) != nil || json.Unmarshal(want.fields["messages"], &want.messages) != nil {
				t.Fatalf("not a request: %s", without)
			}
			delete(want.fields, "stream")
			delete(want.fields, "stream_options")
			question := encodeJSON(map[string]string{"role": "user", "content": planQuestion})
			want.fields["messages"] = encodeJSON(append(want.messages, question))
			want.fields["max_tokens"] = json.RawMessage("400")
			want.fields["reasoning_budget_tokens"] = json.RawMessage("0")
			want.fields["tool_choice"] = json.RawMessage(`"none"`)
			engine, chats := startEngineWithReplies(t, engineText(t, "- a\n> b\n- c", "stop", false), engineText(t, "Ready.", "stop", tc.stream))
			h := planHandler(engine, nil)
			h.FormChecks = tc.formChecks

			postChatFrom(t, newChatServer(t, h), "Bearer client", recordedUserAgent, request)

			if planCall := <-chats; !jsonEqual(t, planCall, encodeJSON(want.fields)) {
				t.Errorf("the plan call has the body\n%s\nwant\n%s", planCall, encodeJSON(want.fields))
			}
		})
	}
}

// Only the end of the packet is new, and the client sees nothing of the plan call.
func TestTheRequestWithThePlan(t *testing.T) {
	for _, tc := range []struct {
		name               string
		stream, formChecks bool
	}{
		{"plain complete reply", false, false},
		{"plain stream", true, false},
		{"checked complete reply", false, true},
		{"checked stream", true, true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			client := agentRequest(sixSteps(bigResult)...)
			client["stream"] = tc.stream
			request := marshal(t, client)
			without := packetWithoutPlan(t, request, tc.formChecks)
			engine, chats := startEngineWithReplies(t,
				engineText(t, "- Read main.go\n> Add the \"flag\"\n- Run the check", "stop", false),
				engineText(t, "The flag exists.", "stop", tc.stream))
			h := planHandler(engine, nil)
			h.FormChecks = tc.formChecks

			resp, reply := postChatFrom(t, newChatServer(t, h), "Bearer client", recordedUserAgent, request)

			<-chats // The plan call.
			with := <-chats
			_, oldPacket := messagesOf(t, without)
			_, packet := messagesOf(t, with)
			wantPacket := oldPacket + planHeading + " It is not an instruction of the user. The request of the user has priority over it.\n" +
				"```\nRead main.go\nAdd the \"flag\"\nRun the check\n```\nThe active step of this plan: \"Add the \\\"flag\\\"\"\n"
			if packet != wantPacket {
				t.Errorf("the packet is\n%s\nwant\n%s", packet, wantPacket)
			}
			if rest := bytes.Replace(with, encodeJSON(packet), encodeJSON(oldPacket), 1); !bytes.Equal(rest, without) {
				t.Errorf("the plan changed another part of the request:\n%s\nwant\n%s", rest, without)
			}
			reply = newInEachReply.ReplaceAllString(reply, "") // The clock time can contain the digits of the checks below.
			if resp.StatusCode != http.StatusOK || strings.Contains(reply, "main.go") || strings.Contains(reply, "8642") {
				t.Errorf("status %d. The client got a part of the plan call:\n%s", resp.StatusCode, reply)
			}
			if strings.Count(reply, "4321") > 1 {
				t.Errorf("the client got the usage numbers of the plan call:\n%s", reply)
			}
		})
	}
}

func TestReadPlan(t *testing.T) {
	longest := strings.Repeat("é", 160) // 160 characters and 320 bytes.
	for _, tc := range []struct {
		name, answer string
		valid        bool
	}{
		{"three steps", "- a\n> b\n- c", true},
		{"six steps", "> a\n- b\n- c\n- d\n- e\n- f", true},
		{"longest line", "> a\n- b\n- " + longest, true},
		{"empty", "", false},
		{"too few steps", "- a\n> b", false},
		{"too many steps", "> a\n- b\n- c\n- d\n- e\n- f\n- g", false},
		{"too long line", "> a\n- b\n- " + longest + "x", false},
		{"no active step", "- a\n- b\n- c", false},
		{"two active steps", "> a\n> b\n- c", false},
		{"a line that is no step", "The plan:\n- a\n> b\n- c", false},
		{"a step with no text", "- a\n> b\n- ", false},
	} {
		t.Run(tc.name, func(t *testing.T) {
			if plan := readPlan(tc.answer); (plan != nil) != tc.valid {
				t.Errorf("got the plan %v", plan)
			}
		})
	}
}

// After an invalid answer, the engine gets the same bytes as with PlanElement off.
func TestInvalidPlanAnswerGivesThePacketWithoutAPlan(t *testing.T) {
	request := marshal(t, agentRequest(sixSteps(bigResult)...))
	without := packetWithoutPlan(t, request, false)
	const valid = "- a\n> b\n- c"
	withToolCall := repairMessage(fixedArgs)
	withToolCall.Content = new(string)
	*withToolCall.Content = valid

	for _, tc := range []struct{ name, answer string }{
		{"empty answer", engineText(t, "", "stop", false)},
		{"no active step", engineText(t, "- a\n- b\n- c", "stop", false)},
		{"cut by the output limit", engineText(t, valid, "length", false)},
		{"no text", engineWire(t, openai.AssistantReply{Role: "assistant"}, "stop", openai.Usage{}, false)},
		{"tool call", engineWire(t, withToolCall, "tool_calls", openai.Usage{}, false)},
		{"not JSON", "- a"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			engine, chats := startEngineWithReplies(t, tc.answer, engineText(t, "Ready.", "stop", false))
			dataDir := t.TempDir()
			var log bytes.Buffer
			h := planHandler(engine, session.NewStore(session.Options{DataDir: dataDir}))
			h.Logger = slog.New(slog.NewTextHandler(&log, nil))

			resp, reply := postChatFrom(t, newChatServer(t, h), "Bearer client", recordedUserAgent, request)

			if resp.StatusCode != http.StatusOK || !strings.Contains(reply, "Ready.") {
				t.Errorf("status %d, reply %s", resp.StatusCode, reply)
			}
			<-chats // The plan call.
			if sent := <-chats; !bytes.Equal(sent, without) {
				t.Errorf("the engine received\n%s\nwant\n%s", sent, without)
			}
			if !strings.Contains(log.String(), "outcome=invalid calls=1") {
				t.Errorf("the log:\n%s", log.String())
			}
			if plans, repairs := savedEvents(t, dataDir, session.Plan), savedEvents(t, dataDir, session.Repair); len(plans)+len(repairs) != 0 {
				t.Errorf("the session has the plans %v and the repairs %v", plans, repairs)
			}
		})
	}
}

// startEngineWithPlanFault gives the status to the plan call and a good reply to each other chat call.
func startEngineWithPlanFault(t *testing.T, status int) (*httptest.Server, <-chan []byte) {
	t.Helper()
	chats := make(chan []byte, 8)
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != chatPath {
			countTokensByByte(w, r)
			return
		}
		body, _ := io.ReadAll(r.Body)
		chats <- body
		if bytes.Contains(body, []byte("Write a short plan")) {
			w.WriteHeader(status)
			return
		}
		_, _ = io.WriteString(w, engineText(t, "Ready.", "stop", false))
	}))
	t.Cleanup(engine.Close)
	return engine, chats
}

func TestEngineFaultInThePlanCallGivesThePacketWithoutAPlan(t *testing.T) {
	request := marshal(t, agentRequest(sixSteps(bigResult)...))
	without := packetWithoutPlan(t, request, false)
	for _, tc := range []struct {
		status  int
		outcome string
	}{
		{http.StatusInternalServerError, "engine_rejected"},
		{http.StatusServiceUnavailable, "engine_unavailable"},
	} {
		t.Run(tc.outcome, func(t *testing.T) {
			engine, chats := startEngineWithPlanFault(t, tc.status)
			var log bytes.Buffer
			h := planHandler(engine, nil)
			h.Logger = slog.New(slog.NewTextHandler(&log, nil))

			resp, reply := postChatFrom(t, newChatServer(t, h), "Bearer client", recordedUserAgent, request)

			if resp.StatusCode != http.StatusOK || !strings.Contains(reply, "Ready.") {
				t.Errorf("status %d, reply %s", resp.StatusCode, reply)
			}
			<-chats // The plan call.
			if sent := <-chats; !bytes.Equal(sent, without) || len(chats) != 0 {
				t.Errorf("%d more chat calls. The engine received\n%s\nwant\n%s", len(chats), sent, without)
			}
			if !strings.Contains(log.String(), "outcome="+tc.outcome+" calls=1") {
				t.Errorf("the log does not have the outcome %q:\n%s", tc.outcome, log.String())
			}
		})
	}
}

func TestClientThatLeavesInThePlanCallCausesNoMoreEngineCalls(t *testing.T) {
	ctx, leave := context.WithCancel(t.Context())
	defer leave()
	var planCalls, callsAfter atomic.Int32
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if planCalls.Load() > 0 {
			callsAfter.Add(1)
		}
		if r.URL.Path != chatPath {
			countTokensByByte(w, r)
			return
		}
		_, _ = io.Copy(io.Discard, r.Body)
		planCalls.Add(1)
		leave()
		<-r.Context().Done()
	}))
	t.Cleanup(engine.Close)
	var log bytes.Buffer
	h := planHandler(engine, nil)
	h.Logger = slog.New(slog.NewTextHandler(&log, nil))
	server := newChatServer(t, h)
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, server.URL+chatPath, bytes.NewReader(marshal(t, agentRequest(sixSteps(bigResult)...))))
	if err != nil {
		t.Fatal(err)
	}
	req.Header.Set("Authorization", "Bearer client")
	req.Header.Set("User-Agent", recordedUserAgent)

	resp, err := server.Client().Do(req)
	if err == nil {
		_ = resp.Body.Close()
		t.Fatal("the client got a reply after it left")
	}

	server.Close() // Waits for the end of the request.
	if planCalls.Load() != 1 || callsAfter.Load() != 0 {
		t.Errorf("%d plan calls and %d engine calls after it", planCalls.Load(), callsAfter.Load())
	}
	if !strings.Contains(log.String(), "outcome=client_gone calls=1") {
		t.Errorf("the log:\n%s", log.String())
	}
}

func TestWhenTheEndpointMakesANewPlan(t *testing.T) {
	more := func(ids ...string) [][]any {
		steps := sixSteps(bigResult)
		for _, id := range ids {
			steps = append(steps, toolStep(id, "read", "path", id+".go", "Read file "+id+".go, lines 1-1\n1: x"))
		}
		return steps
	}
	for _, tc := range []struct {
		name    string
		steps   [][]any // The steps of the second request. The first request has the first six of them.
		newPlan bool
	}{
		{"the same request again", more(), false},
		{"four steps after the plan", more("s7", "s8", "s9", "s10"), false},
		{"five steps after the plan", more("s7", "s8", "s9", "s10", "s11"), true},
		{"a new message of the user", append(more(), []any{map[string]any{"role": "user", "content": "Also add a test."}}), true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			replies := []string{engineText(t, "- a\n> first plan\n- c", "stop", false), engineText(t, "Ready.", "stop", false)}
			wantStep := "first plan"
			if tc.newPlan {
				replies = append(replies, engineText(t, "- a\n> second plan\n- c", "stop", false))
				wantStep = "second plan"
			}
			replies = append(replies, engineText(t, "Ready.", "stop", false))
			engine, chats := startEngineWithReplies(t, replies...)
			server := newChatServer(t, planHandler(engine, nil))

			postChatFrom(t, server, "Bearer client", recordedUserAgent, marshal(t, agentRequest(tc.steps[:6]...)))
			postChatFrom(t, server, "Bearer client", recordedUserAgent, marshal(t, agentRequest(tc.steps...)))

			var last []byte
			for range replies {
				last = <-chats
			}
			if _, packet := messagesOf(t, last); !strings.HasSuffix(packet, "The active step of this plan: \""+wantStep+"\"\n") {
				t.Errorf("the packet does not end with the step %q:\n%s", wantStep, packet)
			}
		})
	}
}

func TestCompactionDoesNotCarryThePlanOver(t *testing.T) {
	system := map[string]any{"role": "system", "content": "help"}
	before := agentRequest(sixSteps(bigResult)...)
	summary := agentRequest(append(sixSteps(bigResult), []any{summaryPrompt})...)
	after := agentRequest(sixSteps(bigResult)...)
	after["messages"] = append([]any{system, checkpointRow(inventedSummary)}, after["messages"].([]any)[2:]...)
	engine, chats := startEngineWithReplies(t,
		engineText(t, "- a\n> first plan\n- c", "stop", false), engineText(t, "Working.", "stop", true),
		engineText(t, inventedSummary, "stop", true),
		engineText(t, "- a\n> second plan\n- c", "stop", false), engineText(t, "Ready.", "stop", true))
	h := planHandler(engine, session.NewStore(session.Options{DataDir: t.TempDir(), Compaction: profiles.Compaction}))
	h.CompactionPrompts = profiles.Compaction.SummaryPrompts
	server := newChatServer(t, h)

	for _, request := range []map[string]any{before, summary, after} {
		request["stream"] = true
		sendRecognized(t, server, marshal(t, request))
	}

	var last []byte
	for range 5 {
		last = <-chats
	}
	_, packet := messagesOf(t, last)
	if !strings.Contains(packet, "The user wrote:\n```\nhello\n```\n") {
		t.Errorf("the session store did not see the compaction:\n%s", packet)
	}
	if strings.Contains(packet, "first plan") || !strings.Contains(packet, "second plan") {
		t.Errorf("want only the second plan:\n%s", packet)
	}
}

// A repair is a second engine call for the same client request. It uses the plan again, and it does not repeat a failed plan call.
func TestARequestWithARepairHasOnePlanCall(t *testing.T) {
	for _, tc := range []struct {
		name, answer string
		hasPlan      bool
	}{
		{"valid plan", "- a\n> the only plan\n- c", true},
		{"invalid plan", "no plan", false},
	} {
		t.Run(tc.name, func(t *testing.T) {
			client := agentRequest(sixSteps(bigResult)...)
			client["stream"], client["tools"] = true, json.RawMessage(repairTools)
			engine, chats := startEngineWithReplies(t, engineText(t, tc.answer, "stop", false),
				engineWire(t, repairMessage(cutArgs), "length", openai.Usage{CompletionTokens: 5}, true),
				engineWire(t, repairMessage(fixedArgs), "tool_calls", openai.Usage{CompletionTokens: 5}, true))
			h := planHandler(engine, nil)
			h.FormChecks = true

			postChatFrom(t, newChatServer(t, h), "Bearer client", recordedUserAgent, marshal(t, client))

			<-chats
			_, first := messagesOf(t, <-chats)
			messages, repair := messagesOf(t, <-chats)
			if !strings.Contains(messages[len(messages)-1], "Correct only the failed form.") {
				t.Fatalf("the last call is not a repair:\n%s", messages[len(messages)-1])
			}
			if first == "" || repair != first || strings.Contains(repair, "the only plan") != tc.hasPlan {
				t.Errorf("the first call has the packet\n%s\nand the repair has\n%s", first, repair)
			}
		})
	}
}

func TestARetryAndARestartUseTheStoredPlan(t *testing.T) {
	request := marshal(t, agentRequest(sixSteps(bigResult)...))
	engine, chats := startEngineWithReplies(t, engineText(t, "- a\n> the only plan\n- c", "stop", false),
		engineText(t, "One.", "stop", false), engineText(t, "Two.", "stop", false), engineText(t, "Three.", "stop", false))
	dataDir := t.TempDir()
	server := newChatServer(t, planHandler(engine, session.NewStore(session.Options{DataDir: dataDir})))
	restarted := newChatServer(t, planHandler(engine, session.NewStore(session.Options{DataDir: dataDir})))

	postChatFrom(t, server, "Bearer client", recordedUserAgent, request)
	postChatFrom(t, server, "Bearer client", recordedUserAgent, request)
	postChatFrom(t, restarted, "Bearer client", recordedUserAgent, request)

	<-chats
	first, retry, afterRestart := <-chats, <-chats, <-chats
	if !bytes.Contains(first, []byte("the only plan")) || !bytes.Equal(retry, first) || !bytes.Equal(afterRestart, first) {
		t.Errorf("the engine received\n%s\nthen\n%s\nand after the restart\n%s", first, retry, afterRestart)
	}
}

func TestAForkGetsNoPlanFromAfterItsStart(t *testing.T) {
	steps := sixSteps(bigResult)
	fork := sixSteps(bigResult)
	fork[5] = toolStep("call_other", "read", "path", "other.go", "Read file other.go, lines 1-1\n1: other")
	engine, chats := startEngineWithReplies(t,
		engineText(t, "- a\n> plan of the first path\n- c", "stop", false), engineText(t, "Ready.", "stop", false),
		engineText(t, "- a\n> plan of the fork\n- c", "stop", false), engineText(t, "Ready.", "stop", false))
	server := newChatServer(t, planHandler(engine, nil))

	postChatFrom(t, server, "Bearer client", recordedUserAgent, marshal(t, agentRequest(steps...)))
	postChatFrom(t, server, "Bearer client", recordedUserAgent, marshal(t, agentRequest(fork...)))

	<-chats
	<-chats
	<-chats
	_, packet := messagesOf(t, <-chats)
	if strings.Contains(packet, "plan of the first path") || !strings.Contains(packet, "plan of the fork") {
		t.Errorf("the packet of the fork is\n%s", packet)
	}
}

func TestWithoutTheSessionStoreThereIsNoPlanCall(t *testing.T) {
	request := marshal(t, agentRequest(sixSteps(bigResult)...))
	engine, chats := startEngineWithReplies(t, engineText(t, "Ready.", "stop", false))
	var log bytes.Buffer
	h := planHandler(engine, session.NewStore(session.Options{Disabled: true}))
	h.Logger = slog.New(slog.NewTextHandler(&log, nil))

	postChatFrom(t, newChatServer(t, h), "Bearer client", recordedUserAgent, request)

	if sent, want := <-chats, packetWithoutPlan(t, request, false); !bytes.Equal(sent, want) {
		t.Errorf("the engine received\n%s\nwant\n%s", sent, want)
	}
	if !strings.Contains(log.String(), "stage=plan_element") || !strings.Contains(log.String(), "outcome=store_off calls=0") {
		t.Errorf("the log:\n%s", log.String())
	}
}

// The packet has one file copy and fits. The plan does not fit, so the plan leaves and the copy stays.
func TestAPlanThatDoesNotFitLeavesThePacket(t *testing.T) {
	requestWithCopy := func(size int) []byte {
		steps := sixSteps("1: " + strings.Repeat("a", size))
		steps[0] = toolStep("call_1", "read", "path", "a.txt", "Read file a.txt, lines 1-1\n1: "+strings.Repeat("a", size))
		return marshal(t, agentRequest(append([][]any{toolStep("call_0", "shell", "command", "make old", bigResult)}, steps...)...))
	}
	room := compiledPromptTokens - len(packetWithoutPlan(t, requestWithCopy(5000), false))
	request := requestWithCopy(5000 + room - 10) // The packet has 10 free tokens.
	without := packetWithoutPlan(t, request, false)
	if len(without) != compiledPromptTokens-10 {
		t.Fatalf("the packet has %d tokens", len(without))
	}
	engine, chats := startEngineWithReplies(t, engineText(t, "- a\n> b\n- c", "stop", false), engineText(t, "Ready.", "stop", false))
	var log bytes.Buffer
	h := planHandler(engine, nil)
	h.Logger = slog.New(slog.NewTextHandler(&log, nil))

	postChatFrom(t, newChatServer(t, h), "Bearer client", recordedUserAgent, request)

	<-chats
	if sent := <-chats; !bytes.Equal(sent, without) {
		t.Errorf("the engine received\n%s\nwant\n%s", sent, without)
	}
	if !strings.Contains(log.String(), "stage=plan_element") || !strings.Contains(log.String(), "outcome=too_large calls=1") {
		t.Errorf("the log:\n%s", log.String())
	}
}

func TestPlanElementAndEvidenceChainActTogether(t *testing.T) {
	steps := sixSteps(bigResult)
	steps[5] = toolStep("call_6", "edit", "path", "f.go", "Edit applied successfully.")
	engine, chats := startEngineWithReplies(t, engineText(t, "- a\n> b\n- c", "stop", false), engineText(t, "Ready.", "stop", false))
	h := planHandler(engine, nil)
	h.EvidenceChain = true

	resp, reply := postChatFrom(t, newChatServer(t, h), "Bearer client", recordedUserAgent, marshal(t, agentRequest(steps...)))

	<-chats
	messages, packet := messagesOf(t, <-chats)
	if !strings.Contains(packet, planHeading) || !strings.Contains(messages[len(messages)-1], "Work state of this turn") {
		t.Errorf("want a plan in the packet and the work state in the last message:\n%s", strings.Join(messages, "\n"))
	}
	if resp.StatusCode != http.StatusOK || !strings.Contains(reply, "Ready.") {
		t.Errorf("status %d, reply %s", resp.StatusCode, reply)
	}
}

func TestThePlanComesAfterTheTaskCards(t *testing.T) {
	engine, chats := startEngineWithReplies(t, engineText(t, "- a\n> b\n- c", "stop", false), engineText(t, "Ready.", "stop", false))
	h := planHandler(engine, nil)
	h.SessionScope = true

	postChatFrom(t, newChatServer(t, h), "Bearer client", recordedUserAgent, marshal(t, agentRequest(secondTask()...)))

	_, withoutPlan := messagesOf(t, <-chats) // The plan call.
	_, withPlan := messagesOf(t, <-chats)
	if !strings.Contains(withoutPlan, "The work for that message, as the messages") {
		t.Errorf("the packet has no task card:\n%s", withoutPlan)
	}
	section, found := strings.CutPrefix(withPlan, withoutPlan)
	if !found || !strings.HasPrefix(section, planHeading) {
		t.Errorf("want the same packet and then the plan:\n%s", withPlan)
	}
}

func TestPlanLogHoldsOnlyNumbers(t *testing.T) {
	engine, _ := startEngineWithReplies(t, engineText(t, "- a\n> private-step\n- c", "stop", false), engineText(t, "Ready.", "stop", false))
	var log bytes.Buffer
	h := planHandler(engine, nil)
	h.Logger = slog.New(slog.NewTextHandler(logsafe.Writer{W: &log}, nil))

	postChatFrom(t, newChatServer(t, h), "Bearer client", recordedUserAgent, marshal(t, agentRequest(sixSteps(bigResult)...)))

	want := regexp.MustCompile(`msg="chat request" request_id=\S+ stage=plan_element duration_ms=\d+ outcome=made calls=1 age=0 sent=[1-9]\d+ generated=4321\n`)
	if len(want.FindAllString(log.String(), -1)) != 1 || strings.Contains(log.String(), "private-step") {
		t.Errorf("want one line of the plan with no text of the model:\n%s", log.String())
	}
}
