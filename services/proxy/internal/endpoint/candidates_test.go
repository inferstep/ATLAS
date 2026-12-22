package endpoint

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"maps"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"reflect"
	"slices"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/itigges22/atlas-proxy/internal/events"
	"github.com/itigges22/atlas-proxy/internal/logsafe"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/internal/wire"
)

// The recorded turn: the task is total.py, and six check runs of total.py fail (positions.json).
const failedRuns = "../../../../tests/conformance/opencode/2.2.7-failed-runs/17.json"

// The first write of the recorded turn.
const recordedTotal = "print(sum(open(\"numbers.txt\")))\n"

// modelTotal is the file that the model of a test gives. It has 10 lines, because the candidates package
// sends no smaller file to the service. serviceTotal is the file that the service of a test gives.
const modelTotal = `import sys


def read_numbers(path):
    numbers = []
    for line in open(path):
        numbers.append(line)
    return numbers


print(sum(read_numbers("numbers.txt")))
`

var (
	serviceTotal = strings.Replace(modelTotal, "append(line)", "append(int(line))", 1)
	// editOfModel is an edit that the model of a test gives for modelTotal. editedTotal is the file that it leaves.
	editOfModel = map[string]string{"path": "total.py", "oldString": "append(line)", "newString": "append(float(line))"}
	editedTotal = strings.Replace(modelTotal, "append(line)", "append(float(line))", 1)
)

// wroteTotal gives the two messages of a write of total.py that the client did.
func wroteTotal(content string) []map[string]any {
	return []map[string]any{
		{"role": "assistant", "content": nil, "tool_calls": []openai.ToolCall{
			toolCall("call_before", "write", map[string]string{"path": "total.py", "content": content})}},
		{"role": "tool", "tool_call_id": "call_before", "content": "Wrote file successfully: total.py"},
	}
}

// recordedRequest gives the recorded request with only its first messages, and then the messages of more.
func recordedRequest(t *testing.T, messages int, stream bool, more ...map[string]any) []byte {
	t.Helper()
	data, err := os.ReadFile(failedRuns)
	if err != nil {
		t.Fatal(err)
	}
	var request map[string]any
	if err := json.Unmarshal(data, &request); err != nil {
		t.Fatal(err)
	}
	kept := request["messages"].([]any)[:messages]
	for _, message := range more {
		kept = append(kept, message)
	}
	request["messages"] = kept
	request["stream"] = stream
	return wireJSON(t, request)
}

func toolCall(id, name string, arguments map[string]string) openai.ToolCall {
	data, _ := json.Marshal(arguments)
	return openai.ToolCall{ID: id, Type: "function", Function: openai.FunctionCall{Name: name, Arguments: string(data)}}
}

func argumentsOf(t *testing.T, call openai.ToolCall) map[string]string {
	t.Helper()
	var arguments map[string]string
	if err := json.Unmarshal([]byte(call.Function.Arguments), &arguments); err != nil {
		t.Fatal(err)
	}
	return arguments
}

// sameCalls tells if the calls are equal in order, ID, name and arguments. The order of the argument keys is free.
func sameCalls(t *testing.T, got, want []openai.ToolCall) bool {
	t.Helper()
	if len(got) != len(want) {
		return false
	}
	for i := range got {
		if got[i].ID != want[i].ID || got[i].Type != want[i].Type || got[i].Function.Name != want[i].Function.Name ||
			!reflect.DeepEqual(argumentsOf(t, got[i]), argumentsOf(t, want[i])) {
			return false
		}
	}
	return true
}

// standInService is the V3 service of a test. It keeps each request that it gets.
type standInService struct {
	url      string
	mu       sync.Mutex
	requests []wire.V3GenerateRequest
}

// newStandInService starts a service that answers request number n, from 1, with answer(n, w).
func newStandInService(t *testing.T, answer func(n int, w http.ResponseWriter)) *standInService {
	t.Helper()
	service := &standInService{}
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var request wire.V3GenerateRequest
		if r.URL.Path != "/v3/generate" || json.NewDecoder(r.Body).Decode(&request) != nil {
			t.Error("the service got a request that is not a /v3/generate request")
		}
		service.mu.Lock()
		service.requests = append(service.requests, request)
		n := len(service.requests)
		service.mu.Unlock()
		answer(n, w)
	}))
	t.Cleanup(server.Close)
	service.url = server.URL
	return service
}

// sendResult writes the event stream of a V3 result.
func sendResult(w http.ResponseWriter, result wire.V3GenerateResponse) {
	data, _ := json.Marshal(result)
	fmt.Fprintf(w, "data: {\"stage\":\"probe\",\"detail\":\"working\"}\n\nevent: result\ndata: %s\n\ndata: [DONE]\n\n", data)
}

// newFile gives an answer of the service: a passed result with this file.
func newFile(code string) func(int, http.ResponseWriter) {
	return func(_ int, w http.ResponseWriter) {
		sendResult(w, wire.V3GenerateResponse{Code: code, Passed: true, PhaseSolved: "phase3"})
	}
}

// refuse is an answer of the service: no result, status 503.
func refuse(_ int, w http.ResponseWriter) { http.Error(w, "busy", http.StatusServiceUnavailable) }

// stopReply is an answer of the service: the event stream starts and ends without a result.
func stopReply(_ int, w http.ResponseWriter) {
	fmt.Fprint(w, "data: {\"stage\":\"probe\",\"detail\":\"working\"}\n\n")
}

// candidateRoute gives the route with the candidates on, a model that gives reply, and the service.
func candidateRoute(t *testing.T, h ChatCompletions, service *standInService, reply openai.AssistantReply, stream bool) *formExchange {
	t.Helper()
	h.FormChecks, h.Candidates, h.V3URL = true, true, service.url
	return switchedRoute(t, h, func(int, *http.Request) (*http.Response, error) {
		return wireResponse(200, engineWire(t, reply, "tool_calls", openai.Usage{PromptTokens: 9, CompletionTokens: 4}, stream)), nil
	})
}

func eachWireFormat(t *testing.T, test func(t *testing.T, stream bool)) {
	for _, stream := range []bool{false, true} {
		t.Run("stream="+strconv.FormatBool(stream), func(t *testing.T) { test(t, stream) })
	}
}

func TestCandidatesReplaceAWriteWithTheFileOfTheService(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		service := newStandInService(t, newFile(serviceTotal))
		reply := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
			toolCall("call_1", "write", map[string]string{"path": "total.py", "content": modelTotal})}}
		limits := wire.V3Limits{ModelCalls: 40, Candidates: 6, Repairs: 2}
		x := candidateRoute(t, ChatCompletions{V3Limits: limits}, service, reply, stream)

		// After 4 messages the client has read numbers.txt, and no check run failed.
		w := x.post(recordedRequest(t, 4, stream))

		got := readClient(t, w.Body.String(), stream)
		want := []openai.ToolCall{toolCall("call_1", "write", map[string]string{"path": "total.py", "content": serviceTotal})}
		if w.Code != 200 || got.finish != "tool_calls" || !sameCalls(t, got.message.ToolCalls, want) {
			t.Errorf("client got %d %s %+v, want %+v", w.Code, got.finish, got.message.ToolCalls, want)
		}
		if len(x.generations) != 1 || len(service.requests) != 1 {
			t.Fatalf("got %d model calls and %d service requests, want 1 and 1", len(x.generations), len(service.requests))
		}
		sent := service.requests[0]
		wantFirst := &wire.V3FirstReply{Code: modelTotal, GatesPassed: true}
		if sent.FilePath != "total.py" || !reflect.DeepEqual(sent.FirstReply, wantFirst) || sent.Turn != nil ||
			!reflect.DeepEqual(sent.Limits, &limits) || !strings.HasPrefix(sent.UserMessage, "Write total.py") ||
			sent.ProjectContext["numbers.txt"] != "4\n5\n6" {
			t.Errorf("the service got %+v, first reply %+v", sent, sent.FirstReply)
		}
		if !strings.Contains(x.log.String(), `"stage":"candidates"`) || !strings.Contains(x.log.String(), `"outcome":"replaced"`) {
			t.Errorf("the log has no record of the replacement:\n%s", x.log.String())
		}
	})
}

func TestCandidatesReplaceAnEditWithAnEditThatGivesTheFileOfTheService(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		service := newStandInService(t, newFile(serviceTotal))
		reply := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{toolCall("call_1", "edit", editOfModel)}}
		x := candidateRoute(t, ChatCompletions{}, service, reply, stream)

		// The client wrote total.py, so the text that the edit changes is known.
		w := x.post(recordedRequest(t, 4, stream, wroteTotal(modelTotal)...))

		got := readClient(t, w.Body.String(), stream)
		if w.Code != 200 || len(got.message.ToolCalls) != 1 || len(service.requests) != 1 {
			t.Fatalf("client got %d %+v, the service got %d requests", w.Code, got.message.ToolCalls, len(service.requests))
		}
		call, edit := got.message.ToolCalls[0], argumentsOf(t, got.message.ToolCalls[0])
		if call.ID != "call_1" || call.Function.Name != "edit" || edit["path"] != "total.py" ||
			strings.Count(modelTotal, edit["oldString"]) != 1 ||
			strings.Replace(modelTotal, edit["oldString"], edit["newString"], 1) != serviceTotal {
			t.Errorf("the edit %+v does not change the file of the client into the file of the service", call)
		}
		if sent := service.requests[0]; sent.BaselineCode != modelTotal || sent.FirstReply == nil || sent.FirstReply.Code != editedTotal {
			t.Errorf("the service got baseline %q and first reply %+v", sent.BaselineCode, sent.FirstReply)
		}
	})
}

