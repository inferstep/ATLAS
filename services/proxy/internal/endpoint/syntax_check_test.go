package endpoint

import (
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"reflect"
	"strings"
	"testing"
	"time"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

// brokenTotal has 10 lines, and its line 4 has no colon. parserError is what the V3 service of these tests says of it.
var brokenTotal = strings.Replace(modelTotal, "read_numbers(path):", "read_numbers(path)", 1)

const parserError = `File \"app.py\", line 4\nSyntaxError: expected ':'`

func write(id, path, content string) openai.ToolCall {
	return toolCall(id, "write", map[string]string{"path": path, "content": content})
}

// parseService is a V3 service for the parse check. Only brokenTotal does not parse, and only a .py file is parsed.
type parseService struct {
	url   string
	paths []string // The path of each request, in order.
}

func newParseService(t *testing.T) *parseService {
	t.Helper()
	service := &parseService{}
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var request struct{ Path, Source string }
		if err := json.NewDecoder(r.Body).Decode(&request); err != nil || r.URL.Path != "/internal/parse_check" {
			t.Errorf("the V3 service got a bad request to %s: %v", r.URL.Path, err)
		}
		service.paths = append(service.paths, request.Path)
		switch {
		case !strings.HasSuffix(request.Path, ".py"):
			_, _ = io.WriteString(w, `{"status":"not_checked","error":""}`)
		case request.Source == brokenTotal:
			_, _ = io.WriteString(w, `{"status":"failed","error":"`+parserError+`"}`)
		default:
			_, _ = io.WriteString(w, `{"status":"passed","error":""}`)
		}
	}))
	t.Cleanup(srv.Close)
	service.url = srv.URL
	return service
}

func TestSyntaxCheckGivesTheClientTheRepairedFile(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		dataDir := t.TempDir()
		service := newParseService(t)
		check := call("call_1", "shell", `{"command":"python3 total.py"}`)
		first := replyOf(write("call_0", "total.py", brokenTotal), check)
		second := replyOf(write("new_0", "total.py", modelTotal), call("new_1", "shell", check.Function.Arguments))
		x := repliesRoute(t, ChatCompletions{FormChecks: true, SyntaxCheck: true, V3URL: service.url,
			Sessions: session.NewStore(session.Options{DataDir: dataDir})}, stream, first, second)

		w := x.post(recordedRequest(t, 2, stream))

		got := readClient(t, w.Body.String(), stream)
		want := []openai.ToolCall{write("call_0", "total.py", modelTotal), check} // With the call identifiers of the first reply.
		if w.Code != 200 || got.finish != "tool_calls" || !reflect.DeepEqual(got.message.ToolCalls, want) {
			t.Errorf("client got %d %s %+v, want %+v", w.Code, got.finish, got.message.ToolCalls, want)
		}
		if len(x.generations) != 2 {
			t.Fatalf("%d model requests, want 2", len(x.generations))
		}
		for _, part := range []string{`Call 1, check syntax, field \"/content\": the text does not parse: `, "line 4", "expected ':'"} {
			if !strings.Contains(string(x.generations[1]), part) {
				t.Errorf("the repair request does not hold %q", part)
			}
		}
		if decisions := checkDecisions(savedOpenRequest(t, dataDir), "syntax"); !reflect.DeepEqual(decisions, []string{"repair c1", "attempt c2", "pass c2"}) {
			t.Errorf("the session record has the syntax decisions %q", decisions)
		}
	})
}

func TestSyntaxCheckLogsOnlyTheCallAndCounts(t *testing.T) {
	x := repliesRoute(t, ChatCompletions{FormChecks: true, SyntaxCheck: true, V3URL: newParseService(t).url}, false,
		replyOf(write("call_0", "total.py", brokenTotal)), replyOf(write("call_0", "total.py", modelTotal)))

	x.post(recordedRequest(t, 2, false))

	log := x.log.String()
	if !strings.Contains(log, `"check":"syntax","call":1`) || !strings.Contains(log, `"check":"syntax","written":1,"parsed":1,"failed":1`) {
		t.Errorf("the log has no line with the check, the call and the counts:\n%s", log)
	}
	for _, private := range []string{"total.py", "app.py", "read_numbers", "SyntaxError", "line 4"} {
		if strings.Contains(log, private) {
			t.Errorf("the log holds %q", private)
		}
	}
}

