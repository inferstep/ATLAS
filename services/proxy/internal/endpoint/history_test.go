package endpoint

import (
	"bytes"
	"encoding/json"
	"net/http"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

const historyTools = `[{"type":"function","function":{"name":"read","parameters":{"type":"object","properties":{"path":{"type":"string"}}}}}]`

// zedReply returns the JSON of the assistant message of the Zed 1.32.0 recording.
// Its content is the returned progress text as one text part, then the answer part.
func zedReply(t *testing.T) string {
	t.Helper()
	recording, err := os.ReadFile("../../../../tests/conformance/writer/zed-title.json")
	if err != nil {
		t.Fatal(err)
	}
	var request struct{ Messages []json.RawMessage }
	if err := json.Unmarshal(recording, &request); err != nil || len(request.Messages) != 3 {
		t.Fatal("cannot read the three messages of the recording")
	}
	return string(request.Messages[1])
}

// answerEngine answers each generation with one text reply in the wire format of the request.
func answerEngine(t *testing.T, stream bool) func(int, *http.Request) (*http.Response, error) {
	return func(int, *http.Request) (*http.Response, error) {
		answer := "Done."
		reply := openai.AssistantReply{Role: "assistant", Content: &answer}
		return wireResponse(200, engineWire(t, reply, "stop", openai.Usage{CompletionTokens: 2}, stream)), nil
	}
}

func sameJSON(t *testing.T, got []byte, want string) bool {
	t.Helper()
	var gotValue, wantValue any
	if err := json.Unmarshal(got, &gotValue); err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal([]byte(want), &wantValue); err != nil {
		t.Fatal(err)
	}
	return reflect.DeepEqual(gotValue, wantValue)
}

func TestCheckedRequestCleansReturnedProgress(t *testing.T) {
	const before = `{"model":"test-model","unknown_engine_field":9007199254740993,"stream":true,"tools":` + historyTools +
		`,"messages":[{"role":"user","content":"Say hello."},`
	const after = `,{"role":"user","content":"Read <main.go> & report."}]}`
	clientBody := before + zedReply(t) + after
	x := scriptedRoute(t, true, nil, answerEngine(t, true))

	response := x.post([]byte(clientBody))

	if response.Code != http.StatusOK || len(x.generations) != 1 {
		t.Fatalf("status %d, %d generations", response.Code, len(x.generations))
	}
	sent := x.generations[0]
	want := before + `{"role":"assistant","content":[{"type":"text","text":"Hello from the selected reply."}]}` + after
	if !sameJSON(t, sent, want) {
		t.Fatalf("engine body = %s", sent)
	}
	for _, removed := range []string{"ATLAS:", "First draft.", "Second draft.", "Checking the greeting."} {
		if bytes.Contains(sent, []byte(removed)) {
			t.Fatalf("engine body holds %q", removed)
		}
	}
}

func TestUncheckedRequestKeepsReturnedProgress(t *testing.T) {
	clientBody := `{"model":"test-model","stream":true,"tools":` + historyTools +
		`,"messages":[{"role":"user","content":"Say hello."},` + zedReply(t) + `,{"role":"user","content":"Read main.go."}]}`
	x := switchedRoute(t, ChatCompletions{FormChecks: false, LoopChecks: false}, answerEngine(t, true))

	response := x.post([]byte(clientBody))

	if response.Code != http.StatusOK || len(x.generations) != 1 || string(x.generations[0]) != clientBody {
		t.Fatalf("status %d, engine bodies = %s", response.Code, x.generations)
	}
}

func TestCheckedRequestWithoutProgressKeepsBytes(t *testing.T) {
	// The spaces show that the endpoint builds no new body.
	clientBody := `{ "model":"test-model", "stream":true, "tools":` + historyTools +
		`, "messages":[{"role":"user","content":"Say hello."},` +
		`{"role":"assistant","content":[{"type":"text","text":"Hello."}],"reasoning_content":"Thinking of ATLAS: a name."},` +
		`{"role":"user","content":"Read main.go."}] }`
	x := scriptedRoute(t, true, nil, answerEngine(t, true))

	response := x.post([]byte(clientBody))

	if response.Code != http.StatusOK || len(x.generations) != 1 || string(x.generations[0]) != clientBody {
		t.Fatalf("status %d, engine bodies = %s", response.Code, x.generations)
	}
}

// Zed sends a managed reply back as two text parts: the progress text, then the answer.
// The session store must find its saved reply in that message, and save no second copy of it.
func TestSessionFollowsReplyReturnedInZedForm(t *testing.T) {
	storeDir := t.TempDir()
	x := scriptedRoute(t, true, session.NewStore(session.Options{DataDir: storeDir}), answerEngine(t, true))
	hello := map[string]any{"role": "user", "content": "Say hello."}
	request := func(messages ...map[string]any) []byte {
		return wireJSON(t, map[string]any{"model": "test-model", "stream": true, "tools": json.RawMessage(historyTools), "messages": messages})
	}

	first := readClient(t, x.post(request(hello)).Body.String(), true)
	if first.message.Content == nil || *first.message.Content != "Done." || !strings.Contains(first.message.ReasoningContent, "ATLAS: selected") {
		t.Fatalf("first reply = %+v", first.message)
	}
	returned := map[string]any{"role": "assistant", "content": []map[string]string{
		{"type": "text", "text": first.message.ReasoningContent},
		{"type": "text", "text": *first.message.Content},
	}}
	second := x.post(request(hello, returned, map[string]any{"role": "user", "content": "Thanks."}))

	if second.Code != http.StatusOK {
		t.Fatalf("second status %d", second.Code)
	}
	files, _ := filepath.Glob(filepath.Join(storeDir, "sessions", "*", "messages"))
	if len(files) != 1 {
		t.Fatalf("%d session transcripts", len(files))
	}
	saved, err := os.ReadFile(files[0])
	if err != nil {
		t.Fatal(err)
	}
	var roles []string
	for row := range bytes.SplitSeq(bytes.TrimSpace(saved), []byte("\n")) {
		var stored struct{ Message openai.Message }
		if err := json.Unmarshal(row, &stored); err != nil {
			t.Fatal(err)
		}
		roles = append(roles, stored.Message.Role)
	}
	if want := []string{"user", "assistant", "user", "assistant"}; !reflect.DeepEqual(roles, want) || bytes.Contains(saved, []byte("ATLAS:")) {
		t.Fatalf("saved rows = %v, want %v with no progress text:\n%s", roles, want, saved)
	}
}

// The model ends its thinking with one newline, and the chat template writes that newline again.
// So the engine must get the thinking back without it, or the prompt differs from the tokens that the model wrote.
func TestReturnedThinkingReachesTheEngineWithoutItsLastNewline(t *testing.T) {
	answer := "Done."
	reply := openai.AssistantReply{Role: "assistant", ReasoningContent: "First line.\n\n  Second line.\n", Content: &answer}
	x := scriptedRoute(t, true, nil, func(int, *http.Request) (*http.Response, error) {
		return wireResponse(200, engineWire(t, reply, "stop", openai.Usage{CompletionTokens: 2}, true)), nil
	})
	const before = `{"model":"test-model","stream":true,"tools":` + historyTools + `,"messages":[{"role":"user","content":"Say hello."}`

	first := readClient(t, x.post([]byte(before+`]}`)).Body.String(), true)
	x.post(wireJSON(t, map[string]any{"model": "test-model", "stream": true, "tools": json.RawMessage(historyTools), "messages": []map[string]any{
		{"role": "user", "content": "Say hello."},
		{"role": "assistant", "content": "Done.", "reasoning_content": first.message.ReasoningContent},
		{"role": "user", "content": "Thanks."},
	}}))

	want := before + `,{"role":"assistant","content":"Done.","reasoning_content":"First line.\n\n  Second line."},{"role":"user","content":"Thanks."}]}`
	if len(x.generations) != 2 || !sameJSON(t, x.generations[1], want) {
		t.Fatalf("engine bodies = %s", x.generations)
	}
}
