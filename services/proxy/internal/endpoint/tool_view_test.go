package endpoint

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"net/http"
	"os"
	"reflect"
	"slices"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/events"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

const liveReadResult = "../../../../tests/conformance/opencode/2.2.7-live-read-result.json"

// compactRecording gives a recorded request without the spaces that the recording added for its reader.
func compactRecording(t *testing.T, path string) []byte {
	t.Helper()
	recording, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	var body bytes.Buffer
	if err := json.Compact(&body, recording); err != nil {
		t.Fatal(err)
	}
	return body.Bytes()
}

// sentTools gives the raw tool definitions of a request by the names of the tools.
func sentTools(t *testing.T, body []byte) map[string]string {
	t.Helper()
	var definitions []json.RawMessage
	if err := json.Unmarshal(jsonFields(t, body)["tools"], &definitions); err != nil {
		t.Fatal(err)
	}
	tools := map[string]string{}
	for _, definition := range definitions {
		var tool openai.Tool
		if err := json.Unmarshal(definition, &tool); err != nil {
			t.Fatal(err)
		}
		tools[tool.Function.Name] = string(definition)
	}
	return tools
}

// jsonTokens gives the names, values and brackets of raw in their order.
func jsonTokens(t *testing.T, raw []byte) []json.Token {
	t.Helper()
	var tokens []json.Token
	decoder := json.NewDecoder(bytes.NewReader(raw))
	for {
		token, err := decoder.Token()
		if err == io.EOF {
			return tokens
		}
		if err != nil {
			t.Fatal(err)
		}
		tokens = append(tokens, token)
	}
}

// AgentSlot is on, as in the product. It writes "<" and ">" of the body in another JSON spelling before the view.
func TestShortToolViewChangesOnlyDescriptions(t *testing.T) {
	request := compactRecording(t, liveReadResult)
	engine := &recordingEngine{replies: []string{`{"choices":[]}`, `{"choices":[]}`}}
	recordingRoute(ChatCompletions{AgentSlot: true, EngineSlots: 2}, engine).post(request)
	on := recordingRoute(ChatCompletions{AgentSlot: true, EngineSlots: 2, ShortToolView: true}, engine)

	on.post(request)

	client, short := jsonFields(t, engine.chats[0]), jsonFields(t, engine.chats[1])
	clientTokens, shortTokens := jsonTokens(t, client["tools"]), jsonTokens(t, short["tools"])
	if len(clientTokens) != len(shortTokens) {
		t.Fatalf("the short tools have %d JSON tokens, want %d", len(shortTokens), len(clientTokens))
	}
	for i := range clientTokens {
		if clientTokens[i] != shortTokens[i] && clientTokens[i-1] != "description" {
			t.Errorf("after %v: got %v, want %v", clientTokens[i-1], shortTokens[i], clientTokens[i])
		}
	}
	delete(client, "tools")
	delete(short, "tools")
	if !reflect.DeepEqual(jsonTokens(t, encodeJSON(client)), jsonTokens(t, encodeJSON(short))) {
		t.Error("the view changed a field other than the tools")
	}
	// The recording has all 45 texts of the profile. The log line has only counts.
	want := `"stage":"tool_view","outcome":"short","tools":12,"short_texts":45,"drifted_tools":0}`
	if lines := strings.Count(on.log.String(), want); lines != 1 {
		t.Errorf("got %d log lines with %s, want 1:\n%s", lines, want, on.log.String())
	}
}

func TestShortToolViewKeepsAToolThatTheProfileDoesNotKnow(t *testing.T) {
	request := compactRecording(t, failedRuns)
	engine := &recordingEngine{replies: []string{`{"choices":[]}`}}

	recordingRoute(ChatCompletions{ShortToolView: true}, engine).post(request)

	client, short := sentTools(t, request), sentTools(t, engine.chats[0])
	if got, want := short["opencode_worktree_remove"], client["opencode_worktree_remove"]; got != want || want == "" {
		t.Errorf("unknown tool: got %q, want %q", got, want)
	}
	if short["read"] == client["read"] {
		t.Error("the known tool read has no short text")
	}
}