// Each row is a reply that the service must not see, or a switch position that sends nothing.
// The client gets the reply of the model.
func TestCandidatesSendNoRequestToTheService(t *testing.T) {
	text := "The sum is 15."
	calls := func(name string, arguments map[string]string) openai.AssistantReply {
		return openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{toolCall("call_1", name, arguments)}}
	}
	write := calls("write", map[string]string{"path": "total.py", "content": modelTotal})
	on := ChatCompletions{FormChecks: true, Candidates: true}
	for name, tc := range map[string]struct {
		switches ChatCompletions
		reply    openai.AssistantReply
	}{
		"text":                       {on, openai.AssistantReply{Role: "assistant", Content: &text}},
		"another tool":               {on, calls("read", map[string]string{"path": "total.py"})},
		"a code file under 10 lines": {on, calls("write", map[string]string{"path": "total.py", "content": recordedTotal})},
		"a file that is not code":    {on, calls("write", map[string]string{"path": "notes.md", "content": modelTotal})},
		"an edit of unknown text":    {on, calls("edit", editOfModel)},
		"the switch is off":          {ChatCompletions{FormChecks: true}, write},
		"the form checks are off":    {ChatCompletions{Candidates: true}, write}, // Level 0: the reply of the engine goes to the client as it is
	} {
		eachWireFormat(t, func(t *testing.T, stream bool) {
			service := newStandInService(t, newFile(serviceTotal))
			tc.switches.V3URL = service.url
			x := switchedRoute(t, tc.switches, func(int, *http.Request) (*http.Response, error) {
				return wireResponse(200, engineWire(t, tc.reply, "tool_calls", openai.Usage{PromptTokens: 9, CompletionTokens: 4}, stream)), nil
			})

			w := x.post(recordedRequest(t, 4, stream))

			got := readClient(t, w.Body.String(), stream)
			if w.Code != 200 || !sameCalls(t, got.message.ToolCalls, tc.reply.ToolCalls) ||
				!reflect.DeepEqual(got.message.Content, tc.reply.Content) {
				t.Errorf("%s: client got %d %+v, want the reply of the model", name, w.Code, got.message)
			}
			if len(service.requests) != 0 {
				t.Errorf("%s: the service got %d requests, want 0", name, len(service.requests))
			}
		})
	}
}

// Two code files and another call in one reply. Each call keeps its place, its ID, its name and its path.
// The second request has the first file as the client gets it, and the two requests share the model calls.
func TestCandidatesFollowTheCallsOfAReplyInTheirOrder(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		modelReader, serviceReader := "# reader\n"+modelTotal, "# reader\n"+serviceTotal
		service := newStandInService(t, func(n int, w http.ResponseWriter) {
			sendResult(w, wire.V3GenerateResponse{Code: []string{serviceReader, serviceTotal}[n-1], Passed: true, PhaseSolved: "phase3"})
		})
		reply := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
			toolCall("call_a", "write", map[string]string{"path": "reader.py", "content": modelReader}),
			toolCall("call_b", "read", map[string]string{"path": "numbers.txt"}),
			toolCall("call_c", "write", map[string]string{"path": "total.py", "content": modelTotal}),
		}}
		x := candidateRoute(t, ChatCompletions{V3Limits: wire.V3Limits{ModelCalls: 30, Candidates: 6, Repairs: 2}}, service, reply, stream)

		w := x.post(recordedRequest(t, 4, stream))

		got := readClient(t, w.Body.String(), stream)
		want := []openai.ToolCall{
			toolCall("call_a", "write", map[string]string{"path": "reader.py", "content": serviceReader}),
			reply.ToolCalls[1],
			toolCall("call_c", "write", map[string]string{"path": "total.py", "content": serviceTotal}),
		}
		if w.Code != 200 || !sameCalls(t, got.message.ToolCalls, want) {
			t.Errorf("client got %d %+v, want %+v", w.Code, got.message.ToolCalls, want)
		}
		if len(service.requests) != 2 {
			t.Fatalf("the service got %d requests, want 2", len(service.requests))
		}
		first, second := service.requests[0], service.requests[1]
		if first.FilePath != "reader.py" || second.FilePath != "total.py" || second.ProjectContext["reader.py"] != serviceReader {
			t.Errorf("requests for %q and %q, the second with reader.py %q", first.FilePath, second.FilePath, second.ProjectContext["reader.py"])
		}
		if first.Limits.ModelCalls != 15 || second.Limits.ModelCalls != 15 {
			t.Errorf("model calls %d and %d, want 15 and 15 of the 30", first.Limits.ModelCalls, second.Limits.ModelCalls)
		}
	})
}

// A write and then an edit of the same file. The service gets only the edit, on the text that the write leaves.
// The write stays as the model gave it, because the edit starts from its text.
func TestCandidatesGiveALaterEditTheTextOfAnEarlierWrite(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		service := newStandInService(t, newFile(serviceTotal))
		reply := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
			toolCall("call_a", "write", map[string]string{"path": "total.py", "content": modelTotal}),
			toolCall("call_b", "edit", editOfModel),
		}}
		x := candidateRoute(t, ChatCompletions{}, service, reply, stream)

		w := x.post(recordedRequest(t, 4, stream))

		got := readClient(t, w.Body.String(), stream)
		if w.Code != 200 || len(got.message.ToolCalls) != 2 || len(service.requests) != 1 {
			t.Fatalf("client got %d %+v, the service got %d requests", w.Code, got.message.ToolCalls, len(service.requests))
		}
		edit := argumentsOf(t, got.message.ToolCalls[1])
		if !reflect.DeepEqual(got.message.ToolCalls[0], reply.ToolCalls[0]) || got.message.ToolCalls[1].ID != "call_b" ||
			strings.Replace(modelTotal, edit["oldString"], edit["newString"], 1) != serviceTotal {
			t.Errorf("client got %+v, want the write of the model and an edit that gives %q", got.message.ToolCalls, serviceTotal)
		}
		if sent := service.requests[0]; sent.BaselineCode != modelTotal || sent.FirstReply.Code != editedTotal {
			t.Errorf("the service got baseline %q and first reply %+v", sent.BaselineCode, sent.FirstReply)
		}
	})
}

// Each row is an answer of the service that must not change the reply. The chat request stays successful.
func TestCandidatesKeepTheReplyOfTheModel(t *testing.T) {
	for name, answer := range map[string]func(int, http.ResponseWriter){
		"the service refuses":            refuse,
		"the reply of the service stops": stopReply,
		"no replacement": func(_ int, w http.ResponseWriter) {
			sendResult(w, wire.V3GenerateResponse{PhaseSolved: "no_replacement"})
		},
		"no replacement with the old file": func(_ int, w http.ResponseWriter) {
			sendResult(w, wire.V3GenerateResponse{Code: modelTotal, Passed: true, PhaseSolved: "no_replacement"})
		},
		"the first reply comes back": func(_ int, w http.ResponseWriter) {
			sendResult(w, wire.V3GenerateResponse{Code: editedTotal, Passed: true, PhaseSolved: "first_reply"})
		},
		// The edit tool of this test takes a newString of 60 characters or fewer.
		"a file that the tool does not accept": newFile(strings.Repeat("# a long line\n", 12) + "print(15)\n"),
	} {
		eachWireFormat(t, func(t *testing.T, stream bool) {
			service := newStandInService(t, answer)
			reply := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{toolCall("call_1", "edit", editOfModel)}}
			x := candidateRoute(t, ChatCompletions{}, service, reply, stream)
			body := strings.Replace(string(recordedRequest(t, 4, stream, wroteTotal(modelTotal)...)),
				`"description":"Text to replace oldString with (must differ from oldString)"`,
				`"description":"Text to replace oldString with (must differ from oldString)","maxLength":60`, 1)

			w := x.post([]byte(body))

			got := readClient(t, w.Body.String(), stream)
			if w.Code != 200 || got.failure != "" || !sameCalls(t, got.message.ToolCalls, reply.ToolCalls) {
				t.Errorf("%s: client got %d %q %+v, want the edit of the model", name, w.Code, got.failure, got.message.ToolCalls)
			}
			if !strings.Contains(body, `"maxLength":60`) || len(service.requests) != 1 {
				t.Errorf("%s: the service got %d requests, want 1", name, len(service.requests))
			}
		})
	}
}