// The client gets the first reply, and the engine gets one repair request.
func TestSyntaxCheckKeepsTheReplyWhenTheRepairIsNotGood(t *testing.T) {
	text := "Now I write the file."
	run := call("call_1", "shell", `{"command":"python3 total.py"}`)
	first := replyOf(write("call_0", "total.py", brokenTotal), run)
	withText := replyOf(write("call_0", "total.py", modelTotal), run)
	withText.Content = &text
	oneMoreArgument := toolCall("call_0", "write", map[string]string{"path": "total.py", "content": modelTotal, "mode": "0755"})
	for name, repaired := range map[string]openai.AssistantReply{
		"the same text":         first,
		"another path":          replyOf(write("call_0", "sum.py", modelTotal), run),
		"one more argument":     replyOf(oneMoreArgument, run),
		"visible text":          withText,
		"another sibling call":  replyOf(write("call_0", "total.py", modelTotal), call("call_1", "shell", `{"command":"rm total.py"}`)),
		"one call less":         replyOf(write("call_0", "total.py", modelTotal)),
		"a file that is simple": replyOf(write("call_0", "total.py", "print(15)\n"), run), // Fewer than 10 lines get no check.
	} {
		t.Run(name, func(t *testing.T) {
			eachWireFormat(t, func(t *testing.T, stream bool) {
				dataDir := t.TempDir()
				x := repliesRoute(t, ChatCompletions{FormChecks: true, SyntaxCheck: true, V3URL: newParseService(t).url,
					Sessions: session.NewStore(session.Options{DataDir: dataDir})}, stream, first, repaired)

				w := x.post(recordedRequest(t, 2, stream))

				got := readClient(t, w.Body.String(), stream)
				if w.Code != 200 || got.failure != "" || got.finish != "tool_calls" || !sameReply(got.message, first) {
					t.Errorf("client got %d %q %s %+v, want the first reply", w.Code, got.failure, got.finish, got.message)
				}
				if len(x.generations) != 2 {
					t.Errorf("%d model requests, want 2", len(x.generations))
				}
				if decisions := checkDecisions(savedOpenRequest(t, dataDir), "syntax"); !reflect.DeepEqual(decisions, []string{"repair c1", "attempt c2", "reject c2"}) {
					t.Errorf("the session record has the syntax decisions %q", decisions)
				}
			})
		})
	}
}

// The V3 service parses the first text and then stops, so nobody can check the repaired text.
func TestSyntaxCheckKeepsTheReplyWhenTheServiceStopsBeforeTheSecondCheck(t *testing.T) {
	requests := 0
	service := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		requests++
		if requests > 1 {
			w.WriteHeader(http.StatusServiceUnavailable)
			return
		}
		_, _ = io.WriteString(w, `{"status":"failed","error":"`+parserError+`"}`)
	}))
	defer service.Close()
	first := replyOf(write("call_0", "total.py", brokenTotal))
	x := repliesRoute(t, ChatCompletions{FormChecks: true, SyntaxCheck: true, V3URL: service.URL}, false,
		first, replyOf(write("call_0", "total.py", modelTotal)))

	w := x.post(recordedRequest(t, 2, false))

	got := readClient(t, w.Body.String(), false)
	if w.Code != 200 || !sameReply(got.message, first) || len(x.generations) != 2 || requests != 2 {
		t.Errorf("client got %d %+v after %d model requests and %d parse requests, want the first reply after 2 and 2",
			w.Code, got.message, len(x.generations), requests)
	}
}