func TestShortToolViewKeepsAChangedTextAndShortensTheOtherTexts(t *testing.T) {
	recording := string(compactRecording(t, liveReadResult))
	request := strings.Replace(recording, "Spawns an agent in a child session", "Agent database-expert: knows the tables. Spawns an agent in a child session", 1)
	if request == recording {
		t.Fatal("the recording has no subagent description to change")
	}
	engine := &recordingEngine{replies: []string{`{"choices":[]}`}}
	route := recordingRoute(ChatCompletions{ShortToolView: true}, engine)

	route.post([]byte(request))

	var client, short openai.Tool
	if err := json.Unmarshal([]byte(sentTools(t, []byte(request))["subagent"]), &client); err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal([]byte(sentTools(t, engine.chats[0])["subagent"]), &short); err != nil {
		t.Fatal(err)
	}
	if short.Function.Description != client.Function.Description || !strings.Contains(short.Function.Description, "database-expert") {
		t.Errorf("subagent description: got %q, want the text of the client", short.Function.Description)
	}
	if !strings.Contains(string(short.Function.Parameters), `"description":"The task"`) {
		t.Errorf("the parameter texts did not become short: %s", short.Function.Parameters)
	}
	if !strings.Contains(string(short.Function.Parameters), `"description":"Name of an agent from the tool description"`) {
		t.Errorf("the agent parameter does not name an agent from the tool description: %s", short.Function.Parameters)
	}
	// One changed text is no drift, because the other texts of the tool are known.
	if strings.Contains(route.log.String(), "profile_drift") {
		t.Errorf("the log has a profile_drift line:\n%s", route.log.String())
	}
}

func TestShortToolViewWithNoKnownTextKeepsTheRequest(t *testing.T) {
	request := repairRequest(t, false)
	engine := &recordingEngine{replies: []string{`{"choices":[]}`}}

	recordingRoute(ChatCompletions{ShortToolView: true}, engine).post(request)

	if !bytes.Equal(engine.chats[0], request) {
		t.Errorf("engine received\n%s\nwant\n%s", engine.chats[0], request)
	}
}

func TestShortToolViewGivesTheSameBytesEachTime(t *testing.T) {
	var fields chatFields
	if err := json.Unmarshal(compactRecording(t, liveReadResult), &fields); err != nil {
		t.Fatal(err)
	}
	first := newToolView(fields.Tools, profiles.Tools)
	for range 20 { // Go changes the order of a map between loops.
		again := newToolView(fields.Tools, profiles.Tools)
		if !slices.EqualFunc(first.tools, again.tools, func(a, b json.RawMessage) bool { return bytes.Equal(a, b) }) {
			t.Fatal("the same definitions gave other bytes")
		}
	}
}

// The tool read has none of its client texts, so the texts of the profile are out of date. The first reply fails its
// form check. The repair call must not report the drift again.
func TestShortToolViewReportsDriftOneTimeForEachRequest(t *testing.T) {
	const driftedRead = `{"type":"function","function":{"name":"read","description":"New text","parameters":{"type":"object","properties":{"path":{"type":"string","description":"New path text"}},"required":["path"]}}}`
	request := agentRequest()
	request["tools"] = []any{json.RawMessage(driftedRead), json.RawMessage(sentTools(t, compactRecording(t, liveReadResult))["glob"])}
	usage := openai.Usage{CompletionTokens: 5}
	engine := &recordingEngine{replies: []string{
		engineWire(t, oneCall("read", `{"path":"a.go"`), "tool_calls", usage, false), // Not JSON: the form check fails.
		engineWire(t, oneCall("read", `{"path":"a.go"}`), "tool_calls", usage, false),
	}}
	route := recordingRoute(ChatCompletions{FormChecks: true, ShortToolView: true}, engine)
	sub := events.Default.Subscribe()
	defer events.Default.Unsubscribe(sub)

	reply := route.post(encodeJSON(request))

	if len(engine.chats) != 2 {
		t.Fatalf("engine calls = %d, want the first call and one repair", len(engine.chats))
	}
	for i, body := range engine.chats {
		tools := sentTools(t, body)
		if tools["read"] != driftedRead || !strings.Contains(tools["glob"], `"Find files with a glob pattern."`) {
			t.Errorf("engine call %d: want the client texts of read and the short texts of glob, got %v", i+1, tools)
		}
	}
	if lines := profileDriftLogLines(route.log.String(), reply.Header().Get("X-Request-ID")); len(lines) != 1 {
		t.Errorf("got %d profile_drift log lines, want 1", len(lines))
	}
	if drifts := stageEvents(drainEvents(t, sub), "profile", "profile_drift"); len(drifts) != 1 {
		t.Errorf("got %d profile_drift events, want 1", len(drifts))
	}
}

