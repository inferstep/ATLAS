package endpoint

import (
	"fmt"
	"net/http"
	"reflect"
	"regexp"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/wire"
)

const failedTestResult = "E   assert '4' == 15\n1 failed in 0.02s\n\nExit code: 1"

// versionOfTotal gives the file that the client wrote before failed test number.
func versionOfTotal(number int) string { return fmt.Sprintf("# version %d\n%s", number, modelTotal) }

// failedTests gives the messages of a client that wrote total.py and then ran a failing test, count times.
func failedTests(count int) []map[string]any {
	var messages []map[string]any
	for number := 1; number <= count; number++ {
		write, test := fmt.Sprintf("write_%d", number), fmt.Sprintf("test_%d", number)
		messages = append(messages,
			map[string]any{"role": "assistant", "content": nil, "tool_calls": []openai.ToolCall{
				toolCall(write, "write", map[string]string{"path": "total.py", "content": versionOfTotal(number)})}},
			map[string]any{"role": "tool", "tool_call_id": write, "content": "Wrote file successfully: total.py"},
			map[string]any{"role": "assistant", "content": nil, "tool_calls": []openai.ToolCall{
				toolCall(test, "shell", map[string]string{"command": "pytest"})}},
			map[string]any{"role": "tool", "tool_call_id": test, "content": failedTestResult})
	}
	return messages
}

// chainRoute gives the route with the evidence chain on, a model that gives reply, and the service.
func chainRoute(t *testing.T, limits wire.V3Limits, service *standInService, reply openai.AssistantReply, stream bool) *formExchange {
	t.Helper()
	h := ChatCompletions{FormChecks: true, EvidenceChain: true, V3URL: service.url, V3Limits: limits}
	return switchedRoute(t, h, func(int, *http.Request) (*http.Response, error) {
		return wireResponse(200, engineWire(t, reply, "tool_calls", openai.Usage{PromptTokens: 9, CompletionTokens: 4}, stream)), nil
	})
}

func TestEvidenceChainFollowsItsStages(t *testing.T) {
	for failed, wantStage := range []string{"", "pr_cot", "refinement", "pr_cot", "refinement", "pr_cot", ""} {
		t.Run(fmt.Sprintf("%d failed checks", failed), func(t *testing.T) {
			service := newStandInService(t, newFile(serviceTotal))
			x := chainRoute(t, wire.V3Limits{ModelCalls: 40, Candidates: 6, Repairs: 2}, service, modelWrite, false)

			w := x.post(recordedRequest(t, 2, false, failedTests(failed)...)) // The first 2 messages are the system text and the task.

			got := readClient(t, w.Body.String(), false).message.ToolCalls
			if wantStage == "" {
				if len(service.requests) != 0 || !sameCalls(t, got, modelWrite.ToolCalls) {
					t.Errorf("the service got %d requests and the client %+v, want no request and the reply of the model", len(service.requests), got)
				}
				return
			}
			if len(service.requests) != 1 {
				t.Fatalf("the service got %d requests, want 1", len(service.requests))
			}
			sent := service.requests[0]
			if sent.FirstReply != nil || sent.Turn == nil || sent.Turn.StartStage != wantStage || len(sent.Turn.Failures) != failed {
				t.Fatalf("the service got first reply %+v and turn %+v, want the stage %s", sent.FirstReply, sent.Turn, wantStage)
			}
			for i, failure := range sent.Turn.Failures {
				if want := (wire.V3Failure{Code: versionOfTotal(i + 1), Error: failedTestResult}); failure != want {
					t.Errorf("failure %d is %+v, want %+v", i+1, failure, want)
				}
			}
			if argumentsOf(t, got[0])["content"] != serviceTotal {
				t.Errorf("client got %+v, want the file of the service", got)
			}
		})
	}
}

// One client request has at most two repairs, and the code changes of one reply share them.
func TestEvidenceChainLimitsTheRepairs(t *testing.T) {
	total := toolCall("call_1", "write", map[string]string{"path": "total.py", "content": modelTotal})
	reader := toolCall("call_2", "write", map[string]string{"path": "reader.py", "content": modelTotal})
	// A test failed after the client wrote both files.
	wroteReader := map[string]any{"role": "assistant", "content": nil, "tool_calls": []openai.ToolCall{reader}}
	readerResult := map[string]any{"role": "tool", "tool_call_id": "call_2", "content": "Wrote file successfully: reader.py"}
	messages := append([]map[string]any{wroteReader, readerResult}, failedTests(1)...)
	for _, tc := range []struct {
		setting int
		calls   []openai.ToolCall
		want    []int // The repairs of each request to the service.
	}{
		{5, []openai.ToolCall{total}, []int{2}},
		{2, []openai.ToolCall{total}, []int{2}},
		{1, []openai.ToolCall{total}, []int{1}},
		{5, []openai.ToolCall{total, reader}, []int{1, 1}},
		{1, []openai.ToolCall{total, reader}, []int{1, 0}},
	} {
		service := newStandInService(t, newFile(serviceTotal))
		limits := wire.V3Limits{ModelCalls: 40, Candidates: 6, Repairs: tc.setting}
		x := chainRoute(t, limits, service, openai.AssistantReply{Role: "assistant", ToolCalls: tc.calls}, false)

		x.post(recordedRequest(t, 2, false, messages...))

		var got []int
		for _, request := range service.requests {
			got = append(got, request.Limits.Repairs)
		}
		if !reflect.DeepEqual(got, tc.want) {
			t.Errorf("ATLAS_V3_REPAIRS=%d and %d code changes: the requests have the repairs %v, want %v", tc.setting, len(tc.calls), got, tc.want)
		}
	}
}

