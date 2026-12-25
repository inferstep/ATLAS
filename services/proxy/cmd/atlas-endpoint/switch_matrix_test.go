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
	"github.com/itigges22/atlas-proxy/internal/wire"
)

// matrixCase is one client request and the stream that the fake engine answers.
type matrixCase struct {
	name    string
	request json.RawMessage
	reply   string
}

// sentRequest is one request that the endpoint sent to the model, to the slots of the engine or to the V3 service.
type sentRequest struct{ to, caseName, body string }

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
			var off, on []sentRequest
			t.Run("off", func(t *testing.T) { off = replayWithSwitch(t, field.Name, false, cases) })
			t.Run("on", func(t *testing.T) { on = replayWithSwitch(t, field.Name, true, cases) })
			checkSwitchActs(t, field.Name, off, on)
		})
	}
}

// TestContextMethodPositions starts the endpoint program in each position of ATLAS_CONTEXT_METHOD, and reads the requests that
// the engine gets for two long sessions: one with a typed rule, and one that names an old tool result again.
func TestContextMethodPositions(t *testing.T) {
	cases := slices.DeleteFunc(mechanismCases(t), func(c matrixCase) bool {
		return c.name != "earlier task with a rule" && c.name != "old name again"
	})
	var product []string
	for _, request := range replayWithSwitch(t, "CompiledPrompt", false, cases) {
		product = append(product, request.body)
	}
	if off := engineRequests(t, cases, "ATLAS_CONTEXT_METHOD=off"); !slices.Equal(off, product) {
		t.Error("off: the engine got other requests than the product sends")
	}
	if unset := engineRequests(t, cases); !slices.Equal(unset, product) {
		t.Error("no setting: the engine got other requests than the product sends")
	}

	layer1 := strings.Join(engineRequests(t, cases, "ATLAS_CONTEXT_METHOD=layer1"), "\n")
	full := strings.Join(engineRequests(t, cases, "ATLAS_CONTEXT_METHOD=full"), "\n")
	for _, text := range slices.Concat(textsOfSwitch["CompiledPrompt"], textsOfSwitch["SessionScope"]) {
		if !strings.Contains(layer1, text) || !strings.Contains(full, text) {
			t.Errorf("layer1 and full must send this text: %s", text)
		}
	}
	for _, text := range textsOfSwitch["SessionRank"] {
		if strings.Contains(layer1, text) || !strings.Contains(full, text) {
			t.Errorf("full must send this text, and layer1 must not: %s", text)
		}
	}
}

// TestSwitchesOnPositions starts the endpoint program with no name, one name and all names in ATLAS_SWITCHES_ON.
func TestSwitchesOnPositions(t *testing.T) {
	cases := recordedCases(t)
	unset := engineRequests(t, cases)
	if empty := engineRequests(t, cases, "ATLAS_SWITCHES_ON="); !slices.Equal(empty, unset) {
		t.Error("an empty setting: the engine got other requests than with no setting")
	}
	if short := engineRequests(t, cases, "ATLAS_SWITCHES_ON=ShortToolView"); slices.Equal(short, unset) {
		t.Error("ShortToolView: the engine got the same requests as with no setting")
	}

	// engineRequests checks that each request gets a complete stream. No V3 service listens on this address.
	engineRequests(t, cases, "ATLAS_SWITCHES_ON="+strings.Join(waitingSwitches, ","), "ATLAS_CONTEXT_METHOD=full",
		"ATLAS_V3_URL=http://127.0.0.1:1")
}