// A failure of the service moves the request from Level 2 to Level 1: the client gets the write of the model,
// which passed the Level 1 checks, and /events gets one level_down. No other row gives a level_down.
func TestCandidatesReportOneLevelDownWhenTheServiceFails(t *testing.T) {
	serviceWrite := []openai.ToolCall{toolCall("call_1", "write", map[string]string{"path": "total.py", "content": serviceTotal})}
	for name, tc := range map[string]struct {
		candidates bool
		answer     func(int, http.ResponseWriter)
		wantCalls  []openai.ToolCall
		wantDowns  int
	}{
		"the service refuses":            {true, refuse, modelWrite.ToolCalls, 1},
		"the reply of the service stops": {true, stopReply, modelWrite.ToolCalls, 1},
		"the service answers":            {true, newFile(serviceTotal), serviceWrite, 0},
		"the switch is off":              {false, refuse, modelWrite.ToolCalls, 0},
	} {
		eachWireFormat(t, func(t *testing.T, stream bool) {
			service := newStandInService(t, tc.answer)
			h := ChatCompletions{FormChecks: true, Candidates: tc.candidates, V3URL: service.url}
			x := switchedRoute(t, h, func(int, *http.Request) (*http.Response, error) {
				return wireResponse(200, engineWire(t, modelWrite, "tool_calls", openai.Usage{PromptTokens: 9, CompletionTokens: 4}, stream)), nil
			})
			sub := events.Default.Subscribe()
			defer events.Default.Unsubscribe(sub)

			w := x.post(recordedRequest(t, 4, stream))

			got := readClient(t, w.Body.String(), stream)
			if w.Code != 200 || got.failure != "" || !sameCalls(t, got.message.ToolCalls, tc.wantCalls) {
				t.Errorf("%s: client got %d %q %+v, want %+v", name, w.Code, got.failure, got.message.ToolCalls, tc.wantCalls)
			}
			// drainEvents checks each event against the schema of the debug format.
			downs := stageEvents(drainEvents(t, sub), "level", "level_down")
			raw, _ := json.Marshal(downs)
			if len(downs) != tc.wantDowns || strings.Contains(string(raw), "total.py") || strings.Contains(string(raw), "numbers") {
				t.Errorf("%s: level_down events %s, want %d without request text", name, raw, tc.wantDowns)
			}
			if lines := strings.Count(x.log.String(), `"from":2,"to":1,"cause":"candidates"`); lines != tc.wantDowns {
				t.Errorf("%s: %d level_down log lines from Level 2 to Level 1, want %d:\n%s", name, lines, tc.wantDowns, x.log.String())
			}
		})
	}
}

// The service replaces reader.py and then fails. The scores of the test are known for the two replies that
// the client can get. The client gets the reply with the higher score.
func TestCandidatesGiveTheReplyWithTheHighestScoreAfterAServiceFailure(t *testing.T) {
	modelReader, serviceReader := "# reader\n"+modelTotal, "# reader\n"+serviceTotal
	reply := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
		toolCall("call_a", "write", map[string]string{"path": "reader.py", "content": modelReader}),
		toolCall("call_b", "write", map[string]string{"path": "total.py", "content": modelTotal}),
	}}
	withServiceReader := []openai.ToolCall{toolCall("call_a", "write", map[string]string{"path": "reader.py", "content": serviceReader}), reply.ToolCalls[1]}
	for name, tc := range map[string]struct {
		modelScore, changedScore float64
		want                     []openai.ToolCall
	}{
		"the changed reply is higher": {-2.5, -0.5, withServiceReader},
		"the model reply is higher":   {-0.5, -2.5, reply.ToolCalls},
	} {
		eachWireFormat(t, func(t *testing.T, stream bool) {
			// The service gives reader.py for request 1 and refuses request 2.
			answers := []func(int, http.ResponseWriter){newFile(serviceReader), refuse}
			service := newStandInService(t, func(n int, w http.ResponseWriter) { answers[n-1](n, w) })
			threshold := 1.0
			scores := map[bool]*float64{true: &tc.changedScore, false: &tc.modelScore}
			score := func(reply openai.AssistantReply) (*float64, *float64) {
				changed := strings.Contains(reply.ToolCalls[0].Function.Arguments, "int(line)")
				return scores[changed], &threshold
			}
			x := candidateRoute(t, ChatCompletions{Score: score}, service, reply, stream)

			w := x.post(recordedRequest(t, 4, stream))

			got := readClient(t, w.Body.String(), stream)
			if w.Code != 200 || !sameCalls(t, got.message.ToolCalls, tc.want) {
				t.Errorf("%s: client got %d %+v, want %+v", name, w.Code, got.message.ToolCalls, tc.want)
			}
			sent := service.requests[0].FirstReply
			if len(service.requests) != 2 || *sent.Score != tc.modelScore || *sent.DeliverThreshold != threshold {
				t.Errorf("%s: %d requests, the first with score %v and threshold %v", name, len(service.requests), sent.Score, sent.DeliverThreshold)
			}
		})
	}
}

func TestCandidatesEndWhenTheClientLeaves(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		arrived, release := make(chan struct{}), make(chan struct{})
		service := newStandInService(t, func(int, http.ResponseWriter) {
			close(arrived)
			<-release
		})
		defer close(release)
		reply := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
			toolCall("call_1", "write", map[string]string{"path": "total.py", "content": modelTotal})}}
		x := candidateRoute(t, ChatCompletions{}, service, reply, stream)
		sub := events.Default.Subscribe()
		defer events.Default.Unsubscribe(sub)
		ctx, cancel := context.WithCancel(t.Context())

		w, done := startFormStream(ctx, x.handler, recordedRequest(t, 4, stream))
		<-arrived
		cancel()
		<-done

		all := drainEvents(t, sub)
		if failed := stageEvents(all, "candidates", "service_failed"); len(failed) != 0 {
			t.Errorf("the client left, but the endpoint emitted %d candidates/service_failed events", len(failed))
		}
		if down := stageEvents(all, "level", "level_down"); len(down) != 0 {
			t.Errorf("the client left, but the endpoint emitted %d level/level_down events", len(down))
		}
		logs := x.log.String()
		if strings.Contains(logs, "candidate service failed") {
			t.Errorf("the client left, but the log says the candidate service failed:\n%s", logs)
		}
		if !strings.Contains(logs, `"outcome":"client_gone"`) {
			t.Errorf("the log has no line with outcome client_gone:\n%s", logs)
		}
		if strings.Contains(w.Body.String(), "total.py") {
			t.Errorf("the client left, but the reply has a tool call:\n%s", w.Body.String())
		}
	})
}

// The service works in two stages with three model calls. It waits after the first reasoning of call 1,
// so the test reads the client stream while the service still works.
// The words in capitals are the reasoning and the draft text of the service. They are in no reply of the model.
func TestCandidatesSendTheReasoningOfTheServiceToTheClient(t *testing.T) {
	const beforeTheWait = `data: {"stage":"stage_ran","detail":"pr_cot","data":{"name":"pr_cot"}}

data: {"stage":"llm_start","detail":"call #1","data":{"call":1}}

data: {"stage":"reasoning_token","detail":"FIRST-THOUGHT ","data":{"call":1}}

`
	const afterTheWait = `data: {"stage":"reasoning_token","detail":"SECOND-THOUGHT","data":{"call":1}}

data: {"stage":"token","detail":"DRAFT-TEXT","data":{"call":1}}

data: {"stage":"llm_start","detail":"call #2","data":{"call":2}}

data: {"stage":"reasoning_token","detail":"THIRD-THOUGHT","data":{"call":2}}

data: {"stage":"stage_ran","detail":"refinement","data":{"name":"refinement"}}

data: {"stage":"llm_start","detail":"call #3","data":{"call":3}}

data: {"stage":"reasoning_token","detail":"FOURTH-THOUGHT","data":{"call":3}}

`
	// The reply of the model is candidate 1, so the model calls of the service are the candidates 2, 3 and 4.
	// A stage and its first call share one line. The two reasoning parts of call 1 have no line between them.
	// The line of the selection keeps the number of the reply of the model.
	const wantReasoning = "\nATLAS: waiting for session\n" + "\nATLAS: generating (candidate 1)\n" +
		"\nATLAS: pr_cot (candidate 2)\n" + "FIRST-THOUGHT SECOND-THOUGHT" +
		"\nATLAS: pr_cot (candidate 3)\n" + "THIRD-THOUGHT" +
		"\nATLAS: refinement (candidate 4)\n" + "FOURTH-THOUGHT" +
		"\nATLAS: selected (candidate 1)\n"
	wantCalls := []openai.ToolCall{toolCall("call_1", "write", map[string]string{"path": "total.py", "content": serviceTotal})}
	release := make(chan struct{})
	letGo := sync.OnceFunc(func() { close(release) })
	defer letGo()
	service := newStandInService(t, func(_ int, w http.ResponseWriter) {
		fmt.Fprint(w, beforeTheWait)
		w.(http.Flusher).Flush()
		<-release
		fmt.Fprint(w, afterTheWait)
		newFile(serviceTotal)(0, w)
	})
	x := candidateRoute(t, ChatCompletions{}, service, modelWrite, true)
	endpoint := httptest.NewServer(x.handler)
	defer endpoint.Close()
	// The time limit: a stream with no reasoning of the service fails the test and does not hang it.
	ctx, cancel := context.WithTimeout(t.Context(), 10*time.Second)
	defer cancel()
	request, _ := http.NewRequestWithContext(ctx, "POST", endpoint.URL+chatPath, bytes.NewReader(recordedRequest(t, 4, true)))
	request.Header.Set("Authorization", "Bearer client")
	request.Header.Set("User-Agent", recordedUserAgent)
	response, err := http.DefaultClient.Do(request)
	if err != nil {
		t.Fatal(err)
	}
	defer response.Body.Close()

	// Read the client stream up to the first reasoning of the service. The service still waits.
	stream := bufio.NewReader(response.Body)
	var wire strings.Builder
	for !strings.Contains(wire.String(), "FIRST-THOUGHT") {
		line, err := stream.ReadString('\n')
		if err != nil {
			t.Fatalf("the stream ended with no reasoning of the service: %v\n%s", err, wire.String())
		}
		wire.WriteString(line)
	}
	letGo()
	rest, err := io.ReadAll(stream)
	if err != nil {
		t.Fatal(err)
	}
	wire.Write(rest)

	got := readClient(t, wire.String(), true)
	if got.message.ReasoningContent != wantReasoning {
		t.Errorf("client got the reasoning %q, want %q", got.message.ReasoningContent, wantReasoning)
	}
	// The answer waits for the selection: no content and no tool call before the line, each call one time after it.
	before, after, _ := strings.Cut(wire.String(), "ATLAS: selected")
	if strings.Contains(before, `"content"`) || strings.Contains(before, `"tool_calls":[`) {
		t.Errorf("the client got content or a tool call before the selection:\n%s", before)
	}
	if strings.Count(after, `"tool_calls":[`) != 1 || !sameCalls(t, got.message.ToolCalls, wantCalls) {
		t.Errorf("after the selection the client got %+v, want %+v one time", got.message.ToolCalls, wantCalls)
	}
	// The file of the model and the draft text of the service are in no delta.
	if strings.Contains(wire.String(), "append(line)") || strings.Contains(wire.String(), "DRAFT-TEXT") {
		t.Errorf("the client got the file of the model or the draft text of the service:\n%s", wire.String())
	}
}

