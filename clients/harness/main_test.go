package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

const testKey = "test-key-1234"

// startEndpoint starts an endpoint that gives the replies in their order and then repeats the last one.
// The channel gets the body of each request.
func startEndpoint(t *testing.T, replies ...string) (address string, requests chan string) {
	t.Helper()
	requests = make(chan string, 2*maxRequests)
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		body, _ := io.ReadAll(r.Body)
		requests <- string(body)
		fmt.Fprint(w, replies[0])
		if len(replies) > 1 {
			replies = replies[1:]
		}
	}))
	t.Cleanup(server.Close)
	return server.URL, requests
}

const doneReply = `data: {"choices":[{"delta":{"content":"Done."},"finish_reason":"stop"}]}` + "\n\ndata: [DONE]\n\n"

// callReply is a streamed reply with one tool call.
func callReply(tool, arguments string) string {
	return fmt.Sprintf(`data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"call-1","type":"function",`+
		`"function":{"name":%q,"arguments":%q}}]},"finish_reason":"tool_calls"}]}`, tool, arguments) + "\n\ndata: [DONE]\n\n"
}

func taskLine(workspace, mode string) string {
	return fmt.Sprintf(`{"message":"Do the task.","working_dir":%q,"mode":%q}`, workspace, mode)
}

// program is a running harness. A test writes its input lines and reads its event lines, as an extension does.
type program struct {
	t      *testing.T
	input  *io.PipeWriter
	events *bufio.Scanner
}

func startProgram(t *testing.T, address, task string) program {
	t.Helper()
	inputReader, input := io.Pipe()
	outputReader, output := io.Pipe()
	go func() {
		run(inputReader, output, address, testKey)
		output.Close()
	}()
	t.Cleanup(func() { input.Close() })
	p := program{t: t, input: input, events: bufio.NewScanner(outputReader)}
	p.write(task)
	return p
}

func (p program) write(line string) {
	p.t.Helper()
	if _, err := io.WriteString(p.input, line+"\n"); err != nil {
		p.t.Fatal(err)
	}
}

// expect reads one event for each line and compares them.
func (p program) expect(lines ...string) {
	p.t.Helper()
	for _, want := range lines {
		if !p.events.Scan() {
			p.t.Fatalf("the output ended before %s", want)
		}
		if got := p.events.Text(); got != want {
			p.t.Fatalf("wrong event\n got %s\nwant %s", got, want)
		}
	}
}

func (p program) expectEnd() {
	p.t.Helper()
	if p.events.Scan() {
		p.t.Fatalf("an event after the end: %s", p.events.Text())
	}
}

func TestTextArrivesPieceByPiece(t *testing.T) {
	sendRest := make(chan struct{})
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		fmt.Fprint(w, `data: {"choices":[{"delta":{"reasoning_content":"A greeting."}}]}`+"\n\n")
		fmt.Fprint(w, `data: {"choices":[{"delta":{"content":"Hel"}}]}`+"\n\n")
		w.(http.Flusher).Flush()
		<-sendRest
		fmt.Fprint(w, ": keepalive\n\n")
		fmt.Fprint(w, `data: {"choices":[{"delta":{"content":"lo"},"finish_reason":"stop"}]}`+"\n\ndata: [DONE]\n\n")
	}))
	defer server.Close()

	p := startProgram(t, server.URL, taskLine(t.TempDir(), "default"))
	p.expect(
		`{"type":"reasoning_token","data":{"text":"A greeting."}}`,
		`{"type":"text","data":{"content":"Hel"}}`,
	)
	close(sendRest)
	p.expect(
		`{"type":"text","data":{"content":"lo"}}`,
		`{"type":"done","data":{"status":"completed","summary":""}}`,
	)
	p.expectEnd()
}