// engineRequests starts the endpoint program with the settings and sends it the cases. Each case must get a complete stream.
// It gives the requests that the engine gets.
func engineRequests(t *testing.T, cases []matrixCase, settings ...string) []string {
	var mu sync.Mutex
	var sent []string
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/props":
			io.WriteString(w, `{"default_generation_settings":{"n_ctx":65536}}`)
		case "/apply-template", "/tokenize":
			io.WriteString(w, countingReply(t, r))
		case "/v1/chat/completions":
			body, err := io.ReadAll(r.Body)
			if err != nil {
				t.Error(err)
			}
			mu.Lock()
			sent = append(sent, string(body))
			mu.Unlock()
			w.Header().Set("Content-Type", "text/event-stream")
			io.WriteString(w, cases[0].reply)
		}
	}))
	defer engine.Close()
	started := startEndpoint(t, engine.URL, append(settings, "ATLAS_PARALLEL_SLOTS=2")...)
	for _, c := range cases {
		status, reply := send(t, http.MethodPost, started.url+"/v1/chat/completions", firstKey, c.request)
		if status != http.StatusOK || !strings.HasSuffix(reply, "data: [DONE]\n\n") {
			t.Fatalf("%v, %s: status %d, reply %s", settings, c.name, status, reply)
		}
	}
	mu.Lock()
	defer mu.Unlock()
	return slices.Clone(sent)
}

// textsOfSwitch has the texts that the model gets only when the switch is on. The texts are as in the JSON body.
var textsOfSwitch = map[string][]string{
	"CompiledPrompt": {"ATLAS made this message from the earlier part of this session."},
	"SessionRank":    {"# Old parts of this session"},
	"SessionRecall":  {"legacy_discount: none"},
	"SessionScope": {
		"The work for that message, as the messages",
		`a newer message can change it.\n\n` + "```" + `\nNever change numbers.txt\n`,
	},
	"PlanElement": {`The active step of this plan: \"Correct the file\"`},
}

// neededSwitches are on in both positions of a switch that acts only together with them.
var neededSwitches = map[string][]string{
	"SessionScope":  {"CompiledPrompt"},
	"PlanElement":   {"CompiledPrompt"},
	"SessionRank":   {"CompiledPrompt"},
	"SessionRecall": {"CompiledPrompt", "SessionRank"},
}

// checkSwitchActs compares the requests that the endpoint sent with the switch off and on. At least one must differ.
func checkSwitchActs(t *testing.T, name string, off, on []sentRequest) {
	t.Helper()
	switch name {
	case "SaveEngineRequests":
		return // A debug switch: it writes only to the session folder and changes no request.
	case "EvidenceChain":
		toService := func(request sentRequest) bool { return request.to == "V3 service" }
		codeWrite := func(request sentRequest) bool {
			return toService(request) && request.caseName == "code write after a failed test"
		}
		if slices.ContainsFunc(off, toService) || !slices.ContainsFunc(on, codeWrite) {
			t.Error("the V3 service must get the code write with EvidenceChain on, and no request with EvidenceChain off")
		}
	}
	for _, text := range textsOfSwitch[name] {
		if !onlyWithOn(off, on, text) {
			t.Errorf("the model must get this text with %s on, and not with %s off: %s", name, name, text)
		}
	}
	if slices.Equal(off, on) {
		t.Errorf("no case shows the switch %s: the model and the V3 service get the same requests in both positions. "+
			"Fix: add a case to mechanismCases that makes %s act.", name, name)
	}
}

// onlyWithOn tells if a request with the switch on has the text, and no request with the switch off has it.
func onlyWithOn(off, on []sentRequest, text string) bool {
	hasText := func(request sentRequest) bool { return strings.Contains(request.body, text) }
	return !slices.ContainsFunc(off, hasText) && slices.ContainsFunc(on, hasText)
}