// serviceThinks gives an answer of the service: these events, and then the file of the service.
func serviceThinks(events string) func(int, http.ResponseWriter) {
	return func(_ int, w http.ResponseWriter) {
		fmt.Fprint(w, events)
		newFile(serviceTotal)(0, w)
	}
}

func TestCandidatesSendOnlyTheLinesWhenThinkingIsOff(t *testing.T) {
	service := newStandInService(t, serviceThinks(`data: {"stage":"stage_ran","detail":"pr_cot","data":{"name":"pr_cot"}}

data: {"stage":"llm_start","detail":"call #1","data":{"call":1}}

data: {"stage":"reasoning_token","detail":"SERVICE-THOUGHT","data":{"call":1}}

`))
	x := candidateRoute(t, ChatCompletions{}, service, modelWrite, true)
	body := bytes.Replace(recordedRequest(t, 4, true), []byte(`"stream":true`),
		[]byte(`"chat_template_kwargs":{"enable_thinking":false},"stream":true`), 1)

	w := x.post(body)

	got := readClient(t, w.Body.String(), true)
	want := "\nATLAS: waiting for session\n" + "\nATLAS: generating (candidate 1)\n" +
		"\nATLAS: pr_cot (candidate 2)\n" + "\nATLAS: selected (candidate 1)\n"
	if !bytes.Contains(body, []byte(`"enable_thinking":false`)) || got.message.ReasoningContent != want {
		t.Errorf("client got the reasoning %q, want %q", got.message.ReasoningContent, want)
	}
}

func TestCandidatesSendNoReasoningAndNoLineInACompleteReply(t *testing.T) {
	service := newStandInService(t, serviceThinks(`data: {"stage":"stage_ran","detail":"pr_cot","data":{"name":"pr_cot"}}

data: {"stage":"llm_start","detail":"call #1","data":{"call":1}}

data: {"stage":"reasoning_token","detail":"SERVICE-THOUGHT","data":{"call":1}}

`))
	x := candidateRoute(t, ChatCompletions{}, service, modelWrite, false)

	w := x.post(recordedRequest(t, 4, false))

	got := readClient(t, w.Body.String(), false)
	want := []openai.ToolCall{toolCall("call_1", "write", map[string]string{"path": "total.py", "content": serviceTotal})}
	if w.Code != 200 || got.failure != "" || !sameCalls(t, got.message.ToolCalls, want) {
		t.Errorf("client got %d %q %+v, want %+v", w.Code, got.failure, got.message.ToolCalls, want)
	}
	if strings.Contains(w.Body.String(), "SERVICE-THOUGHT") || strings.Contains(w.Body.String(), "ATLAS: ") {
		t.Errorf("the complete reply has reasoning of the service or an ATLAS line:\n%s", w.Body.String())
	}
}

// Two code files give two service requests, and each request gets the same events.
// The number of the second request continues after the first.
func TestCandidatesContinueTheNumbersInTheNextServiceRequest(t *testing.T) {
	twoWrites := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
		toolCall("call_a", "write", map[string]string{"path": "reader.py", "content": modelTotal}),
		toolCall("call_b", "write", map[string]string{"path": "total.py", "content": modelTotal}),
	}}
	service := newStandInService(t, serviceThinks(`data: {"stage":"stage_ran","detail":"pr_cot","data":{"name":"pr_cot"}}

data: {"stage":"llm_start","detail":"call #1","data":{"call":1}}

data: {"stage":"reasoning_token","detail":"SERVICE-THOUGHT","data":{"call":1}}

`))
	x := candidateRoute(t, ChatCompletions{}, service, twoWrites, true)

	w := x.post(recordedRequest(t, 4, true))

	got := readClient(t, w.Body.String(), true)
	want := "\nATLAS: waiting for session\n" + "\nATLAS: generating (candidate 1)\n" +
		"\nATLAS: pr_cot (candidate 2)\n" + "SERVICE-THOUGHT" +
		"\nATLAS: pr_cot (candidate 3)\n" + "SERVICE-THOUGHT" +
		"\nATLAS: selected (candidate 1)\n"
	if len(service.requests) != 2 || got.message.ReasoningContent != want {
		t.Errorf("%d service requests, client got the reasoning %q, want %q", len(service.requests), got.message.ReasoningContent, want)
	}
}

// modelWrite is a reply of the model with one write of total.py.
var modelWrite = openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
	toolCall("call_1", "write", map[string]string{"path": "total.py", "content": modelTotal})}}

// The recorded turn, request by request. Each row is a request of the client after one more failed check run.
// The model gives a new write of total.py each time.
func TestCandidatesFollowTheStagesOfTheRecordedTurn(t *testing.T) {
	for _, tc := range []struct {
		messages int    // the number of messages of the recorded request
		stage    string // the start stage that the service gets
		failures int    // the number of failed attempts that the service gets
	}{
		{12, "pr_cot", 1}, // after the first failed run, the same run again and a read use no stage
		{16, "refinement", 2},
		{20, "candidates", 3},
		{24, "pr_cot", 4},
		{28, "refinement", 5},
	} {
		eachWireFormat(t, func(t *testing.T, stream bool) {
			service := newStandInService(t, newFile(serviceTotal))
			x := candidateRoute(t, ChatCompletions{}, service, modelWrite, stream)

			w := x.post(recordedRequest(t, tc.messages, stream))

			if w.Code != 200 || len(service.requests) != 1 || service.requests[0].Turn == nil {
				t.Fatalf("%d messages: status %d, the service got %d requests", tc.messages, w.Code, len(service.requests))
			}
			turn := service.requests[0].Turn
			if turn.StartStage != tc.stage || len(turn.Failures) != tc.failures ||
				turn.Failures[0].Code != recordedTotal || !strings.Contains(turn.Failures[0].Error, "Traceback") {
				t.Errorf("%d messages: the service got turn %+v, want stage %q with %d failures, oldest first", tc.messages, turn, tc.stage, tc.failures)
			}
		})
	}
}

// After 32 messages the recorded turn has six failed check runs.
func TestCandidatesStopAfterTheSixthFailedCheck(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		service := newStandInService(t, newFile(serviceTotal))
		x := candidateRoute(t, ChatCompletions{}, service, modelWrite, stream)

		w := x.post(recordedRequest(t, 32, stream))

		got := readClient(t, w.Body.String(), stream)
		if w.Code != 200 || !sameCalls(t, got.message.ToolCalls, modelWrite.ToolCalls) || len(service.requests) != 0 {
			t.Errorf("client got %d %+v, the service got %d requests; want the write of the model and no request",
				w.Code, got.message.ToolCalls, len(service.requests))
		}
		if !strings.Contains(x.log.String(), `"stage":"candidates","duration_ms":0,"outcome":"stop","failed_checks":6`) {
			t.Errorf("the log has no record of the stop after 6 failed check runs:\n%s", x.log.String())
		}
	})
}