// One reply has an edit that cannot apply and a file that does not parse. One repair request names both.
func TestEditAndFileShareOneRepair(t *testing.T) {
	eachWireFormat(t, func(t *testing.T, stream bool) {
		dataDir := t.TempDir()
		first := replyOf(call("call_0", "edit", editOfMissingText), write("call_1", "sum.py", brokenTotal))
		repaired := replyOf(call("call_0", "edit", editOfTotal), write("call_1", "sum.py", modelTotal))
		x := repliesRoute(t, ChatCompletions{FormChecks: true, ApplyGate: true, SyntaxCheck: true, V3URL: newParseService(t).url,
			Sessions: session.NewStore(session.Options{DataDir: dataDir})}, stream, first, repaired)

		w := x.post(recordedRequest(t, 4, stream, wroteTotal(modelTotal)...))

		got := readClient(t, w.Body.String(), stream)
		if w.Code != 200 || !sameReply(got.message, repaired) || len(x.generations) != 2 {
			t.Fatalf("client got %d %+v after %d model requests, want the repaired reply after 2", w.Code, got.message, len(x.generations))
		}
		repair := string(x.generations[1])
		if !strings.Contains(repair, "Call 1, check apply,") || !strings.Contains(repair, "Call 2, check syntax,") {
			t.Errorf("the repair request does not name both failures")
		}
		saved := savedOpenRequest(t, dataDir)
		if decisions := checkDecisions(saved, "apply"); !reflect.DeepEqual(decisions, []string{"repair c1", "attempt c2", "pass c2"}) {
			t.Errorf("the session record has the apply decisions %q", decisions)
		}
		if decisions := checkDecisions(saved, "syntax"); !reflect.DeepEqual(decisions, []string{"repair c1", "pass c2"}) {
			t.Errorf("the session record has the syntax decisions %q", decisions)
		}
	})
}

// Two form repairs use the limit, so the file gets no repair.
func TestSyntaxCheckStartsNoRepairAfterTwoFormRepairs(t *testing.T) {
	formRepaired := replyOf(write("call_0", "total.py", brokenTotal))
	malformed := replyOf(call("call_0", "write", strings.TrimSuffix(formRepaired.ToolCalls[0].Function.Arguments, "}")))
	dataDir := t.TempDir()
	x := repliesRoute(t, ChatCompletions{FormChecks: true, SyntaxCheck: true, V3URL: newParseService(t).url,
		Sessions: session.NewStore(session.Options{DataDir: dataDir})}, false, malformed, malformed, formRepaired)

	w := x.post(recordedRequest(t, 2, false))

	got := readClient(t, w.Body.String(), false)
	if w.Code != 200 || !sameReply(got.message, formRepaired) || len(x.generations) != 3 {
		t.Errorf("client got %d %+v after %d model requests, want the reply of the second form repair after 3", w.Code, got.message, len(x.generations))
	}
	if decisions := checkDecisions(savedOpenRequest(t, dataDir), "syntax"); !reflect.DeepEqual(decisions, []string{"reject c3"}) {
		t.Errorf("the session record has the syntax decisions %q", decisions)
	}
}

func TestSyntaxCheckStartsNoRepairWithNoTokensLeft(t *testing.T) {
	first := replyOf(write("call_0", "total.py", brokenTotal))
	x := repliesRoute(t, ChatCompletions{FormChecks: true, SyntaxCheck: true, V3URL: newParseService(t).url}, false, first)
	var request map[string]any
	if err := json.Unmarshal(recordedRequest(t, 2, false), &request); err != nil {
		t.Fatal(err)
	}
	request["max_completion_tokens"] = 4 // The first reply uses 4 tokens.

	w := x.post(wireJSON(t, request))

	got := readClient(t, w.Body.String(), false)
	if w.Code != 200 || !sameReply(got.message, first) || len(x.generations) != 1 {
		t.Errorf("client got %d %+v after %d model requests, want the first reply after 1", w.Code, got.message, len(x.generations))
	}
}