// replayWithSwitch sends each case to the product handler with one switch in the given position, and checks the reply that the client gets.
// It gives the requests that the model, the slots of the engine and the V3 service received.
func replayWithSwitch(t *testing.T, name string, on bool, cases []matrixCase) []sentRequest {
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
		if strings.Contains(string(body), "Write a short plan for the work that is left") {
			return `{"choices":[{"message":{"role":"assistant","content":"- Read the file\n> Correct the file\n- Run the tests"},"finish_reason":"stop"}]}`
		}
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
	service := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		receive("V3 service", r)
		w.WriteHeader(http.StatusServiceUnavailable)
	}))
	defer service.Close()

	handler := productHandler("", engine.URL, serviceToken, 2)
	handler.V3URL, handler.V3Limits = service.URL, wire.V3Limits{ModelCalls: 40, Candidates: 6, Repairs: 2}
	handler.ClientKey = func() string { return firstKey }
	handler.Logger = slog.New(slog.DiscardHandler)
	handler.SavedStartFolder = t.TempDir()
	handler.Sessions = session.NewStore(session.Options{DataDir: t.TempDir(), Compaction: profiles.Compaction})
	reflect.ValueOf(&handler).Elem().FieldByName(name).SetBool(on)
	for _, needed := range neededSwitches[name] {
		reflect.ValueOf(&handler).Elem().FieldByName(needed).SetBool(true)
	}
	mux := http.NewServeMux()
	handler.Register(mux)
	server := httptest.NewServer(mux)
	defer server.Close()

	for _, c := range cases {
		mu.Lock()
		current = c
		mu.Unlock()

		status, stream := send(t, http.MethodPost, server.URL+"/v1/chat/completions", firstKey, c.request)

		if status != http.StatusOK || !strings.HasSuffix(stream, "data: [DONE]\n\n") {
			t.Errorf("%s: status %d, want 200 and a complete stream:\n%s", c.name, status, stream)
			continue
		}
		got, gotFinish := readReply(t, c.name, stream)
		want, wantFinish := expectedReply(t, c, name, on)
		// The loop check stops the reply of the loop case, so the client can get another one.
		if c.name != "loop" && (gotFinish != wantFinish || !reflect.DeepEqual(got, want)) {
			t.Errorf("%s: the client got another reply than the engine gave:\n%s\nwant\n%s", c.name, stream, c.reply)
		}
	}
	mu.Lock()
	defer mu.Unlock()
	return sent
}

// countingReply gives the reply of the engine to the two calls of a token count. Each prompt has 16384 tokens, the size from
// which masking replaces old tool results, and it fits in the slot. A packet with no other message has 1 token, so old regions fit in it.
// The system text and the tools alone, which a saved start counts, have 4096 tokens.
func countingReply(t *testing.T, r *http.Request) string {
	body, err := io.ReadAll(r.Body)
	if err != nil {
		t.Error(err)
	}
	switch {
	case strings.HasPrefix(string(body), `{"messages":[{"content":"ATLAS made this message`):
		return `{"prompt":"only a packet"}`
	case strings.HasPrefix(string(body), `{"add_generation_prompt":false`):
		return `{"prompt":"only the system text and the tools"}`
	case r.URL.Path == "/apply-template":
		return `{"prompt":"the prompt of the request"}`
	case strings.Contains(string(body), "only a packet"):
		return `{"tokens":[0]}`
	case strings.Contains(string(body), "only the system text"):
		return `{"tokens":[0` + strings.Repeat(",0", 4095) + `]}`
	}
	return `{"tokens":[0` + strings.Repeat(",0", 16383) + `]}`
}

// expectedReply gives the reply of the engine. With EvidenceChain on, the final reply after a file change also has the completion note.
func expectedReply(t *testing.T, c matrixCase, name string, on bool) (openai.AssistantReply, string) {
	t.Helper()
	message, finish := readReply(t, c.name, c.reply)
	if name == "EvidenceChain" && on && c.name == "file change" {
		*message.Content += "\n\nATLAS note: changed files: notes.md. No test command was recognized after the last change."
	}
	return message, finish
}

