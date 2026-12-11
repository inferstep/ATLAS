// Tests for the /v1/agent chat client. Uses httptest.NewServer to
// stand in for atlas-proxy so the test exercises the real HTTP+SSE
// path without needing the proxy running.

package proxyclient

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"testing"
	"time"
)

// SendChat posts the request to /v1/agent, with the earlier turns and the
// tools the user allowed for the session (so the proxy does not ask again),
// and forwards the streamed events in order.
func TestSendChatPostsRequestBodyAndStreamsEvents(t *testing.T) {
	var got agentRequest
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != "POST" || r.URL.Path != "/v1/agent" {
			http.Error(w, "want POST /v1/agent", http.StatusNotFound)
			return
		}
		_ = json.NewDecoder(r.Body).Decode(&got)
		w.Header().Set("Content-Type", "text/event-stream")
		fmt.Fprint(w, `data: {"type":"text","data":{"content":"hi"}}`+"\n\n")
		fmt.Fprint(w, `data: {"type":"tool_call","data":{"name":"read_file","args":{"path":"x.go"}}}`+"\n\n")
		fmt.Fprint(w, `data: {"type":"done","data":{"summary":"ok"}}`+"\n\n")
		fmt.Fprint(w, "data: [DONE]\n\n")
	}))
	defer srv.Close()

	out := make(chan ChatEvent, 16)
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	err := SendChat(ctx, srv.URL, "fix bug", ChatOptions{
		WorkingDir: "/work", Mode: "default", SessionID: "sess-1",
		History:      []HistoryMessage{{Role: "user", Content: "earlier"}},
		AllowedTools: []string{"run_command", "write_file"},
	}, out)
	if err != nil {
		t.Fatalf("SendChat: %v", err)
	}
	close(out)

	if got.Message != "fix bug" || got.WorkingDir != "/work" || got.Mode != "default" || got.SessionID != "sess-1" {
		t.Errorf("request = %+v, want the message, working dir, mode and session id as given", got)
	}
	if len(got.History) != 1 || got.History[0].Content != "earlier" {
		t.Errorf("history = %v, want the one earlier turn", got.History)
	}
	if strings.Join(got.SessionAllowedTools, ",") != "run_command,write_file" {
		t.Errorf("session_allowed_tools = %v, want [run_command write_file]", got.SessionAllowedTools)
	}
	var types []string
	for ev := range out {
		types = append(types, ev.Type)
	}
	if strings.Join(types, ",") != "text,tool_call,done" {
		t.Errorf("events = %v, want text, tool_call, done", types)
	}
}

// The demo's raw side is one direct request to the model, carrying only the
// user's message: no agent endpoint and no orchestration guidance. The body
// is JSON, and the request asks for an event stream.
func TestDemoRawSideUsesOneDirectModelRequest(t *testing.T) {
	var got rawChatRequest
	var gotPath, gotContentType, gotAccept string
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		gotPath = r.URL.Path
		gotContentType = r.Header.Get("Content-Type")
		gotAccept = r.Header.Get("Accept")
		if err := json.NewDecoder(r.Body).Decode(&got); err != nil {
			t.Errorf("decode request: %v", err)
		}
		w.Header().Set("Content-Type", "text/event-stream")
		fmt.Fprint(w, `data: {"choices":[{"delta":{"content":"answer"}}]}`+"\n\n")
		fmt.Fprint(w, "data: [DONE]\n\n")
	}))
	defer srv.Close()

	out := make(chan ChatEvent, 8)
	if err := SendRawChat(context.Background(), srv.URL, "configured-model", "build it", out); err != nil {
		t.Fatalf("SendRawChat: %v", err)
	}
	close(out)
	if gotPath != "/v1/chat/completions" {
		t.Errorf("path = %q, want the raw chat completions endpoint", gotPath)
	}
	if gotContentType != "application/json" {
		t.Errorf("Content-Type = %q, want application/json", gotContentType)
	}
	if gotAccept != "text/event-stream" {
		t.Errorf("Accept = %q, want text/event-stream", gotAccept)
	}
	if !got.Stream || got.Model != "configured-model" {
		t.Errorf("request = %#v, want a stream from the configured model", got)
	}
	if len(got.Messages) != 1 || got.Messages[0]["content"] != "build it" {
		t.Errorf("messages = %#v, want only the user's message", got.Messages)
	}
	var types []string
	for event := range out {
		types = append(types, event.Type)
	}
	if strings.Join(types, ",") != "llm_call_start,llm_first_token,llm_token,llm_call_end,text" {
		t.Errorf("events = %v", types)
	}
}