// The 34 messages of the recording end with a new message of the user, after the six failed check runs.
func TestCandidatesStartAgainOnANewMessageOfTheUser(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		service := newStandInService(t, newFile(serviceTotal))
		x := candidateRoute(t, ChatCompletions{}, service, modelWrite, stream)

		w := x.post(recordedRequest(t, 34, stream))

		if w.Code != 200 || len(service.requests) != 1 || service.requests[0].Turn != nil || service.requests[0].FirstReply == nil {
			t.Errorf("status %d, the service got %+v; want one request with a first reply and no turn", w.Code, service.requests)
		}
	})
}

func TestCandidatesSendV3KeyAndNeverClientKey(t *testing.T) {
	const v3Token = "v3-service-token-secret"
	var mu sync.Mutex
	var gotAuth []string
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		gotAuth = append(gotAuth, r.Header.Values("Authorization")...)
		mu.Unlock()
		sendResult(w, wire.V3GenerateResponse{Code: serviceTotal, Passed: true, PhaseSolved: "phase3"})
	}))
	defer server.Close()

	x := switchedRoute(t, ChatCompletions{
		FormChecks: true,
		Candidates: true,
		V3URL:      server.URL,
		V3Key:      v3Token,
	}, func(int, *http.Request) (*http.Response, error) {
		return wireResponse(200, engineWire(t, modelWrite, "tool_calls", openai.Usage{PromptTokens: 9, CompletionTokens: 4}, false)), nil
	})

	w := x.post(recordedRequest(t, 4, false))

	got := readClient(t, w.Body.String(), false)
	want := []openai.ToolCall{toolCall("call_1", "write", map[string]string{"path": "total.py", "content": serviceTotal})}
	if w.Code != 200 || !sameCalls(t, got.message.ToolCalls, want) {
		t.Fatalf("client got %d %+v, want %+v", w.Code, got.message.ToolCalls, want)
	}
	mu.Lock()
	defer mu.Unlock()
	if !reflect.DeepEqual(gotAuth, []string{"Bearer " + v3Token}) {
		t.Errorf("V3 service received Authorization headers %q, want [Bearer %s]", gotAuth, v3Token)
	}
	for _, header := range gotAuth {
		if strings.Contains(header, "client") {
			t.Errorf("V3 service received client key in Authorization header: %q", header)
		}
	}
}

func TestCandidatesFailSoftOnV3UnauthorizedWithoutLoggingToken(t *testing.T) {
	for _, tc := range []struct {
		name  string
		v3Key string
	}{
		{name: "wrong V3Key", v3Key: "wrong-v3-secret-token"},
		{name: "missing V3Key", v3Key: ""},
	} {
		t.Run(tc.name, func(t *testing.T) {
			server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				http.Error(w, "unauthorized", http.StatusUnauthorized)
			}))
			defer server.Close()

			x := switchedRoute(t, ChatCompletions{
				FormChecks: true,
				Candidates: true,
				V3URL:      server.URL,
				V3Key:      tc.v3Key,
			}, func(int, *http.Request) (*http.Response, error) {
				return wireResponse(200, engineWire(t, modelWrite, "tool_calls", openai.Usage{PromptTokens: 9, CompletionTokens: 4}, false)), nil
			})

			w := x.post(recordedRequest(t, 4, false))

			got := readClient(t, w.Body.String(), false)
			if w.Code != 200 || !sameCalls(t, got.message.ToolCalls, modelWrite.ToolCalls) {
				t.Fatalf("client got %d %+v, want fail-soft candidate 1 %+v", w.Code, got.message.ToolCalls, modelWrite.ToolCalls)
			}
			logs := x.log.String()
			if !strings.Contains(logs, "401") || !strings.Contains(logs, "level_down") {
				t.Errorf("logs do not record 401 and level_down:\n%s", logs)
			}
			if tc.v3Key != "" && (strings.Contains(logs, tc.v3Key) || strings.Contains(w.Body.String(), tc.v3Key)) {
				t.Errorf("V3Key leaked into logs or response:\nlogs=%s\nbody=%s", logs, w.Body.String())
			}
		})
	}
}

func TestCandidatesSendNoAuthHeaderWhenV3KeyEmpty(t *testing.T) {
	var mu sync.Mutex
	var gotAuth []string
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		gotAuth = append(gotAuth, r.Header.Values("Authorization")...)
		mu.Unlock()
		sendResult(w, wire.V3GenerateResponse{Code: serviceTotal, Passed: true, PhaseSolved: "phase3"})
	}))
	defer server.Close()

	x := switchedRoute(t, ChatCompletions{
		FormChecks: true,
		Candidates: true,
		V3URL:      server.URL,
		V3Key:      "",
	}, func(int, *http.Request) (*http.Response, error) {
		return wireResponse(200, engineWire(t, modelWrite, "tool_calls", openai.Usage{PromptTokens: 9, CompletionTokens: 4}, false)), nil
	})

	w := x.post(recordedRequest(t, 4, false))

	got := readClient(t, w.Body.String(), false)
	want := []openai.ToolCall{toolCall("call_1", "write", map[string]string{"path": "total.py", "content": serviceTotal})}
	if w.Code != 200 || !sameCalls(t, got.message.ToolCalls, want) {
		t.Fatalf("client got %d %+v, want %+v", w.Code, got.message.ToolCalls, want)
	}
	mu.Lock()
	defer mu.Unlock()
	if len(gotAuth) != 0 {
		t.Errorf("V3 service received Authorization headers %q, want none", gotAuth)
	}
}

func TestCandidatesScrubV3KeyFromServiceDiagnosticInLogs(t *testing.T) {
	// The key has only digits: the decode error of the endpoint repeats a number that does not fit its field.
	const v3Token = "730000000000000000000000000001"
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprintf(w, "event: result\ndata: {\"candidates_tested\":%s}\n\ndata: [DONE]\n\n", v3Token)
	}))
	defer server.Close()

	x := switchedRoute(t, ChatCompletions{
		FormChecks: true,
		Candidates: true,
		V3URL:      server.URL,
		V3Key:      v3Token,
	}, func(int, *http.Request) (*http.Response, error) {
		return wireResponse(200, engineWire(t, modelWrite, "tool_calls", openai.Usage{PromptTokens: 9, CompletionTokens: 4}, false)), nil
	})

	w := x.post(recordedRequest(t, 4, false))

	got := readClient(t, w.Body.String(), false)
	if w.Code != 200 || !sameCalls(t, got.message.ToolCalls, modelWrite.ToolCalls) {
		t.Fatalf("client got %d %+v, want fail-soft candidate 1 %+v", w.Code, got.message.ToolCalls, modelWrite.ToolCalls)
	}
	logs := x.log.String()
	if !strings.Contains(logs, "candidate service failed") || !strings.Contains(logs, "[REDACTED]") {
		t.Errorf("logs do not show redacted service failure:\n%s", logs)
	}
	if strings.Contains(logs, v3Token) || strings.Contains(w.Body.String(), v3Token) {
		t.Errorf("V3Key leaked into logs or response:\nlogs=%s\nbody=%s", logs, w.Body.String())
	}
}

// serviceRequestLine is the log line that the endpoint writes for one request to the service.
type serviceRequestLine struct {
	RequestID   string   `json:"request_id"`
	Form        string   `json:"form"`
	StartStage  string   `json:"start_stage"`
	Outcome     string   `json:"outcome"`
	PhaseSolved string   `json:"phase_solved"`
	Candidates  int      `json:"candidates"`
	ModelCalls  int      `json:"model_calls"`
	Usage       int      `json:"usage"`
	DurationMS  *float64 `json:"duration_ms"`
}

// serviceRequestLines gives the lines of the log about the requests to the service, in their order.
// It reads each line as the log filter of the program leaves it.
// It checks that each line has a duration, and then removes it, because no test knows its value.
func serviceRequestLines(t *testing.T, log string) []serviceRequestLine {
	t.Helper()
	var lines []serviceRequestLine
	for text := range strings.Lines(log) {
		if !strings.Contains(text, `"msg":"candidate request"`) {
			continue
		}
		var filtered bytes.Buffer
		if _, err := (logsafe.Writer{W: &filtered}).Write([]byte(text)); err != nil {
			t.Fatal(err)
		}
		var line serviceRequestLine
		if err := json.Unmarshal(filtered.Bytes(), &line); err != nil {
			t.Fatalf("the filter changed the line: %v\n%s", err, filtered.String())
		}
		if line.DurationMS == nil || *line.DurationMS < 0 {
			t.Errorf("the line has no duration: %s", text)
		}
		line.DurationMS = nil
		lines = append(lines, line)
	}
	return lines
}

// twoModelCalls is the event stream of a service that calls the model two times.
const twoModelCalls = `data: {"stage":"llm_start","detail":"call #1","data":{"call":1}}

data: {"stage":"llm_start","detail":"call #2","data":{"call":2}}

`