// Each row is a reply or a client for which the V3 service gets no request.
func TestSyntaxCheckSendsNoRequest(t *testing.T) {
	broken := replyOf(write("call_0", "total.py", brokenTotal))
	on := ChatCompletions{FormChecks: true, SyntaxCheck: true}
	for _, tc := range []struct {
		name      string
		switches  ChatCompletions
		userAgent string
		reply     openai.AssistantReply
	}{
		{"the switch is off", ChatCompletions{FormChecks: true}, recordedUserAgent, broken},
		{"the form check is off", ChatCompletions{LoopChecks: true, SyntaxCheck: true}, recordedUserAgent, broken},
		{"another client", on, "curl/8.5.0", broken},
		{"an edit", on, recordedUserAgent, replyOf(call("call_0", "edit", editOfTotal))},
		{"a shell command", on, recordedUserAgent, replyOf(call("call_0", "shell", `{"command":"python3 total.py"}`))},
		{"a JSON file", on, recordedUserAgent, replyOf(write("call_0", "total.json", brokenTotal))},
		{"a Python file with 9 lines", on, recordedUserAgent, replyOf(write("call_0", "total.py", strings.Repeat("x = (\n", 8)+"x = ("))},
		{"an empty path", on, recordedUserAgent, replyOf(write("call_0", "", brokenTotal))},
	} {
		t.Run(tc.name, func(t *testing.T) {
			eachWireFormat(t, func(t *testing.T, stream bool) {
				service, dataDir := newParseService(t), t.TempDir()
				tc.switches.V3URL, tc.switches.Sessions = service.url, session.NewStore(session.Options{DataDir: dataDir})
				x := repliesRoute(t, tc.switches, stream, tc.reply)

				w := x.postFrom(tc.userAgent, recordedRequest(t, 4, stream, wroteTotal(modelTotal)...))

				got := readClient(t, w.Body.String(), stream)
				if w.Code != 200 || !sameReply(got.message, tc.reply) || len(x.generations) != 1 {
					t.Errorf("client got %d %+v after %d model requests, want the reply of the model after 1", w.Code, got.message, len(x.generations))
				}
				if decisions := checkDecisions(savedOpenRequest(t, dataDir), "syntax"); len(service.paths) != 0 || len(decisions) != 0 {
					t.Errorf("%d requests to the V3 service and the syntax decisions %q, want none", len(service.paths), decisions)
				}
			})
		})
	}
}

// Each row is a code file that nobody parses. The client gets the reply of the model, and the record says not_checked.
func TestSyntaxCheckChangesNothingWithoutAParse(t *testing.T) {
	defer func(limit time.Duration) { parseLimit = limit }(parseLimit)
	parseLimit = 100 * time.Millisecond
	unavailable := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusServiceUnavailable)
	}))
	defer unavailable.Close()
	stopped := httptest.NewServer(http.NotFoundHandler())
	stopped.Close()
	slowRequests := make(chan bool, 4)
	slow := httptest.NewServer(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
		slowRequests <- true
		_, _ = io.Copy(io.Discard, r.Body) // The server sees that the caller left only after it read the body.
		<-r.Context().Done()
	}))
	defer slow.Close()
	twoFiles := replyOf(write("call_0", "total.py", brokenTotal), write("call_1", "sum.py", brokenTotal))
	for _, tc := range []struct {
		name, v3URL string
		reply       openai.AssistantReply
	}{
		{"a TypeScript file", newParseService(t).url, replyOf(write("call_0", "total.ts", brokenTotal))},
		{"no address", "", twoFiles},
		{"status 503", unavailable.URL, twoFiles},
		{"a refused connection", stopped.URL, twoFiles},
		{"no answer in time", slow.URL, twoFiles},
	} {
		t.Run(tc.name, func(t *testing.T) {
			dataDir := t.TempDir()
			x := repliesRoute(t, ChatCompletions{FormChecks: true, SyntaxCheck: true, V3URL: tc.v3URL,
				Sessions: session.NewStore(session.Options{DataDir: dataDir})}, false, tc.reply)

			w := x.post(recordedRequest(t, 2, false))

			got := readClient(t, w.Body.String(), false)
			if w.Code != 200 || got.failure != "" || !sameReply(got.message, tc.reply) || len(x.generations) != 1 {
				t.Errorf("client got %d %q %+v after %d model requests, want the reply of the model after 1", w.Code, got.failure, got.message, len(x.generations))
			}
			saved := savedOpenRequest(t, dataDir)
			if decisions := checkDecisions(saved, "syntax"); !reflect.DeepEqual(decisions, []string{"not_checked c1"}) || saved.Level != 1 {
				t.Errorf("the session record has the syntax decisions %q and level %d, want not_checked and level 1", decisions, saved.Level)
			}
			if strings.Contains(x.log.String(), "level_down") || strings.Contains(x.log.String(), "total.") {
				t.Errorf("the log has another level or the path of a file:\n%s", x.log.String())
			}
		})
	}
	if len(slowRequests) != 1 {
		t.Errorf("the slow service got %d requests, want 1: one time limit covers both files", len(slowRequests))
	}
}