func TestRequest(t *testing.T) {
	requests := make(chan *http.Request, 1)
	bodies := make(chan []byte, 1)
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		body, _ := io.ReadAll(r.Body)
		requests <- r
		bodies <- body
		fmt.Fprint(w, doneReply)
	}))
	defer server.Close()

	p := startProgram(t, server.URL+"/", fmt.Sprintf(`{"message":"And now?","working_dir":%q,
		"history":[{"role":"user","content":"Hi"},{"role":"assistant","content":"Hello"}]}`, t.TempDir()))
	p.expect(`{"type":"text","data":{"content":"Done."}}`, `{"type":"done","data":{"status":"completed","summary":""}}`)

	request := <-requests
	if got := request.Method + " " + request.URL.Path; got != "POST /v1/chat/completions" {
		t.Errorf("wrong route: %s", got)
	}
	if got := request.Header.Get("Authorization"); got != "Bearer "+testKey {
		t.Errorf("wrong Authorization header: %s", got)
	}
	if got := request.Header.Get("User-Agent"); got != "atlas-harness" {
		t.Errorf("wrong User-Agent: %s", got)
	}
	var body struct {
		Stream   bool
		Messages []message
		Tools    []struct{ Function struct{ Name string } }
	}
	if err := json.Unmarshal(<-bodies, &body); err != nil {
		t.Fatal(err)
	}
	if !body.Stream {
		t.Error("the request does not ask for a stream")
	}
	if got := fmt.Sprint(body.Messages[1:]); got != "[{user Hi  [] } {assistant Hello  [] } {user And now?  [] }]" {
		t.Errorf("wrong messages after the system message: %s", got)
	}
	if got := fmt.Sprint(body.Tools); got != "[{{list_files}} {{read_file}} {{write_file}} {{edit_file}} {{delete_file}}]" {
		t.Errorf("wrong tools: %s", got)
	}
}

func TestModelDoesNotGetTheTextBeforeTheChange(t *testing.T) {
	workspace := t.TempDir()
	os.WriteFile(filepath.Join(workspace, "note.txt"), []byte("violet"), 0o600)
	address, requests := startEndpoint(t, callReply("write_file", `{"path":"note.txt","content":"new"}`), doneReply)

	p := startProgram(t, address, taskLine(workspace, "accept-edits"))
	p.expect(
		`{"type":"tool_call","data":{"args":{"path":"note.txt","content":"new"},"name":"write_file","turn":1}}`,
		`{"type":"tool_result","data":{"data":{"before":"violet","summary":"Wrote note.txt (3 bytes)."},"success":true,"tool":"write_file"}}`,
		`{"type":"text","data":{"content":"Done."}}`,
		`{"type":"done","data":{"status":"completed","summary":""}}`,
	)

	<-requests
	second := <-requests
	if !strings.Contains(second, `{"role":"tool","content":"Wrote note.txt (3 bytes).","tool_call_id":"call-1"}`) {
		t.Errorf("wrong result for the model: %s", second)
	}
	if strings.Contains(second, "violet") {
		t.Errorf("the model gets the old text: %s", second)
	}
}

func TestReadResultDoesNotShowTheKey(t *testing.T) {
	workspace := t.TempDir()
	os.WriteFile(filepath.Join(workspace, "key.txt"), []byte(testKey), 0o600)
	address, requests := startEndpoint(t, callReply("read_file", `{"path":"key.txt"}`), doneReply)

	p := startProgram(t, address, taskLine(workspace, "default"))
	p.expect(
		`{"type":"tool_call","data":{"args":{"path":"key.txt"},"name":"read_file","turn":1}}`,
		`{"type":"tool_result","data":{"data":{"content":"[key]"},"success":true,"tool":"read_file"}}`,
		`{"type":"text","data":{"content":"Done."}}`,
		`{"type":"done","data":{"status":"completed","summary":""}}`,
	)

	<-requests
	second := <-requests
	if !strings.Contains(second, `{"role":"tool","content":"test-key-1234","tool_call_id":"call-1"}`) {
		t.Errorf("wrong result for the model: %s", second)
	}
}