func TestCandidateRequestLineOfAFirstReplyThatIsReplaced(t *testing.T) {
	service := newStandInService(t, func(_ int, w http.ResponseWriter) {
		fmt.Fprint(w, twoModelCalls)
		sendResult(w, wire.V3GenerateResponse{Code: serviceTotal, Passed: true, PhaseSolved: "phase1", CandidatesTested: 3, TotalTokens: 700})
	})
	x := candidateRoute(t, ChatCompletions{}, service, modelWrite, false)

	w := x.post(recordedRequest(t, 4, false)) // no check run failed

	want := []serviceRequestLine{{RequestID: w.Header().Get("X-Request-ID"), Form: "first_reply", StartStage: "",
		Outcome: "replaced", PhaseSolved: "phase1", Candidates: 3, ModelCalls: 2, Usage: 700}}
	if got := serviceRequestLines(t, x.log.String()); want[0].RequestID == "" || !reflect.DeepEqual(got, want) {
		t.Errorf("got the lines %+v, want %+v", got, want)
	}
}

func TestCandidateRequestLineOfATurnAfterAFailedCheck(t *testing.T) {
	service := newStandInService(t, func(_ int, w http.ResponseWriter) {
		fmt.Fprint(w, twoModelCalls)
		sendResult(w, wire.V3GenerateResponse{Code: serviceTotal, Passed: true, PhaseSolved: "pr_cot", CandidatesTested: 1, TotalTokens: 900})
	})
	x := candidateRoute(t, ChatCompletions{}, service, modelWrite, false)

	w := x.post(recordedRequest(t, 12, false)) // one check run failed

	want := []serviceRequestLine{{RequestID: w.Header().Get("X-Request-ID"), Form: "turn", StartStage: "pr_cot",
		Outcome: "replaced", PhaseSolved: "pr_cot", Candidates: 1, ModelCalls: 2, Usage: 900}}
	if got := serviceRequestLines(t, x.log.String()); !reflect.DeepEqual(got, want) {
		t.Errorf("got the lines %+v, want %+v", got, want)
	}
}

// The service gives the first reply back, so the client gets the reply of the model.
func TestCandidateRequestLineOfAKeptReply(t *testing.T) {
	service := newStandInService(t, func(_ int, w http.ResponseWriter) {
		sendResult(w, wire.V3GenerateResponse{Code: modelTotal, Passed: true, PhaseSolved: "phase1", CandidatesTested: 1})
	})
	x := candidateRoute(t, ChatCompletions{}, service, modelWrite, false)

	w := x.post(recordedRequest(t, 4, false))

	want := []serviceRequestLine{{RequestID: w.Header().Get("X-Request-ID"), Form: "first_reply",
		Outcome: "kept", PhaseSolved: "phase1", Candidates: 1, ModelCalls: 0, Usage: 0}}
	if got := serviceRequestLines(t, x.log.String()); !reflect.DeepEqual(got, want) {
		t.Errorf("got the lines %+v, want %+v", got, want)
	}
}

// The service calls the model two times and then ends its stream without a result.
func TestCandidateRequestLineOfAFailedService(t *testing.T) {
	service := newStandInService(t, func(_ int, w http.ResponseWriter) { fmt.Fprint(w, twoModelCalls) })
	x := candidateRoute(t, ChatCompletions{}, service, modelWrite, false)

	w := x.post(recordedRequest(t, 16, false)) // two check runs failed

	want := []serviceRequestLine{{RequestID: w.Header().Get("X-Request-ID"), Form: "turn", StartStage: "refinement",
		Outcome: "service_failed", PhaseSolved: "", Candidates: 0, ModelCalls: 2, Usage: 0}}
	if got := serviceRequestLines(t, x.log.String()); !reflect.DeepEqual(got, want) {
		t.Errorf("got the lines %+v, want %+v", got, want)
	}
}

func TestCandidateRequestLineWhenTheClientLeaves(t *testing.T) {
	arrived, release := make(chan struct{}), make(chan struct{})
	service := newStandInService(t, func(int, http.ResponseWriter) {
		close(arrived)
		<-release
	})
	defer close(release)
	x := candidateRoute(t, ChatCompletions{}, service, modelWrite, true)
	ctx, cancel := context.WithCancel(t.Context())

	w, done := startFormStream(ctx, x.handler, recordedRequest(t, 4, true))
	<-arrived
	cancel()
	<-done

	want := []serviceRequestLine{{RequestID: w.Header().Get("X-Request-ID"), Form: "first_reply",
		Outcome: "client_left", PhaseSolved: "", Candidates: 0, ModelCalls: 0, Usage: 0}}
	if got := serviceRequestLines(t, x.log.String()); !reflect.DeepEqual(got, want) {
		t.Errorf("got the lines %+v, want %+v", got, want)
	}
}

// One reply writes two files. Each request to the service has its own line, and its model calls start at 0.
func TestCandidateRequestLinesOfTwoRequestsInOneReply(t *testing.T) {
	twoWrites := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
		toolCall("call_a", "write", map[string]string{"path": "reader.py", "content": modelTotal}),
		toolCall("call_b", "write", map[string]string{"path": "total.py", "content": modelTotal}),
	}}
	service := newStandInService(t, func(_ int, w http.ResponseWriter) {
		fmt.Fprint(w, twoModelCalls)
		sendResult(w, wire.V3GenerateResponse{Code: serviceTotal, Passed: true, PhaseSolved: "phase1", CandidatesTested: 2, TotalTokens: 300})
	})
	x := candidateRoute(t, ChatCompletions{}, service, twoWrites, false)

	w := x.post(recordedRequest(t, 4, false))

	line := serviceRequestLine{RequestID: w.Header().Get("X-Request-ID"), Form: "first_reply",
		Outcome: "replaced", PhaseSolved: "phase1", Candidates: 2, ModelCalls: 2, Usage: 300}
	want := []serviceRequestLine{line, line}
	if got := serviceRequestLines(t, x.log.String()); !reflect.DeepEqual(got, want) {
		t.Errorf("got the lines %+v, want %+v", got, want)
	}
}

// The log has the line, but no text of the request or of a file, no file path and no key.
func TestCandidateRequestLineHoldsNoTextOfTheClient(t *testing.T) {
	service := newStandInService(t, newFile(serviceTotal))
	x := candidateRoute(t, ChatCompletions{V3Key: "key-of-the-service"}, service, modelWrite, false)

	x.post(recordedRequest(t, 12, false))

	log := x.log.String()
	if lines := serviceRequestLines(t, log); len(lines) != 1 {
		t.Fatalf("got %d lines, want 1:\n%s", len(lines), log)
	}
	// The file path, the task, the file of the model, the file of the service, and the two keys.
	for _, private := range []string{"total.py", "Write total", "numbers", "append", "key-of-the-service", "Bearer"} {
		if strings.Contains(log, private) {
			t.Errorf("the log holds %q:\n%s", private, log)
		}
	}
}

func TestNoCandidateRequestLineWithTheSwitchOff(t *testing.T) {
	x := switchedRoute(t, ChatCompletions{FormChecks: true}, func(int, *http.Request) (*http.Response, error) {
		return wireResponse(200, engineWire(t, modelWrite, "tool_calls", openai.Usage{PromptTokens: 9, CompletionTokens: 4}, false)), nil
	})

	w := x.post(recordedRequest(t, 12, false))

	got := readClient(t, w.Body.String(), false)
	if !sameCalls(t, got.message.ToolCalls, modelWrite.ToolCalls) {
		t.Errorf("client got %+v, want the reply of the model", got.message)
	}
	if lines := serviceRequestLines(t, x.log.String()); len(lines) != 0 {
		t.Errorf("got the lines %+v, want none", lines)
	}
}

// mutateRecordedTools edits the tools field of recordedRequest(t, 4, stream) for profile drift tests.
func mutateRecordedTools(t *testing.T, stream bool, edit func(raw string) string) []byte {
	t.Helper()
	var req map[string]json.RawMessage
	if err := json.Unmarshal(recordedRequest(t, 4, stream), &req); err != nil {
		t.Fatal(err)
	}
	if edit == nil {
		delete(req, "tools")
	} else {
		req["tools"] = json.RawMessage(edit(string(req["tools"])))
	}
	return wireJSON(t, req)
}

func profileDriftLogLines(log, requestID string) []string {
	var out []string
	for line := range strings.Lines(log) {
		if strings.Contains(line, `"msg":"profile_drift"`) && strings.Contains(line, `"request_id":"`+requestID+`"`) {
			out = append(out, line)
		}
	}
	return out
}

func checkNoDriftLeak(t *testing.T, name, text string) {
	t.Helper()
	for _, secret := range []string{"total.py", "Write total", "numbers", "save_file", "file_path", "bash"} {
		if strings.Contains(text, secret) {
			t.Errorf("%s: drift output leaked %q:\n%s", name, secret, text)
		}
	}
}