func TestSendChatHandlesNon200Status(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		http.Error(w, "no llama", http.StatusServiceUnavailable)
	}))
	defer srv.Close()
	out := make(chan ChatEvent, 1)
	err := SendChat(context.Background(), srv.URL, "hi", ChatOptions{
		WorkingDir: "/", Mode: "default", SessionID: "s",
	}, out)
	if err == nil || !strings.Contains(err.Error(), "503") {
		t.Errorf("error = %v, want one mentioning 503", err)
	}
}

// Cancelling the context stops the stream early and returns an error, so a
// cut-off turn never passes for a finished one.
func TestSendChatContextCancelStopsStream(t *testing.T) {
	// The server drips 100 events over two seconds unless the client goes away.
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/event-stream")
		for i := 0; i < 100; i++ {
			fmt.Fprint(w, `data: {"type":"text","data":{"content":"drip"}}`+"\n\n")
			w.(http.Flusher).Flush()
			select {
			case <-r.Context().Done():
				return
			case <-time.After(20 * time.Millisecond):
			}
		}
	}))
	defer srv.Close()

	// Room for every event, so a client that ignores the cancel cannot block.
	out := make(chan ChatEvent, 100)
	ctx, cancel := context.WithCancel(context.Background())
	time.AfterFunc(80*time.Millisecond, cancel)
	err := SendChat(ctx, srv.URL, "hi", ChatOptions{
		WorkingDir: "/", Mode: "default", SessionID: "s",
	}, out)
	if err == nil {
		t.Error("a cancelled stream returned no error")
	}
	if len(out) == 100 {
		t.Error("all 100 events arrived: the cancel did not stop the stream")
	}
}

// CancelTurn posts the turn's session id to /cancel. Without an id it refuses
// and posts nothing.
func TestCancelTurnPostsTheSessionID(t *testing.T) {
	var posted []string // the path and session id of each request the proxy got
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var body map[string]string
		_ = json.NewDecoder(r.Body).Decode(&body)
		posted = append(posted, r.URL.Path+" "+body["session_id"])
	}))
	defer srv.Close()

	if err := CancelTurn(srv.URL, ""); err == nil {
		t.Error("an empty session id was not refused")
	}
	if err := CancelTurn(srv.URL, "sess-9"); err != nil {
		t.Fatalf("CancelTurn: %v", err)
	}
	if strings.Join(posted, ", ") != "/cancel sess-9" {
		t.Errorf("the proxy got %q, want only /cancel for sess-9", posted)
	}
}

// Comment lines (": ...") are not events, and [DONE] ends the turn: nothing
// after it is read.
func TestParseChatSSESkipsCommentsAndDONE(t *testing.T) {
	stream := ": connected\n\n" +
		`data: {"type":"text","data":{"content":"a"}}` + "\n\n" +
		": heartbeat\n\n" +
		`data: {"type":"text","data":{"content":"b"}}` + "\n\n" +
		"data: [DONE]\n\n" +
		`data: {"type":"text","data":{"content":"after the end"}}` + "\n\n"
	out := make(chan ChatEvent, 4)
	if err := parseChatSSE(context.Background(), strings.NewReader(stream), out); err != nil {
		t.Fatalf("parseChatSSE: %v", err)
	}
	if len(out) != 2 {
		t.Errorf("got %d events, want 2 (comments are skipped, nothing after [DONE] is read)", len(out))
	}
}