func TestReasoningGoesBackWithItsMessage(t *testing.T) {
	workspace := t.TempDir()
	os.WriteFile(filepath.Join(workspace, "note.txt"), []byte("violet"), 0o600)
	// The arguments of the call arrive in two pieces.
	address, requests := startEndpoint(t,
		`data: {"choices":[{"delta":{"reasoning_content":"I read it."}}]}`+"\n\n"+
			`data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"call-1","type":"function","function":{"name":"read_file","arguments":"{\"path\":"}}]}}]}`+"\n\n"+
			`data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"\"note.txt\"}"}}]},"finish_reason":"tool_calls"}]}`+"\n\ndata: [DONE]\n\n",
		doneReply)

	p := startProgram(t, address, taskLine(workspace, "default"))
	p.expect(
		`{"type":"reasoning_token","data":{"text":"I read it."}}`,
		`{"type":"tool_call","data":{"args":{"path":"note.txt"},"name":"read_file","turn":1}}`,
		`{"type":"tool_result","data":{"data":{"content":"violet"},"success":true,"tool":"read_file"}}`,
		`{"type":"text","data":{"content":"Done."}}`,
		`{"type":"done","data":{"status":"completed","summary":""}}`,
	)

	<-requests
	second := <-requests
	want := `{"role":"assistant","content":"","reasoning_content":"I read it.","tool_calls":[{"id":"call-1","type":"function",` +
		`"function":{"name":"read_file","arguments":"{\"path\":\"note.txt\"}"}}]},{"role":"tool","content":"violet","tool_call_id":"call-1"}`
	if !strings.Contains(second, want) {
		t.Errorf("the second request does not hold %s:\n%s", want, second)
	}
}

func TestWrongStartGivesAnErrorAndSendsNoRequest(t *testing.T) {
	address, requests := startEndpoint(t, doneReply)
	workspace := t.TempDir()
	missing := filepath.Join(workspace, "missing")
	tests := []struct {
		name, input, address, key, want string
	}{
		{"relative working_dir", taskLine("project", "yolo"), address, testKey, `working_dir is not an absolute path: \"project\"`},
		{"missing working_dir", taskLine(missing, "yolo"), address, testKey, "the workspace does not open: "},
		{"no address", taskLine(workspace, "yolo"), "", testKey, "ATLAS_PROXY_URL is not set"},
		{"no key", taskLine(workspace, "yolo"), address, "", "ATLAS_API_KEY is not set"},
		{"no JSON", "hello", address, testKey, "the first input line is not a task: "},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			var output strings.Builder
			run(strings.NewReader(test.input), &output, test.address, test.key)

			if !strings.HasPrefix(output.String(), `{"type":"error","data":{"error":"`+test.want) {
				t.Errorf("wrong error event: %s", output.String())
			}
			if !strings.HasSuffix(output.String(), `{"type":"done","data":{"status":"failed","summary":""}}`+"\n") {
				t.Errorf("wrong last event: %s", output.String())
			}
			if len(requests) != 0 {
				t.Error("a request went out")
			}
		})
	}
}

func TestStatusOtherThan200DoesNotShowTheKey(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusUnauthorized)
		fmt.Fprintf(w, `{"error":{"message":"Wrong header: %s"}}`, r.Header.Get("Authorization"))
	}))
	defer server.Close()

	p := startProgram(t, server.URL, taskLine(t.TempDir(), "default"))
	p.expect(
		`{"type":"error","data":{"error":"the endpoint answered with status 401 Unauthorized: Wrong header: Bearer [key]"}}`,
		`{"type":"done","data":{"status":"failed","summary":""}}`,
	)
	p.expectEnd()
}

func TestBrokenStream(t *testing.T) {
	tests := []struct {
		name, stream, want string
	}{
		{"no [DONE]", "", "the stream ended without [DONE]"},
		{"error in the stream", `data: {"error":{"message":"The engine stopped."}}` + "\n\n", "the endpoint stopped the stream: The engine stopped."},
		{"wrong index", `data: {"choices":[{"delta":{"tool_calls":[{"index":7}]}}]}` + "\n\n", "the stream has a tool call with the wrong index 7"},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			address, _ := startEndpoint(t, `data: {"choices":[{"delta":{"content":"Hel"}}]}`+"\n\n"+test.stream)

			p := startProgram(t, address, taskLine(t.TempDir(), "default"))
			p.expect(
				`{"type":"text","data":{"content":"Hel"}}`,
				`{"type":"error","data":{"error":"`+test.want+`"}}`,
				`{"type":"done","data":{"status":"failed","summary":""}}`,
			)
			p.expectEnd()
		})
	}
}

func TestInvalidArgumentsGoBackToTheModel(t *testing.T) {
	address, requests := startEndpoint(t, callReply("write_file", `{"path":"a.txt`), doneReply)

	p := startProgram(t, address, taskLine(t.TempDir(), "yolo"))
	p.expect(
		`{"type":"tool_call","data":{"args":{"path":""},"name":"write_file","turn":1}}`,
		`{"type":"tool_result","data":{"error":"the arguments are not valid JSON for this tool: unexpected end of JSON input","success":false,"tool":"write_file"}}`,
		`{"type":"text","data":{"content":"Done."}}`,
		`{"type":"done","data":{"status":"completed","summary":""}}`,
	)

	<-requests
	second := <-requests
	want := `"function":{"name":"write_file","arguments":"{}"}}]},{"role":"tool","content":"Error: the arguments are not valid JSON`
	if !strings.Contains(second, want) {
		t.Errorf("the second request does not hold %s:\n%s", want, second)
	}
}