// The User-Agent is text of the client, so it is in no event and in no log line.
func checkNoUserAgent(t *testing.T, name, text string) {
	t.Helper()
	if strings.Contains(text, "opencode/") {
		t.Errorf("%s: the events or the log have the User-Agent:\n%s", name, text)
	}
}

func savedOpenRequest(t *testing.T, dataDir string) session.SavedRequest {
	t.Helper()
	paths, err := filepath.Glob(filepath.Join(dataDir, "sessions", "*", "open-turn"))
	if err != nil || len(paths) != 1 {
		t.Fatalf("open-turn files %v, %v; want one", paths, err)
	}
	raw, err := os.ReadFile(paths[0])
	if err != nil {
		t.Fatal(err)
	}
	var saved session.SavedRequest
	if err := json.Unmarshal(bytes.TrimSpace(raw), &saved); err != nil {
		t.Fatal(err)
	}
	return saved
}

type profileDriftCase struct {
	userAgent       string
	candidates      bool
	editTools       func(string) string
	replies         []openai.AssistantReply
	finish          string
	wantCalls       []openai.ToolCall
	wantServiceReqs int
	wantDrifts      int
	hasRecord       bool
}

func checkProfileDriftResult(t *testing.T, name string, w *httptest.ResponseRecorder, stream bool,
	sub chan wire.Envelope, log, dataDir string, serviceReqs int, tc profileDriftCase) {
	t.Helper()
	got := readClient(t, w.Body.String(), stream)
	if w.Code != 200 || got.failure != "" || !sameCalls(t, got.message.ToolCalls, tc.wantCalls) {
		t.Errorf("%s: client got %d %q %+v, want 200 %+v", name, w.Code, got.failure, got.message.ToolCalls, tc.wantCalls)
	}
	if serviceReqs != tc.wantServiceReqs {
		t.Errorf("%s: V3 service got %d requests, want %d", name, serviceReqs, tc.wantServiceReqs)
	}
	all := drainEvents(t, sub)
	drifts := stageEvents(all, "profile", "profile_drift")
	downs := stageEvents(all, "level", "level_down")
	if len(drifts) != tc.wantDrifts || len(downs) != 0 {
		t.Errorf("%s: /events got %d profile_drift and %d level_down, want %d and 0", name, len(drifts), len(downs), tc.wantDrifts)
	}
	checkNoUserAgent(t, name, string(wireJSON(t, all)))
	checkNoUserAgent(t, name, log)
	rawDrifts, _ := json.Marshal(drifts)
	checkNoDriftLeak(t, name, string(rawDrifts))

	logLines := profileDriftLogLines(log, w.Header().Get("X-Request-ID"))
	if len(logLines) != tc.wantDrifts {
		t.Errorf("%s: got %d profile_drift log lines, want %d:\n%s", name, len(logLines), tc.wantDrifts, log)
	}
	checkNoDriftLeak(t, name, strings.Join(logLines, ""))
	for _, line := range logLines {
		if !strings.HasSuffix(line, `"msg":"profile_drift","request_id":"`+w.Header().Get("X-Request-ID")+`"}`+"\n") {
			t.Errorf("%s: the log line has more than the request ID: %s", name, line)
		}
	}

	if !tc.hasRecord {
		return
	}
	rec := savedOpenRequest(t, dataDir)
	recDrifts := stageEvents(rec.Events, "profile", "profile_drift")
	recDowns := stageEvents(rec.Events, "level", "level_down")
	if rec.Level != 1 || len(recDrifts) != tc.wantDrifts || len(recDowns) != 0 {
		t.Errorf("%s: record got level %d, %d profile_drift, %d level_down, want 1, %d, 0",
			name, rec.Level, len(recDrifts), len(recDowns), tc.wantDrifts)
	}
}

func TestProfileDriftRunsTheRequestAtLevelOne(t *testing.T) {
	saveWrite := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
		toolCall("call_1", "save_file", map[string]string{"path": "total.py", "content": modelTotal})}}
	badCall := saveWrite.ToolCalls[0]
	badCall.Function.Arguments = strings.TrimSuffix(badCall.Function.Arguments, "}")
	badSaveWrite := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{badCall}}
	filePathWrite := openai.AssistantReply{Role: "assistant", ToolCalls: []openai.ToolCall{
		toolCall("call_1", "write", map[string]string{"file_path": "total.py", "content": modelTotal})}}
	serviceWrite := []openai.ToolCall{toolCall("call_1", "write", map[string]string{"path": "total.py", "content": serviceTotal})}

	renameWrite := func(raw string) string { return strings.Replace(raw, `"name":"write"`, `"name":"save_file"`, 1) }
	renameShell := func(raw string) string { return strings.Replace(raw, `"name":"shell"`, `"name":"bash"`, 1) }
	dropWritePath := func(raw string) string {
		// In 17.json, write is the last tool, so replacing from its name changes only write's schema.
		idx := strings.Index(raw, `"name":"write"`)
		return raw[:idx] + strings.ReplaceAll(raw[idx:], `"path"`, `"file_path"`)
	}
	renameReplaceAll := func(raw string) string { return strings.ReplaceAll(raw, `"replaceAll"`, `"every"`) }
	keepTools := func(raw string) string { return raw }
	// These tools are all in the profile. The recorded request also declares one tool that is not.
	declareOnly := func(names ...string) func(string) string {
		return func(raw string) string {
			var tools []openai.Tool
			if err := json.Unmarshal([]byte(raw), &tools); err != nil {
				t.Fatal(err)
			}
			return string(wireJSON(t, slices.DeleteFunc(tools, func(tool openai.Tool) bool {
				return !slices.Contains(names, tool.Function.Name)
			})))
		}
	}

	cases := map[string]profileDriftCase{
		"renamed write tool": {
			userAgent: recordedUserAgent, candidates: true, editTools: renameWrite, replies: []openai.AssistantReply{saveWrite},
			finish: "tool_calls", wantCalls: saveWrite.ToolCalls, wantServiceReqs: 0, wantDrifts: 1, hasRecord: true,
		},
		"write tool without path": {
			userAgent: recordedUserAgent, candidates: true, editTools: dropWritePath, replies: []openai.AssistantReply{filePathWrite},
			finish: "tool_calls", wantCalls: filePathWrite.ToolCalls, wantServiceReqs: 0, wantDrifts: 1, hasRecord: true,
		},
		"edit tool without replaceAll": {
			userAgent: recordedUserAgent, candidates: true, editTools: renameReplaceAll, replies: []openai.AssistantReply{modelWrite},
			finish: "tool_calls", wantCalls: modelWrite.ToolCalls, wantServiceReqs: 0, wantDrifts: 1, hasRecord: true,
		},
		"renamed shell tool with valid write": {
			userAgent: recordedUserAgent, candidates: true, editTools: renameShell, replies: []openai.AssistantReply{modelWrite},
			finish: "tool_calls", wantCalls: modelWrite.ToolCalls, wantServiceReqs: 0, wantDrifts: 1, hasRecord: true,
		},
		"repaired reply on mismatched tools": {
			userAgent: recordedUserAgent, candidates: true, editTools: renameWrite, replies: []openai.AssistantReply{badSaveWrite, saveWrite},
			finish: "tool_calls", wantCalls: saveWrite.ToolCalls, wantServiceReqs: 0, wantDrifts: 1, hasRecord: true,
		},
		"matching recorded request": {
			userAgent: recordedUserAgent, candidates: true, editTools: keepTools, replies: []openai.AssistantReply{modelWrite},
			finish: "tool_calls", wantCalls: serviceWrite, wantServiceReqs: 1, wantDrifts: 0, hasRecord: true,
		},
		"hidden read tool": {
			userAgent: recordedUserAgent, candidates: true, editTools: declareOnly("edit", "shell", "skill", "write"), replies: []openai.AssistantReply{modelWrite},
			finish: "tool_calls", wantCalls: serviceWrite, wantServiceReqs: 1, wantDrifts: 0, hasRecord: true,
		},
		"hidden shell tool": {
			userAgent: recordedUserAgent, candidates: true, editTools: declareOnly("edit", "read", "skill", "write"), replies: []openai.AssistantReply{modelWrite},
			finish: "tool_calls", wantCalls: serviceWrite, wantServiceReqs: 1, wantDrifts: 0, hasRecord: true,
		},
		"another client version": {
			userAgent: "opencode/latest/2.5.1/cli", candidates: true, editTools: keepTools, replies: []openai.AssistantReply{modelWrite},
			finish: "tool_calls", wantCalls: modelWrite.ToolCalls, wantServiceReqs: 0, wantDrifts: 1, hasRecord: true,
		},
		"no User-Agent": {
			userAgent: "", candidates: true, editTools: keepTools, replies: []openai.AssistantReply{modelWrite},
			finish: "tool_calls", wantCalls: modelWrite.ToolCalls, wantServiceReqs: 0, wantDrifts: 1, hasRecord: true,
		},
		"another client version with the candidate switch off": {
			userAgent: "opencode/latest/2.5.1/cli", candidates: false, editTools: keepTools, replies: []openai.AssistantReply{modelWrite},
			finish: "tool_calls", wantCalls: modelWrite.ToolCalls, wantServiceReqs: 0, wantDrifts: 0, hasRecord: true,
		},
		"request with no tools": {
			userAgent: recordedUserAgent, candidates: true, editTools: nil, replies: []openai.AssistantReply{finalAnswer},
			finish: "stop", wantCalls: nil, wantServiceReqs: 0, wantDrifts: 0, hasRecord: false,
		},
		"candidate switch off": {
			userAgent: recordedUserAgent, candidates: false, editTools: renameWrite, replies: []openai.AssistantReply{saveWrite},
			finish: "tool_calls", wantCalls: saveWrite.ToolCalls, wantServiceReqs: 0, wantDrifts: 0, hasRecord: true,
		},
	}

	for name, tc := range cases {
		t.Run(name, func(t *testing.T) {
			eachWireFormat(t, func(t *testing.T, stream bool) {
				service := newStandInService(t, newFile(serviceTotal))
				dataDir := t.TempDir()
				h := ChatCompletions{
					FormChecks: true,
					Candidates: tc.candidates,
					V3URL:      service.url,
					Sessions:   session.NewStore(session.Options{DataDir: dataDir}),
				}
				x := switchedRoute(t, h, func(n int, _ *http.Request) (*http.Response, error) {
					reply := tc.replies[min(n-1, len(tc.replies)-1)]
					return wireResponse(200, engineWire(t, reply, tc.finish, openai.Usage{PromptTokens: 9, CompletionTokens: 4}, stream)), nil
				})
				sub := events.Default.Subscribe()
				defer events.Default.Unsubscribe(sub)

				w := x.postFrom(tc.userAgent, mutateRecordedTools(t, stream, tc.editTools))

				checkProfileDriftResult(t, name, w, stream, sub, x.log.String(), dataDir, len(service.requests), tc)
			})
		})
	}
}