// readReply gives the message and the finish reason of a stream. A stream with no finish reason fails the test.
func readReply(t *testing.T, caseName, stream string) (openai.AssistantReply, string) {
	t.Helper()
	reply, err := openai.ReadSelected(strings.NewReader(stream),
		func(string) error { return nil }, func(openai.Delta) error { return nil })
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
	messages := request["messages"].([]any)
	start := slices.Clone(messages[:2]) // The system message and the task.
	messages[1] = map[string]string{"role": "user", "content": "Write total.py. Never change numbers.txt."}
	taskWithRule := encode(t, request)
	// An old result has the name legacy_discount, and the newest model message has it again.
	nameAgain := slices.Insert(slices.Clone(messages), 2,
		any(json.RawMessage(`{"role":"assistant","content":"","tool_calls":[{"id":"call_old","type":"function","function":{"name":"grep","arguments":"{}"}}]}`)),
		any(map[string]string{"role": "tool", "tool_call_id": "call_old", "content": "legacy_discount: none"}))
	newest := maps.Clone(messages[len(messages)-2].(map[string]any))
	newest["content"] = "Now I use legacy_discount."
	nameAgain[len(nameAgain)-2] = newest
	request["messages"] = nameAgain
	oldName := encode(t, request)
	request["messages"] = start
	newTask := encode(t, request)
	request["messages"] = append(slices.Clone(start),
		map[string]string{"role": "assistant", "content": "", "reasoning_content": "First read the file."},
		map[string]string{"role": "user", "content": profiles.Compaction.ClientRows[0]})
	cutReply := encode(t, request)

	// The last message is the result of a write, so the turn has an applied file change.
	request["messages"] = append(slices.Clone(start),
		json.RawMessage(`{"role":"assistant","content":"","tool_calls":[{"id":"call_1","type":"function",`+
			`"function":{"name":"write","arguments":"{\"path\":\"notes.md\",\"content\":\"One line.\"}"}}]}`),
		map[string]string{"role": "tool", "tool_call_id": "call_1", "content": "Created file successfully: notes.md"})
	fileChange := encode(t, request)

	// The client wrote total.py and then ran a test that failed, so the next write of total.py starts a repair.
	request["messages"] = append(slices.Clone(start),
		json.RawMessage(`{"role":"assistant","content":"","tool_calls":[{"id":"call_1","type":"function",`+
			`"function":{"name":"write","arguments":"{\"path\":\"total.py\",\"content\":\"print(14)\"}"}}]}`),
		map[string]string{"role": "tool", "tool_call_id": "call_1", "content": "Created file successfully: total.py"},
		json.RawMessage(`{"role":"assistant","content":"","tool_calls":[{"id":"call_2","type":"function",`+
			`"function":{"name":"shell","arguments":"{\"command\":\"pytest\"}"}}]}`),
		map[string]string{"role": "tool", "tool_call_id": "call_2", "content": "1 failed\n\nExit code: 1"})
	failedTest := encode(t, request)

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

	// The first row of the loop excerpts is an answer that counts until its end.
	file, err := os.Open("../../internal/gates/testdata/loops/streams.jsonl")
	if err != nil {
		t.Fatal(err)
	}
	defer file.Close()
	var loop struct {
		Channel string
		Tokens  []string
	}
	if err := json.NewDecoder(file).Decode(&loop); err != nil || loop.Channel != "answer" {
		t.Fatalf("read a loop in the channel %q (error %v), want an answer", loop.Channel, err)
	}
	loopText, done := strings.Join(loop.Tokens, ""), "Done."

	answer := engineStream(t, openai.Delta{Content: &done}, "stop")
	write := openai.ToolCallDelta{ID: "call_1", Type: "function", Function: &openai.FunctionDelta{
		Name: "write", Arguments: string(encode(t, map[string]string{"path": "total.py", "content": code}))}}
	edit := openai.ToolCallDelta{ID: "call_2", Type: "function", Function: &openai.FunctionDelta{
		Name: "edit", Arguments: `{"path":"notes.md","oldString":"Two lines.","newString":"No line."}`}}
	codeWrite := engineStream(t, openai.Delta{ToolCalls: []openai.ToolCallDelta{write}}, "tool_calls")
	return []matrixCase{
		{"old tool results", longTask, answer},
		{"earlier task with a rule", taskWithRule, answer},
		{"old name again", oldName, answer},
		{"cut reply", cutReply, answer},
		{"file change", fileChange, answer},
		{"code write", newTask, codeWrite},
		{"code write after a failed test", failedTest, codeWrite},
		{"write against a rule", forbiddenWrite, codeWrite},
		{"function of another file", functionWritten, codeWrite},
		{"edit that cannot apply", fileRead, engineStream(t, openai.Delta{ToolCalls: []openai.ToolCallDelta{edit}}, "tool_calls")},
		{"loop", newTask, engineStream(t, openai.Delta{Content: &loopText}, "stop")},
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