// A frame that is not JSON or has no type, and a line that is not a data: line
// even when it holds JSON, are passed over and the turn goes on; a frame larger
// than the scanner's default buffer still arrives.
func TestParseChatSSEPassesOverWhatIsNotAChatEvent(t *testing.T) {
	big := strings.Repeat("x", 100*1024)
	stream := strings.Join([]string{
		"data: not json",
		`{"type":"raw","data":{}}`,
		`data: {"type":"","data":{}}`,
		`data: {"type":"text","data":{"content":"` + big + `"}}`,
		`data: {"type":"done","data":{}}`,
	}, "\n")
	out := make(chan ChatEvent, 4)
	if err := parseChatSSE(context.Background(), strings.NewReader(stream), out); err != nil {
		t.Fatalf("parseChatSSE: %v", err)
	}
	close(out)
	var types []string
	for ev := range out {
		types = append(types, ev.Type)
	}
	if !slices.Equal(types, []string{"text", "done"}) {
		t.Errorf("event types = %q, want [text done]", types)
	}
}

// The event stream keeps only whole envelopes: comments, other lines (also one
// that holds JSON), frames that are not JSON, [DONE], and frames without a type or an id are passed
// over, and a frame larger than the scanner's default buffer still arrives.
func TestParseSSEKeepsOnlyWholeEnvelopes(t *testing.T) {
	big := strings.Repeat("x", 100*1024)
	stream := strings.Join([]string{
		": connected",
		"event: stage",
		`{"type":"stage_start","event_id":"raw"}`,
		"data: not json",
		`data: {"type":"","event_id":"e0"}`,
		`data: {"type":"stage_start"}`,
		`data:  {"type":"stage_start","event_id":"e1"} `,
		"data: [DONE]",
		`data: {"type":"stage_end","event_id":"e2","stage":"` + big + `"}`,
	}, "\n")
	out := make(chan Envelope, 8)
	if err := parseSSE(context.Background(), strings.NewReader(stream), out); err != nil {
		t.Fatalf("parseSSE: %v", err)
	}
	close(out)
	var ids []string
	for ev := range out {
		ids = append(ids, ev.EventID)
	}
	if !slices.Equal(ids, []string{"e1", "e2"}) {
		t.Errorf("event ids = %q, want [e1 e2]", ids)
	}
}

// The token comes from the api-keys file in any of its three shapes; with no
// file there is no token.
func TestLoadBearerToken(t *testing.T) {
	cases := []struct {
		name string
		file string // the content of the api-keys file; "" means there is no file
		want string
	}{
		{"no file", "", ""},
		{"api_key field", `{"api_key": "abc123"}`, "abc123"},
		{"grouped keys", `{"keys": {"tui": "tok-1"}}`, "tok-1"},
		// `atlas init` writes token strings keyed to metadata; the first in
		// sorted order wins.
		{"atlas init shape", `{"sk-atlas-zzz": {"user": "local", "created_by": "atlas init"},
			"sk-atlas-aaa": {"user": "local", "created_by": "atlas init"}}`, "sk-atlas-aaa"},
		// A token-keyed entry counts when its key starts with sk- or its value
		// names a user or who created it; any other object is not a token.
		{"an sk- key with no metadata", `{"sk-only": {}}`, "sk-only"},
		{"a key with a user", `{"tok-u": {"user": "local"}}`, "tok-u"},
		{"a key with its creator", `{"tok-c": {"created_by": "atlas init"}}`, "tok-c"},
		{"an object of objects with no token", `{"settings": {"theme": "dark"}}`, ""},
		// An empty tui token is no token, so the next shape is read.
		{"an empty tui token", `{"keys": {"tui": ""}, "sk-next": {"user": "local"}}`, "sk-next"},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			path := filepath.Join(t.TempDir(), "api-keys.json")
			if c.file != "" {
				if err := os.WriteFile(path, []byte(c.file), 0o600); err != nil {
					t.Fatal(err)
				}
			}
			t.Setenv("ATLAS_API_KEYS_PATH", path)
			if got := loadBearerToken(); got != c.want {
				t.Errorf("loadBearerToken = %q, want %q", got, c.want)
			}
		})
	}
}