// One file parses, and the V3 service has no parser for the other one.
func TestSyntaxCheckRecordsAPassWhenOneFileParses(t *testing.T) {
	dataDir := t.TempDir()
	reply := replyOf(write("call_0", "total.ts", brokenTotal), write("call_1", "total.py", modelTotal))
	x := repliesRoute(t, ChatCompletions{FormChecks: true, SyntaxCheck: true, V3URL: newParseService(t).url,
		Sessions: session.NewStore(session.Options{DataDir: dataDir})}, false, reply)

	w := x.post(recordedRequest(t, 2, false))

	if got := readClient(t, w.Body.String(), false); !sameReply(got.message, reply) || len(x.generations) != 1 {
		t.Errorf("client got %+v after %d model requests, want the reply of the model after 1", got.message, len(x.generations))
	}
	if decisions := checkDecisions(savedOpenRequest(t, dataDir), "syntax"); !reflect.DeepEqual(decisions, []string{"pass c1"}) {
		t.Errorf("the session record has the syntax decisions %q", decisions)
	}
}

func TestClientLeavesDuringTheSyntaxCheck(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	service := httptest.NewServer(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
		_, _ = io.Copy(io.Discard, r.Body)
		cancel()
		<-r.Context().Done()
	}))
	defer service.Close()
	x := repliesRoute(t, ChatCompletions{FormChecks: true, SyntaxCheck: true, V3URL: service.URL}, true,
		replyOf(write("call_0", "total.py", brokenTotal)))

	w, done := startFormStream(ctx, x.handler, recordedRequest(t, 2, true))
	<-done

	if len(x.generations) != 1 || strings.Contains(w.Body.String(), "tool_calls") || !strings.Contains(x.log.String(), `"outcome":"client_gone"`) {
		t.Errorf("%d model requests, want 1, no call for the client and the outcome client_gone:\n%s", len(x.generations), x.log.String())
	}
}

func TestSyntaxCheckKeepsTheReplyAfterAnInternalError(t *testing.T) {
	defer func(transport http.RoundTripper) { http.DefaultTransport = transport }(http.DefaultTransport)
	http.DefaultTransport = transportFunc(func(*http.Request) (*http.Response, error) { panic("forced") })
	first := replyOf(write("call_0", "total.py", brokenTotal))
	x := repliesRoute(t, ChatCompletions{FormChecks: true, SyntaxCheck: true, V3URL: "http://v3.invalid"}, false, first)

	w := x.post(recordedRequest(t, 2, false))

	got := readClient(t, w.Body.String(), false)
	if w.Code != 200 || got.failure != "" || !sameReply(got.message, first) || len(x.generations) != 1 {
		t.Errorf("client got %d %q %+v after %d model requests, want the first reply after 1", w.Code, got.failure, got.message, len(x.generations))
	}
	if !strings.Contains(x.log.String(), `"msg":"apply check failed"`) {
		t.Errorf("the log has no line of the internal error:\n%s", x.log.String())
	}
}