func TestRepairCallHasTheShortToolsOfTheFirstCall(t *testing.T) {
	recording := compactRecording(t, liveReadResult)
	request := agentRequest()
	request["tools"] = jsonFields(t, recording)["tools"]
	usage := openai.Usage{CompletionTokens: 5}
	engine := &recordingEngine{replies: []string{
		engineWire(t, oneCall("read", `{"path":"a.go","offset":"1"}`), "tool_calls", usage, false), // The client needs a number.
		engineWire(t, oneCall("read", `{"path":"a.go","offset":1}`), "tool_calls", usage, false),
	}}
	route := recordingRoute(ChatCompletions{FormChecks: true, ShortToolView: true}, engine)

	reply := route.post(encodeJSON(request))

	if len(engine.chats) != 2 {
		t.Fatalf("engine calls = %d, want the first call and one repair", len(engine.chats))
	}
	first, repair := sentTools(t, engine.chats[0]), sentTools(t, engine.chats[1])
	if !reflect.DeepEqual(first, repair) || first["read"] == sentTools(t, recording)["read"] {
		t.Errorf("the repair call and the first call do not have the same short tools:\n%v\n%v", first, repair)
	}
	calls := readClient(t, reply.Body.String(), false).message.ToolCalls
	if len(calls) != 1 || calls[0].Function.Arguments != `{"path":"a.go","offset":1}` {
		t.Errorf("client got the calls %+v, want the repaired call", calls)
	}
}

func TestMaskingCountsTheShortTools(t *testing.T) {
	var templates [][]byte
	engine := transportFunc(func(r *http.Request) (*http.Response, error) {
		body, err := io.ReadAll(r.Body)
		if err != nil {
			return nil, err
		}
		if r.URL.Path == "/apply-template" {
			templates = append(templates, body)
			return wireResponse(http.StatusOK, `{"prompt":"text"}`), nil
		}
		return wireResponse(http.StatusOK, `{"tokens":[1],"choices":[]}`), nil
	})
	mux := http.NewServeMux()
	ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: "http://engine.invalid", Transport: engine,
		Masking: true, ContextTokens: 32768, ShortToolView: true,
		Sessions: session.NewStore(session.Options{DataDir: t.TempDir()}),
	}.Register(mux)
	route := formExchange{handler: mux}

	route.post(compactRecording(t, liveReadResult))

	if len(templates) != 1 || !strings.Contains(sentTools(t, templates[0])["shell"], `"Run a bash command."`) {
		t.Errorf("/apply-template got %d requests, want one with the short tool texts: %s", len(templates), templates)
	}
}

func TestLevelZeroHasTheToolTextsOfTheClient(t *testing.T) {
	request := compactRecording(t, liveReadResult)
	for _, formChecks := range []bool{false, true} {
		engine := &recordingEngine{replies: []string{`{"choices":[]}`}, countFailsFrom: 1}
		route := recordingRoute(ChatCompletions{
			FormChecks: formChecks, Masking: true, ContextTokens: 32768, ShortToolView: true,
		}, engine)

		route.post(request)

		if len(engine.chats) != 1 || !bytes.Equal(engine.chats[0], request) {
			t.Errorf("form checks %t: the engine did not get the request of the client", formChecks)
		}
	}
}

func TestPassThroughRequestHasNoShortTools(t *testing.T) {
	request := compactRecording(t, liveReadResult)
	fields := chatFields{passThrough: true}
	if err := json.Unmarshal(request, &fields); err != nil {
		t.Fatal(err)
	}

	sent, ok := ChatCompletions{ShortToolView: true}.engineBody(context.Background(), "request-1", &fields, request)

	if !ok || !bytes.Equal(sent, request) {
		t.Errorf("engineBody gave %t and\n%s\nwant the request of the client", ok, sent)
	}
}