// resultOfTotal gives the two messages of a call for total.py that has this result.
func resultOfTotal(id, tool, result string) []map[string]any {
	return []map[string]any{
		{"role": "assistant", "content": nil, "tool_calls": []openai.ToolCall{
			toolCall(id, tool, map[string]string{"path": "total.py", "content": recordedTotal})}},
		{"role": "tool", "tool_call_id": id, "content": result},
	}
}

// checkResultDrift expects one event, one saved event and one log line for a result of an unknown form.
// The line has only the request ID and wantClass, the class of the tool. With wantClass "", it expects none of them.
func checkResultDrift(t *testing.T, w *httptest.ResponseRecorder, sub chan wire.Envelope, log, dataDir, wantClass string) {
	t.Helper()
	wantDrifts, id := 0, w.Header().Get("X-Request-ID")
	if wantClass != "" {
		wantDrifts = 1
	}
	lines := profileDriftLogLines(log, id)
	for _, line := range lines {
		if !strings.HasSuffix(line, `"msg":"profile_drift","request_id":"`+id+`","class":"`+wantClass+`"}`+"\n") {
			t.Errorf("the log line has more than the request ID and the class %q: %s", wantClass, line)
		}
	}
	all, record := drainEvents(t, sub), savedOpenRequest(t, dataDir)
	drifts, saved := stageEvents(all, "profile", "profile_drift"), stageEvents(record.Events, "profile", "profile_drift")
	if len(lines) != wantDrifts || len(drifts) != wantDrifts || len(saved) != wantDrifts {
		t.Errorf("got %d log lines, %d events and %d saved events, want %d of each", len(lines), len(drifts), len(saved), wantDrifts)
	}
	// The case "matching recorded request" of TestProfileDriftRunsTheRequestAtLevelOne has the same level.
	if record.Level != 1 || len(stageEvents(all, "level", "level_down")) != 0 {
		t.Errorf("got level %d and the events %+v, want level 1 and no level_down", record.Level, all)
	}
	checkNoDriftLeak(t, "result", string(wireJSON(t, drifts))+log)
}

// A result of an unknown form makes only its own file unknown. The service still gets its request.
func TestAnUnknownResultIsReportedAndTheRequestContinues(t *testing.T) {
	const failed = `{"error":{"type":"unknown","message":"Unable to use total.py"}}`
	serviceWrite := []openai.ToolCall{toolCall("call_1", "write", map[string]string{"path": "total.py", "content": serviceTotal})}

	for name, tc := range map[string]struct {
		results   []map[string]any
		wantClass string // the class in the log line, or "" for no drift
		wantKnown string // the text of total.py that the service gets
	}{
		"unknown write":  {resultOfTotal("call_a", "write", "Saved: total.py"), "write", ""},
		"unknown edit":   {resultOfTotal("call_a", "edit", "Saved: total.py"), "edit", ""},
		"unknown read":   {resultOfTotal("call_a", "read", "Contents of total.py"), "read", ""},
		"known write":    {resultOfTotal("call_a", "write", "Wrote file successfully: total.py"), "", recordedTotal},
		"failed write":   {resultOfTotal("call_a", "write", failed), "", ""},
		"failed read":    {resultOfTotal("call_a", "read", failed), "", ""},
		"no more result": {nil, "", ""},
		"two unknown results": {slices.Concat(resultOfTotal("call_a", "write", "Saved: total.py"),
			resultOfTotal("call_b", "read", "Contents of total.py")), "write", ""},
	} {
		t.Run(name, func(t *testing.T) {
			eachWireFormat(t, func(t *testing.T, stream bool) {
				service := newStandInService(t, newFile(serviceTotal))
				dataDir := t.TempDir()
				h := ChatCompletions{Sessions: session.NewStore(session.Options{DataDir: dataDir})}
				x := candidateRoute(t, h, service, modelWrite, stream)
				sub := events.Default.Subscribe()
				defer events.Default.Unsubscribe(sub)

				w := x.post(recordedRequest(t, 4, stream, tc.results...))

				otherFiles := map[string]string{"numbers.txt": "4\n5\n6"}
				if got := service.requests; len(got) != 1 || got[0].BaselineCode != tc.wantKnown || !maps.Equal(got[0].ProjectContext, otherFiles) {
					t.Errorf("the service got %+v, want one request with the text %q and the files %q", got, tc.wantKnown, otherFiles)
				}
				if got := readClient(t, w.Body.String(), stream); w.Code != 200 || !sameCalls(t, got.message.ToolCalls, serviceWrite) {
					t.Errorf("the client got %d %+v, want 200 %+v", w.Code, got.message.ToolCalls, serviceWrite)
				}
				checkResultDrift(t, w, sub, x.log.String(), dataDir, tc.wantClass)
			})
		})
	}
}

// With the candidate switch off, the endpoint does not look at the forms of the results.
func TestAnUnknownResultChangesNothingWithTheSwitchOff(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		dataDir := t.TempDir()
		h := ChatCompletions{FormChecks: true, Sessions: session.NewStore(session.Options{DataDir: dataDir})}
		x := switchedRoute(t, h, func(int, *http.Request) (*http.Response, error) {
			return wireResponse(200, engineWire(t, modelWrite, "tool_calls", openai.Usage{PromptTokens: 9, CompletionTokens: 4}, stream)), nil
		})
		sub := events.Default.Subscribe()
		defer events.Default.Unsubscribe(sub)
		body := recordedRequest(t, 4, stream, resultOfTotal("call_a", "write", "Saved: total.py")...)

		w := x.post(body)

		if got := readClient(t, w.Body.String(), stream); w.Code != 200 || !sameCalls(t, got.message.ToolCalls, modelWrite.ToolCalls) {
			t.Errorf("the client got %d %+v, want 200 %+v", w.Code, got.message.ToolCalls, modelWrite.ToolCalls)
		}
		checkResultDrift(t, w, sub, x.log.String(), dataDir, "")
		var sent, engineGot struct{ Messages, Tools []any }
		if err := errors.Join(json.Unmarshal(body, &sent), json.Unmarshal(x.generations[0], &engineGot)); err != nil {
			t.Fatal(err)
		}
		if len(x.generations) != 1 || !reflect.DeepEqual(engineGot, sent) {
			t.Errorf("the engine got %+v, want the messages and the tools of the client %+v", engineGot, sent)
		}
	})
}

// With the candidate switch off, the engine gets the same request from each client.
func TestTheUserAgentDoesNotChangeTheEngineRequestWithTheSwitchOff(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		x := switchedRoute(t, ChatCompletions{FormChecks: true}, func(int, *http.Request) (*http.Response, error) {
			return wireResponse(200, engineWire(t, modelWrite, "tool_calls", openai.Usage{PromptTokens: 9, CompletionTokens: 4}, stream)), nil
		})
		body := recordedRequest(t, 4, stream)

		x.postFrom(recordedUserAgent, body)
		x.postFrom("opencode/latest/2.5.1/cli", body)

		if len(x.generations) != 2 || !bytes.Equal(x.generations[0], x.generations[1]) {
			t.Errorf("the engine got %d requests, want two equal ones", len(x.generations))
		}
	})
}