// The client gets the reply of the model when the service fails or gives no code that the client can use.
func TestEvidenceChainKeepsTheReplyOfTheModel(t *testing.T) {
	for name, answer := range map[string]func(int, http.ResponseWriter){
		"the service gives an error":     refuse,
		"the reply of the service stops": stopReply,
		"code that is not valid": func(_ int, w http.ResponseWriter) {
			sendResult(w, wire.V3GenerateResponse{Code: "def broken(:\n", Passed: false, PhaseSolved: "pr_cot"})
		},
		"no code": func(_ int, w http.ResponseWriter) {
			sendResult(w, wire.V3GenerateResponse{PhaseSolved: "no_replacement"})
		},
	} {
		eachWireFormat(t, func(t *testing.T, stream bool) {
			service := newStandInService(t, answer)
			x := chainRoute(t, wire.V3Limits{ModelCalls: 40, Candidates: 6, Repairs: 2}, service, modelWrite, stream)

			w := x.post(recordedRequest(t, 2, stream, failedTests(1)...))

			got := readClient(t, w.Body.String(), stream)
			if w.Code != 200 || got.failure != "" || !sameCalls(t, got.message.ToolCalls, modelWrite.ToolCalls) {
				t.Errorf("%s: client got %d %q %+v, want the write of the model", name, w.Code, got.failure, got.message.ToolCalls)
			}
			if len(service.requests) != 1 {
				t.Errorf("%s: the service got %d requests, want 1", name, len(service.requests))
			}
		})
	}
	eachWireFormat(t, func(t *testing.T, stream bool) {
		x := chainRoute(t, wire.V3Limits{ModelCalls: 40, Candidates: 6, Repairs: 2},
			&standInService{url: "http://127.0.0.1:1"}, modelWrite, stream) // No service listens on port 1.

		w := x.post(recordedRequest(t, 2, stream, failedTests(1)...))

		got := readClient(t, w.Body.String(), stream)
		if w.Code != 200 || got.failure != "" || !sameCalls(t, got.message.ToolCalls, modelWrite.ToolCalls) {
			t.Errorf("no service: client got %d %q %+v, want the write of the model", w.Code, got.failure, got.message.ToolCalls)
		}
		if !strings.Contains(x.log.String(), `"outcome":"service_failed"`) {
			t.Errorf("the log has no failure of the service:\n%s", x.log.String())
		}
	})
}

// newInEachReply finds the identifier and the time that ATLAS makes for each reply.
var newInEachReply = regexp.MustCompile(`"id":"chatcmpl-[A-Z0-9]+"|"created":[0-9]+`)

// With the switch off, a failed test changes no byte for the engine or the client, and the service gets no request.
func TestEvidenceChainOffAfterAFailedCheck(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		service := newStandInService(t, newFile(serviceTotal))
		body := recordedRequest(t, 2, stream, failedTests(1)...)
		post := func(h ChatCompletions) (client string, engine []byte) {
			x := switchedRoute(t, h, func(int, *http.Request) (*http.Response, error) {
				return wireResponse(200, engineWire(t, modelWrite, "tool_calls", openai.Usage{PromptTokens: 9, CompletionTokens: 4}, stream)), nil
			})
			client = newInEachReply.ReplaceAllString(x.post(body).Body.String(), "")
			return client, x.generations[0]
		}

		wantClient, wantEngine := post(ChatCompletions{FormChecks: true})
		gotClient, gotEngine := post(ChatCompletions{FormChecks: true, V3URL: service.url, V3Limits: wire.V3Limits{Repairs: 2}})

		if gotClient != wantClient || string(gotEngine) != string(wantEngine) || len(service.requests) != 0 {
			t.Errorf("client got %q, want %q; engine got %s, want %s; the service got %d requests, want 0",
				gotClient, wantClient, gotEngine, wantEngine, len(service.requests))
		}
	})
}