// Without ATLAS_API_KEYS_PATH the file is secrets/api-keys.json under the
// folder the TUI runs in.
func TestLoadBearerTokenFallsBackToTheSecretsFolder(t *testing.T) {
	dir := t.TempDir()
	if err := os.MkdirAll(filepath.Join(dir, "secrets"), 0o700); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(dir, "secrets", "api-keys.json"), []byte(`{"api_key": "from-cwd"}`), 0o600); err != nil {
		t.Fatal(err)
	}
	t.Setenv("ATLAS_API_KEYS_PATH", "")
	t.Chdir(dir)
	if got := loadBearerToken(); got != "from-cwd" {
		t.Errorf("loadBearerToken = %q, want from-cwd", got)
	}
}

// The wrapper on the default transport adds the service token to a request
// that has no Authorization header, keeps the header a request already has,
// and adds nothing when there is no service token.
func TestTokenTransportAddsTheServiceTokenOnlyWhenMissing(t *testing.T) {
	saved := serviceToken
	t.Cleanup(func() { serviceToken = saved })
	var gotAuth string // the Authorization header the server got
	srv := httptest.NewServer(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
		gotAuth = r.Header.Get("Authorization")
	}))
	defer srv.Close()

	cases := []struct {
		name  string
		token string // the service token; "" means there is none
		auth  string // the request's own Authorization header; "" means it has none
		want  string
	}{
		{"a request without the header gets the token", "svc-secret", "", "Bearer svc-secret"},
		{"a request's own header is kept", "svc-secret", "Bearer own", "Bearer own"},
		{"no token adds nothing", "", "", ""},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			serviceToken = c.token
			req, err := http.NewRequest(http.MethodGet, srv.URL, nil)
			if err != nil {
				t.Fatal(err)
			}
			if c.auth != "" {
				req.Header.Set("Authorization", c.auth)
			}
			resp, err := (&tokenTransport{base: http.DefaultTransport}).RoundTrip(req)
			if err != nil {
				t.Fatalf("RoundTrip: %v", err)
			}
			resp.Body.Close()
			if gotAuth != c.want {
				t.Errorf("the server got Authorization %q, want %q", gotAuth, c.want)
			}
		})
	}
}

// --- The structured task contract, sent by the client ------------------------
//
// The proxy still decides everything from the user's English. This is the
// client saying, in a typed field, what only the client knows: whether the
// person was asking for work or asking a question. It is a control the user
// operates, never an inference from what they typed -- the same sentence can
// go either way, and only the explicit selection differs.

// captureContract posts one message and returns the decoded request body.
func captureContract(t *testing.T, mode TaskMode, message string) map[string]interface{} {
	t.Helper()
	var got map[string]interface{}
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		json.NewDecoder(r.Body).Decode(&got)
		w.Header().Set("Content-Type", "text/event-stream")
		fmt.Fprint(w, "data: {\"type\":\"done\",\"summary\":\"ok\"}\n\ndata: [DONE]\n\n")
	}))
	defer srv.Close()
	out := make(chan ChatEvent, 16)
	err := SendChat(context.Background(), srv.URL, message, ChatOptions{
		WorkingDir: t.TempDir(), Mode: "default", SessionID: "sess-1", TaskMode: mode,
	}, out)
	if err != nil {
		t.Fatalf("send: %v", err)
	}
	return got
}

func contractOf(t *testing.T, body map[string]interface{}) map[string]interface{} {
	t.Helper()
	tc, ok := body["task_contract"].(map[string]interface{})
	if !ok {
		t.Fatalf("no task_contract in %v", body)
	}
	return tc
}