func TestTokenLimitIsIncompleteAndRunsNoCall(t *testing.T) {
	workspace := t.TempDir()
	cutCall := strings.Replace(callReply("write_file", `{"path":"a.txt","content":"x"}`), `"finish_reason":"tool_calls"`, `"finish_reason":"length"`, 1)
	address, _ := startEndpoint(t, cutCall)

	p := startProgram(t, address, taskLine(workspace, "yolo"))
	p.expect(`{"type":"done","data":{"reason":"The reply reached the token limit.","status":"incomplete","summary":""}}`)
	p.expectEnd()
	expectNoFile(t, filepath.Join(workspace, "a.txt"))
}

func TestRequestLimitIsIncomplete(t *testing.T) {
	address, requests := startEndpoint(t, callReply("list_files", `{}`))

	p := startProgram(t, address, taskLine(t.TempDir(), "default"))
	for turn := 1; turn <= maxRequests; turn++ {
		p.expect(
			fmt.Sprintf(`{"type":"tool_call","data":{"args":{"path":""},"name":"list_files","turn":%d}}`, turn),
			`{"type":"tool_result","data":{"data":{"entries":[]},"success":true,"tool":"list_files"}}`,
		)
	}
	p.expect(`{"type":"done","data":{"reason":"The task reached the limit of 50 requests.","status":"incomplete","summary":""}}`)
	if len(requests) != maxRequests {
		t.Errorf("%d requests went out", len(requests))
	}
}

func TestClosedInputEndsAnOpenPermissionRequest(t *testing.T) {
	workspace := t.TempDir()
	address, requests := startEndpoint(t, callReply("write_file", `{"path":"a.txt","content":"x"}`))

	p := startProgram(t, address, taskLine(workspace, "default"))
	p.expect(
		`{"type":"tool_call","data":{"args":{"path":"a.txt","content":"x"},"name":"write_file","turn":1}}`,
		`{"type":"permission_request","data":{"args":{"path":"a.txt","content":"x"},"message":"Allow write_file for a.txt?","tool_call_id":"permission-1","tool_name":"write_file"}}`,
	)
	p.input.Close()
	p.expect(`{"type":"done","data":{"reason":"The input closed, or an answer line was not valid.","status":"stopped","summary":""}}`)
	p.expectEnd()
	expectNoFile(t, filepath.Join(workspace, "a.txt"))
	if len(requests) != 1 {
		t.Errorf("%d requests went out", len(requests))
	}
}

func TestInvalidAnswerStopsTheTask(t *testing.T) {
	for _, line := range []string{`hello`, `{"decision":true}`} {
		t.Run(line, func(t *testing.T) {
			workspace := t.TempDir()
			address, _ := startEndpoint(t, callReply("write_file", `{"path":"a.txt","content":"x"}`))

			p := startProgram(t, address, taskLine(workspace, "default"))
			p.expect(
				`{"type":"tool_call","data":{"args":{"path":"a.txt","content":"x"},"name":"write_file","turn":1}}`,
				`{"type":"permission_request","data":{"args":{"path":"a.txt","content":"x"},"message":"Allow write_file for a.txt?","tool_call_id":"permission-1","tool_name":"write_file"}}`,
			)
			p.write(line)
			p.expect(`{"type":"done","data":{"reason":"The input closed, or an answer line was not valid.","status":"stopped","summary":""}}`)
			p.expectEnd()
			expectNoFile(t, filepath.Join(workspace, "a.txt"))
		})
	}
}

func expectNoFile(t *testing.T, path string) {
	t.Helper()
	if _, err := os.Lstat(path); !os.IsNotExist(err) {
		t.Errorf("%s exists", path)
	}
}

func expectText(t *testing.T, path, want string) {
	t.Helper()
	got, err := os.ReadFile(path)
	if err != nil || string(got) != want {
		t.Errorf("%s holds %q (%v), want %q", path, got, err, want)
	}
}
