package main

import (
	"encoding/json"
	"fmt"
	"io"
	"log/slog"
	"maps"
	"net/http"
	"net/http/httptest"
	"os"
	"reflect"
	"slices"
	"strings"
	"sync"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint"
	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

// matrixCase is one client request and the stream that the fake engine answers.
type matrixCase struct {
	name    string
	request json.RawMessage
	reply   string
}

// sentRequest is one request that the endpoint sent to the model or to the slots of the engine.
type sentRequest struct{ to, caseName, body string }

// clientReply is the reply that the client got for one case.
type clientReply struct {
	status int
	stream string
}

// TestSwitchMatrix replays the cases with each switch of the endpoint off and on, one switch at a time.
// All other switches keep their product position. Each bool field of the handler is a switch, so a new one joins by itself.
func TestSwitchMatrix(t *testing.T) {
	cases := append(recordedCases(t), mechanismCases(t)...)

	for _, field := range reflect.VisibleFields(reflect.TypeFor[endpoint.ChatCompletions]()) {
		if field.Type.Kind() != reflect.Bool {
			continue
		}
		t.Run(field.Name, func(t *testing.T) {
			t.Parallel()
			checkSwitch(t, field.Name, cases)
		})
	}
}

func checkSwitch(t *testing.T, name string, cases []matrixCase) {
	sent := map[string][]sentRequest{}
	for _, position := range []string{"off", "on"} {
		t.Run(position, func(t *testing.T) {
			requests, replies := replayWithSwitch(t, name, position == "on", cases)
			sent[position] = requests
			for i, c := range cases {
				status, stream := replies[i].status, replies[i].stream
				got, gotFinish := readReply(t, c.name, stream)
				want, wantFinish := readReply(t, c.name, c.reply)
				if status != http.StatusOK || !strings.HasSuffix(stream, "data: [DONE]\n\n") ||
					gotFinish != wantFinish || !reflect.DeepEqual(got, want) {
					t.Errorf("%s: the client got status %d and\n%s\nwant 200 and the complete reply of the engine\n%s", c.name, status, stream, c.reply)
				}
			}
		})
	}
	// SaveEngineRequests is a debug switch: it writes only to the session folder and changes no request.
	if name != "SaveEngineRequests" && slices.Equal(sent["off"], sent["on"]) {
		t.Errorf("no case shows the switch %s: the model gets the same requests in both positions. "+
			"Fix: add a case to mechanismCases that makes %s act.", name, name)
	}
}

// replayWithSwitch sends each case to the product handler with one switch in the given position.
// It gives the requests that the model and the slots of the engine received, and the reply that the client got for each case.
func replayWithSwitch(t *testing.T, name string, on bool, cases []matrixCase) ([]sentRequest, []clientReply) {
	t.Helper()
	var mu sync.Mutex
	var current matrixCase
	var sent []sentRequest
	// receive records a request and gives the reply of the engine for the current case.
	receive := func(to string, r *http.Request) string {
		body, err := io.ReadAll(r.Body)
		if err != nil {
			t.Error(err)
		}
		mu.Lock()
		defer mu.Unlock()
		sent = append(sent, sentRequest{to, current.name, string(body)})
		return current.reply
	}
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/health":
		case "/props":
			io.WriteString(w, `{"default_generation_settings":{"n_ctx":65536}}`)
		case "/apply-template", "/tokenize":
			io.WriteString(w, countingReply(t, r))
		case "/v1/chat/completions":
			w.Header().Set("Content-Type", "text/event-stream")
			io.WriteString(w, receive("model", r))
		default:
			receive("engine "+r.URL.RequestURI(), r) // A saved start asks for the slots. This engine has none.
			http.NotFound(w, r)
		}
	}))
	defer engine.Close()

	handler := productHandler("", engine.URL, serviceToken, 2)
	// The Close of a parallel subtest's server closes the idle connections of http.DefaultTransport, also under a running /health call.
	handler.Transport = engine.Client().Transport
	handler.ClientKey = func() string { return firstKey }
	handler.Logger = slog.New(slog.DiscardHandler)
	handler.SavedStartFolder = t.TempDir()
	handler.Sessions = session.NewStore(session.Options{DataDir: t.TempDir(), Compaction: profiles.Compaction})
	reflect.ValueOf(&handler).Elem().FieldByName(name).SetBool(on)
	mux := http.NewServeMux()
	handler.Register(mux)
	server := httptest.NewServer(mux)
	defer server.Close()

	var replies []clientReply
	for _, c := range cases {
		mu.Lock()
		current = c
		mu.Unlock()
		status, stream := send(t, http.MethodPost, server.URL+"/v1/chat/completions", firstKey, c.request)
		replies = append(replies, clientReply{status, stream})
	}
	mu.Lock()
	defer mu.Unlock()
	return sent, replies
}

// countingReply gives the reply of the engine to the two calls of a token count. Each prompt has 16384 tokens, the size from
// which masking replaces old tool results, and it fits in the slot.
// The system text and the tools alone, which a saved start counts, have 4096 tokens.
func countingReply(t *testing.T, r *http.Request) string {
	body, err := io.ReadAll(r.Body)
	if err != nil {
		t.Error(err)
	}
	switch {
	case strings.HasPrefix(string(body), `{"add_generation_prompt":false`):
		return `{"prompt":"only the system text and the tools"}`
	case r.URL.Path == "/apply-template":
		return `{"prompt":"the prompt of the request"}`
	case strings.Contains(string(body), "only the system text"):
		return `{"tokens":[0` + strings.Repeat(",0", 4095) + `]}`
	}
	return `{"tokens":[0` + strings.Repeat(",0", 16383) + `]}`
}