// The contract's task_mode is the client's selection, and an unselected
// caller declares work. The message is sent as typed, and the TUI invents no
// expected outputs or verification: it knows none.
func TestTaskContractModeIsClientSelected(t *testing.T) {
	cases := []struct {
		name    string
		mode    TaskMode
		message string
		want    string
	}{
		{"no selection is work", "", "hi", "work"},
		{"an ordinary message is work", TaskModeWork, "What does this repository do?", "work"},
		{"the question control sends question", TaskModeQuestion, "Create app.py.", "question"},
		// The same sentence goes either way; only the selection differs.
		{"a sentence sent as work", TaskModeWork, "Fix the failing test.", "work"},
		{"the same sentence sent as a question", TaskModeQuestion, "Fix the failing test.", "question"},
		{"work that names files", TaskModeWork, "Write four files.", "work"},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			body := captureContract(t, c.mode, c.message)
			contract := contractOf(t, body)
			if contract["task_mode"] != c.want {
				t.Errorf("task_mode = %v, want %s", contract["task_mode"], c.want)
			}
			if body["message"] != c.message {
				t.Errorf("message = %q, want it unchanged", body["message"])
			}
			if _, ok := contract["expected_outputs"]; ok {
				t.Errorf("the TUI invented expected_outputs: %v", contract["expected_outputs"])
			}
			if _, ok := contract["verification"]; ok {
				t.Errorf("the TUI invented verification: %v", contract["verification"])
			}
		})
	}
}

// Exactly one path omits the contract, and it exists to prove an external or
// legacy caller is still accepted.
func TestLegacyOmissionFixtureIsTheOnlyContractlessSender(t *testing.T) {
	var got map[string]interface{}
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		json.NewDecoder(r.Body).Decode(&got)
		w.Header().Set("Content-Type", "text/event-stream")
		fmt.Fprint(w, "data: {\"type\":\"done\",\"summary\":\"ok\"}\n\ndata: [DONE]\n\n")
	}))
	defer srv.Close()
	out := make(chan ChatEvent, 16)
	if err := SendChat(context.Background(), srv.URL, "hi", ChatOptions{
		WorkingDir: t.TempDir(), Mode: "default", SessionID: "s", omitTaskContract: true,
	}, out); err != nil {
		t.Fatal(err)
	}
	if _, ok := got["task_contract"]; ok {
		t.Errorf("the legacy fixture sent a contract: %v", got["task_contract"])
	}
	if got["message"] != "hi" {
		t.Errorf("the legacy path changed the message: %v", got["message"])
	}
}

// The chat stream, the raw demo lane and the events stream build their own
// transports, so the wrapper that adds the service token never ran for them,
// and a proxy with a service token answered 401. An api-keys token is not
// what such a proxy accepts. The TUI's own requests are checked in the main
// package (TestEveryTUIRequestToTheProxyCarriesTheServiceToken).
func TestEveryRequestToTheProxyCarriesTheServiceToken(t *testing.T) {
	saved := serviceToken
	serviceToken = "svc-secret"
	defer func() { serviceToken = saved }()
	keys := filepath.Join(t.TempDir(), "api-keys.json")
	if err := os.WriteFile(keys, []byte(`{"api_key":"sk-other"}`), 0o600); err != nil {
		t.Fatal(err)
	}
	t.Setenv("ATLAS_API_KEYS_PATH", keys)

	var mu sync.Mutex
	seen := map[string]string{}
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		seen[r.URL.Path] = r.Header.Get("Authorization")
		mu.Unlock()
		if r.Header.Get("Authorization") != "Bearer svc-secret" {
			http.Error(w, "unauthorized", http.StatusUnauthorized)
			return
		}
		switch r.URL.Path {
		case "/v1/agent", "/v1/chat/completions", "/events":
			w.Header().Set("Content-Type", "text/event-stream")
			fmt.Fprint(w, "data: [DONE]\n\n")
		default:
			w.Header().Set("Content-Type", "application/json")
			fmt.Fprint(w, `{"data":[{"id":"m"}]}`)
		}
	}))
	defer srv.Close()

	out := make(chan ChatEvent, 16)
	if err := SendChat(context.Background(), srv.URL, "hi", ChatOptions{
		WorkingDir: "/", Mode: "default", SessionID: "s",
	}, out); err != nil {
		t.Errorf("chat: %v", err)
	}
	if err := SendRawChat(context.Background(), srv.URL, "m", "hi", out); err != nil {
		t.Errorf("raw chat: %v", err)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancel()
	_ = streamEvents(ctx, srv.URL+"/events", make(chan Envelope, 4))
	_ = CancelTurn(srv.URL, "s")
	_ = PostPermissionDecision(srv.URL, "s", "c", "allow", "once")

	mu.Lock()
	defer mu.Unlock()
	for _, path := range []string{"/v1/agent", "/v1/chat/completions", "/events", "/cancel",
		"/v1/permission"} {
		if got := seen[path]; got != "Bearer svc-secret" {
			t.Errorf("%s sent %q", path, got)
		}
	}
}

// The client sends no candidate_policy in either task mode: there is one
// delivery rule, in the proxy (commands_delivery_rule_test.go in the app package).
func TestTheTUISendsNoCandidatePolicy(t *testing.T) {
	for _, mode := range []TaskMode{TaskModeWork, TaskModeQuestion} {
		tc := contractOf(t, captureContract(t, mode, "Make solve fast."))
		if v, ok := tc["candidate_policy"]; ok {
			t.Errorf("%s: the contract carries candidate_policy=%v", mode, v)
		}
		if tc["task_mode"] != string(mode) {
			t.Errorf("task_mode=%v, want %s", tc["task_mode"], mode)
		}
	}
}

// A stage record from the 4.0 endpoint succeeds only with outcome acquired or
// complete. An older stage_end without record_type reads its boolean success.
func TestStageSucceeded(t *testing.T) {
	for _, tc := range []struct {
		name    string
		payload map[string]interface{}
		want    bool
	}{
		{"session wait acquired", map[string]interface{}{"record_type": "stage", "outcome": "acquired"}, true},
		{"engine complete", map[string]interface{}{"record_type": "stage", "outcome": "complete"}, true},
		{"request complete", map[string]interface{}{"record_type": "request", "outcome": "complete"}, true},
		{"client gone", map[string]interface{}{"record_type": "stage", "outcome": "client_gone"}, false},
		{"engine unavailable", map[string]interface{}{"record_type": "stage", "outcome": "engine_unavailable"}, false},
		{"engine rejected", map[string]interface{}{"record_type": "stage", "outcome": "engine_rejected"}, false},
		{"engine error", map[string]interface{}{"record_type": "stage", "outcome": "engine_error"}, false},
		{"unknown outcome", map[string]interface{}{"record_type": "stage", "outcome": "finished"}, false},
		{"missing outcome", map[string]interface{}{"record_type": "stage"}, false},
		{"outcome not a string", map[string]interface{}{"record_type": "stage", "outcome": true}, false},
		{"record ignores a legacy success flag", map[string]interface{}{"record_type": "stage", "outcome": "engine_error", "success": true}, false},
		{"unknown record type", map[string]interface{}{"record_type": "gate", "outcome": "complete"}, false},
		{"legacy success true", map[string]interface{}{"success": true}, true},
		{"legacy success false", map[string]interface{}{"success": false}, false},
		{"legacy success with an outcome", map[string]interface{}{"success": true, "outcome": "used"}, true},
		{"legacy success missing", map[string]interface{}{}, false},
		{"legacy success not a boolean", map[string]interface{}{"success": "true"}, false},
		{"no payload", nil, false},
	} {
		t.Run(tc.name, func(t *testing.T) {
			ev := Envelope{Type: EvtStageEnd, Payload: tc.payload}
			if got := ev.StageSucceeded(); got != tc.want {
				t.Errorf("StageSucceeded() = %v, want %v", got, tc.want)
			}
		})
	}
}