// readReply gives the message and the finish reason of a stream. A stream with no finish reason fails the test.
func readReply(t *testing.T, caseName, stream string) (openai.AssistantReply, string) {
	t.Helper()
	reply, err := openai.ReadSelected(strings.NewReader(stream), func(string) error { return nil })
	if err != nil {
		t.Fatalf("%s: %v in the stream:\n%s", caseName, err, stream)
	}
	message, _ := reply.Message()
	return message, reply.FinishReason
}

// recordedCases gives the recorded requests of the clients, each with its reply.
func recordedCases(t *testing.T) []matrixCase {
	t.Helper()
	var recordings map[string][]struct{ Request, Reply string }
	if err := json.Unmarshal(conformanceFile(t, "writer/recordings.json"), &recordings); err != nil {
		t.Fatal(err)
	}
	var replies map[string][]string
	if err := json.Unmarshal(conformanceFile(t, "writer/replies.json"), &replies); err != nil {
		t.Fatal(err)
	}
	var cases []matrixCase
	for _, client := range slices.Sorted(maps.Keys(recordings)) {
		for _, recording := range recordings[client] {
			cases = append(cases, matrixCase{recording.Request, conformanceFile(t, recording.Request), strings.Join(replies[recording.Reply], "")})
		}
	}
	if len(cases) == 0 {
		t.Fatal("writer/recordings.json has no recording")
	}
	return cases
}

// mechanismCases gives the cases that make a switch act when no recorded request does.
func mechanismCases(t *testing.T) []matrixCase {
	t.Helper()
	const code = "import sys\n\n\ndef read_numbers(path):\n    numbers = []\n    for line in open(path):\n" +
		"        numbers.append(int(line))\n    return numbers\n\n\nprint(sum(read_numbers(\"numbers.txt\")))\n"
	longTask := conformanceFile(t, "opencode/2.2.7-failed-runs/17.json")
	var request map[string]any
	if err := json.Unmarshal(longTask, &request); err != nil {
		t.Fatal(err)
	}
	start := request["messages"].([]any)[:2] // The system message and the task.
	request["messages"] = start
	newTask := encode(t, request)
	request["messages"] = append(slices.Clone(start),
		map[string]string{"role": "assistant", "content": "", "reasoning_content": "First read the file."},
		map[string]string{"role": "user", "content": profiles.Compaction.ClientRows[0]})
	cutReply := encode(t, request)

	// The client read the complete file, so the endpoint knows its text. The reply edits a text that is not in it.
	request["messages"] = append(slices.Clone(start),
		json.RawMessage(`{"role":"assistant","content":"","tool_calls":[{"id":"call_1","type":"function",`+
			`"function":{"name":"read","arguments":"{\"path\":\"notes.md\"}"}}]}`),
		map[string]string{"role": "tool", "tool_call_id": "call_1", "content": "Read file notes.md, lines 1-1\n1: One line."})
	fileRead := encode(t, request)

	// The reply writes total.py. The user forbids it, or the session wrote the same function to another file.
	request["messages"] = append(slices.Clone(start), map[string]string{"role": "user", "content": "Never change total.py."})
	forbiddenWrite := encode(t, request)
	request["messages"] = append(slices.Clone(start),
		map[string]any{"role": "assistant", "content": "", "tool_calls": []openai.ToolCall{{ID: "call_1", Type: "function",
			Function: openai.FunctionCall{Name: "write", Arguments: string(encode(t, map[string]string{"path": "numbers.py", "content": code}))}}}},
		map[string]string{"role": "tool", "tool_call_id": "call_1", "content": "Created file successfully: numbers.py"})
	functionWritten := encode(t, request)

	done := "Done."
	answer := engineStream(t, openai.Delta{Content: &done}, "stop")
	write := openai.ToolCallDelta{ID: "call_1", Type: "function", Function: &openai.FunctionDelta{
		Name: "write", Arguments: string(encode(t, map[string]string{"path": "total.py", "content": code}))}}
	edit := openai.ToolCallDelta{ID: "call_2", Type: "function", Function: &openai.FunctionDelta{
		Name: "edit", Arguments: `{"path":"notes.md","oldString":"Two lines.","newString":"No line."}`}}
	codeWrite := engineStream(t, openai.Delta{ToolCalls: []openai.ToolCallDelta{write}}, "tool_calls")
	return []matrixCase{
		{"old tool results", longTask, answer},
		{"cut reply", cutReply, answer},
		{"code write", newTask, codeWrite},
		{"write against a rule", forbiddenWrite, codeWrite},
		{"function of another file", functionWritten, codeWrite},
		{"edit that cannot apply", fileRead, engineStream(t, openai.Delta{ToolCalls: []openai.ToolCallDelta{edit}}, "tool_calls")},
	}
}

// engineStream gives a stream with one delta, the finish reason and the usage.
func engineStream(t *testing.T, delta openai.Delta, finish string) string {
	t.Helper()
	first := encode(t, openai.Chunk{Choices: []openai.ChunkChoice{{Delta: delta}}})
	last := encode(t, openai.Chunk{Choices: []openai.ChunkChoice{{FinishReason: &finish}},
		Usage: &openai.Usage{PromptTokens: 9, CompletionTokens: 4, TotalTokens: 13}})
	return fmt.Sprintf("data: %s\n\ndata: %s\n\ndata: [DONE]\n\n", first, last)
}

func encode(t *testing.T, value any) json.RawMessage {
	t.Helper()
	encoded, err := json.Marshal(value)
	if err != nil {
		t.Fatal(err)
	}
	return encoded
}

func conformanceFile(t *testing.T, name string) []byte {
	t.Helper()
	content, err := os.ReadFile("../../../../tests/conformance/" + name)
	if err != nil {
		t.Fatal(err)
	}
	return content
}
