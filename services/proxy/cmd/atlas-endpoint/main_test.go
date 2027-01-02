package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"syscall"
	"testing"
	"time"
)

const (
	firstKey     = "client-key-one"
	serviceToken = "engine-service-token"
	keyRefusal   = "Run `atlas key` to see the key."
)

func TestRecordedRequestGetsACompleteReplyAndACompleteStream(t *testing.T) {
	engine, engineRequests := newFakeEngine(t)
	endpoint := startEndpoint(t, engine.URL)
	recording, err := os.ReadFile("../../../../tests/conformance/opencode/2.5.1-read-result.json")
	if err != nil {
		t.Fatal(err)
	}
	var request map[string]any
	if err := json.Unmarshal(recording, &request); err != nil {
		t.Fatal(err)
	}

	request["stream"] = false
	delete(request, "stream_options")
	status, reply := send(t, http.MethodPost, endpoint.url+"/v1/chat/completions", firstKey, request)
	var complete struct {
		Choices []struct {
			Message      struct{ Content string } `json:"message"`
			FinishReason string                   `json:"finish_reason"`
		} `json:"choices"`
	}
	if err := json.Unmarshal([]byte(reply), &complete); err != nil || status != http.StatusOK ||
		len(complete.Choices) != 1 || complete.Choices[0].Message.Content != "The color is violet." ||
		complete.Choices[0].FinishReason != "stop" {
		t.Errorf("stream false: %d %s", status, reply)
	}

	request["stream"] = true
	status, reply = send(t, http.MethodPost, endpoint.url+"/v1/chat/completions", firstKey, request)
	if status != http.StatusOK || !strings.Contains(reply, "violet") || !strings.HasSuffix(reply, "data: [DONE]\n\n") {
		t.Errorf("stream true: %d %s", status, reply)
	}

	// Masking is on: it reads the slot size and counts the tokens, and the request stays at Level 1.
	received := engineRequests()
	for _, want := range []string{"GET /props", "POST /apply-template", "POST /tokenize"} {
		if !slices.Contains(received, want) {
			t.Errorf("the engine received %v, want also %s", received, want)
		}
	}
	// The output is complete only after the command stops.
	_ = endpoint.cmd.Process.Signal(syscall.SIGTERM)
	_ = endpoint.cmd.Wait()
	if strings.Contains(endpoint.output(), "level_down") {
		t.Errorf("the output of the endpoint holds level_down:\n%s", endpoint.output())
	}
}

func TestANewKeyInTheKeyFileReplacesTheOldKeyAtOnce(t *testing.T) {
	engine, _ := newFakeEngine(t)
	endpoint := startEndpoint(t, engine.URL)

	status, reply := send(t, http.MethodGet, endpoint.url+"/v1/models", "wrong-key", nil)
	if status != http.StatusUnauthorized || !strings.Contains(reply, keyRefusal) {
		t.Errorf("wrong key: %d %s", status, reply)
	}
	if status, reply := send(t, http.MethodGet, endpoint.url+"/v1/models", firstKey, nil); status != http.StatusOK {
		t.Errorf("first key: %d %s", status, reply)
	}

	if err := os.WriteFile(endpoint.keyFile, []byte("client-key-two"), 0o600); err != nil {
		t.Fatal(err)
	}
	if status, reply := send(t, http.MethodGet, endpoint.url+"/v1/models", firstKey, nil); status != http.StatusUnauthorized {
		t.Errorf("old key after the change: %d %s", status, reply)
	}
	if status, reply := send(t, http.MethodGet, endpoint.url+"/v1/models", "client-key-two", nil); status != http.StatusOK {
		t.Errorf("new key after the change: %d %s", status, reply)
	}

	// The service token is not a client key, also when the key file holds it.
	if err := os.WriteFile(endpoint.keyFile, []byte(serviceToken), 0o600); err != nil {
		t.Fatal(err)
	}
	if status, reply := send(t, http.MethodGet, endpoint.url+"/v1/models", serviceToken, nil); status != http.StatusUnauthorized {
		t.Errorf("service token in the key file: %d %s", status, reply)
	}
}

func TestOnlyTheModelListAndTheEventsNeedTheKeyBesideChat(t *testing.T) {
	engine, _ := newFakeEngine(t)
	endpoint := startEndpoint(t, engine.URL)

	for path, want := range map[string]int{
		"/health": http.StatusOK, "/ready": http.StatusOK, "/version": http.StatusOK,
		"/v1/models": http.StatusUnauthorized, "/events": http.StatusUnauthorized,
	} {
		if status, reply := send(t, http.MethodGet, endpoint.url+path, "", nil); status != want {
			t.Errorf("GET %s without a key: %d %s, want %d", path, status, reply, want)
		}
	}
}

func TestTheRoutesOfTheReferenceClientAreNotServed(t *testing.T) {
	engine, engineRequests := newFakeEngine(t)
	endpoint := startEndpoint(t, engine.URL)

	for _, route := range []string{"POST /v1/agent", "POST /cancel", "POST /v1/permission", "GET /workspace"} {
		method, path, _ := strings.Cut(route, " ")
		status, reply := send(t, method, endpoint.url+path, firstKey, nil)
		if status != http.StatusNotFound && status != http.StatusMethodNotAllowed {
			t.Errorf("%s: %d %s, want 404 or 405", route, status, reply)
		}
	}
	if got := engineRequests(); len(got) != 0 {
		t.Errorf("the engine received %v, want no request", got)
	}
}

func TestTheDefaultAddressIsTheLoopbackAddress(t *testing.T) {
	engine, _ := newFakeEngine(t)

	endpoint := startEndpoint(t, engine.URL, "ATLAS_PROXY_HOST=")

	if !strings.HasPrefix(endpoint.url, "http://127.0.0.1:") {
		t.Errorf("with no ATLAS_PROXY_HOST the command listens on %s, want 127.0.0.1", endpoint.url)
	}
}

func TestSIGTERMEndsAnOpenEventStreamAndExitsWithStatusZero(t *testing.T) {
	engine, _ := newFakeEngine(t)
	endpoint := startEndpoint(t, engine.URL)
	req, err := http.NewRequest(http.MethodGet, endpoint.url+"/events", nil)
	if err != nil {
		t.Fatal(err)
	}
	req.Header.Set("Authorization", "Bearer "+firstKey)
	events, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer events.Body.Close()
	if line, err := bufio.NewReader(events.Body).ReadString('\n'); err != nil || line != ": connected\n" {
		t.Fatalf("event stream began with %q, %v", line, err)
	}

	started := time.Now()
	if err := endpoint.cmd.Process.Signal(syscall.SIGTERM); err != nil {
		t.Fatal(err)
	}
	if err := endpoint.cmd.Wait(); err != nil {
		t.Errorf("exit after SIGTERM: %v, want status 0", err)
	}
	if elapsed := time.Since(started); elapsed > 5*time.Second {
		t.Errorf("the endpoint took %v to stop; the open event stream held it", elapsed)
	}
}

// TestTheSlotCountSettingSelectsTheSlotOfATitle starts the real command with and without ATLAS_PARALLEL_SLOTS.
// An agent turn takes the first slot. Then the engine records the slot that the recorded title request of the client asks for.
func TestTheSlotCountSettingSelectsTheSlotOfATitle(t *testing.T) {
	recording, err := os.ReadFile("../../../../tests/conformance/opencode/2.2.7-title.json")
	if err != nil {
		t.Fatal(err)
	}
	var title map[string]any
	if err := json.Unmarshal(recording, &title); err != nil {
		t.Fatal(err)
	}
	title["stream"] = false
	delete(title, "stream_options")
	agentTurn := map[string]any{"messages": []any{map[string]string{"role": "user", "content": "task"}},
		"tools": []any{map[string]any{"type": "function", "function": map[string]string{"name": "read"}}}}

	for _, tc := range []struct{ setting, wantSlot string }{{"2", "1"}, {"", "0"}} {
		t.Run("ATLAS_PARALLEL_SLOTS="+tc.setting, func(t *testing.T) {
			requestedSlot := make(chan string, 1)
			routes := http.NewServeMux()
			routes.HandleFunc("/v1/chat/completions", func(w http.ResponseWriter, r *http.Request) {
				var body struct {
					Slot json.RawMessage `json:"id_slot"`
				}
				_ = json.NewDecoder(r.Body).Decode(&body)
				requestedSlot <- string(body.Slot)
				io.WriteString(w, `{"choices":[{"message":{"role":"assistant","content":"done"},"finish_reason":"stop"}]}`)
			})
			engine := httptest.NewServer(routes)
			defer engine.Close()
			t.Setenv("ATLAS_PARALLEL_SLOTS", tc.setting) // The command reads an empty setting as not set.
			endpoint := startEndpoint(t, engine.URL)

			status, reply := send(t, http.MethodPost, endpoint.url+"/v1/chat/completions", firstKey, agentTurn)
			if status != http.StatusOK {
				t.Fatalf("agent turn: %d %s", status, reply)
			}
			<-requestedSlot // The slot of the agent turn.
			status, reply = send(t, http.MethodPost, endpoint.url+"/v1/chat/completions", firstKey, title)
			if status != http.StatusOK {
				t.Fatalf("title request: %d %s", status, reply)
			}
			if got := <-requestedSlot; got != tc.wantSlot {
				t.Errorf("the title asked for slot %s, want %s", got, tc.wantSlot)
			}
		})
	}
}

// TestTheLogMasksAValueThatLooksLikeACredential starts the real command with a port setting that holds a credential.
// The start fails on that port, and the error line must show the value masked.
func TestTheLogMasksAValueThatLooksLikeACredential(t *testing.T) {
	dir := t.TempDir()
	binary := filepath.Join(dir, "atlas-endpoint")
	if out, err := exec.Command("go", "build", "-buildvcs=false", "-o", binary, ".").CombinedOutput(); err != nil {
		t.Fatalf("go build: %v\n%s", err, out)
	}
	cmd := exec.Command(binary)
	cmd.Env = append(os.Environ(), "ATLAS_SERVICE_TOKEN_FILE="+filepath.Join(dir, "absent-token"),
		"ATLAS_PROXY_HOST=127.0.0.1", "ATLAS_PROXY_PORT=password=planted-value")
	output, err := cmd.CombinedOutput()
	if err == nil {
		t.Errorf("the endpoint started on a port that is not a port, want an error exit:\n%s", output)
	}
	if !strings.Contains(string(output), "password=[FILTERED]") {
		t.Errorf("the log does not show the masked value:\n%s", output)
	}
	if strings.Contains(string(output), "planted-value") {
		t.Errorf("the log holds the planted value:\n%s", output)
	}
}

// newFakeEngine answers like the engine, and lists the requests that it received.
func newFakeEngine(t *testing.T) (*httptest.Server, func() []string) {
	t.Helper()
	var mu sync.Mutex
	var received []string
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		received = append(received, r.Method+" "+r.URL.Path)
		mu.Unlock()
		if r.Header.Get("Authorization") != "Bearer "+serviceToken {
			w.WriteHeader(http.StatusUnauthorized)
			return
		}
		var chat struct{ Stream bool }
		switch r.URL.Path {
		case "/health":
		case "/v1/models":
			io.WriteString(w, `{"object":"list","data":[{"id":"engine-model"}]}`)
		case "/props":
			io.WriteString(w, `{"default_generation_settings":{"n_ctx":8192}}`)
		case "/apply-template":
			io.WriteString(w, `{"prompt":"the prompt of the request"}`)
		case "/tokenize":
			io.WriteString(w, `{"tokens":[1,2,3,4,5,6,7,8,9]}`)
		case "/v1/chat/completions":
			if json.NewDecoder(r.Body).Decode(&chat) == nil && chat.Stream {
				w.Header().Set("Content-Type", "text/event-stream")
				io.WriteString(w, "data: "+`{"choices":[{"index":0,"delta":{"role":"assistant","content":"The color is violet."}}]}`+"\n\n"+
					"data: "+`{"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}`+"\n\n"+
					"data: "+`{"choices":[],"usage":{"prompt_tokens":9,"completion_tokens":5,"total_tokens":14}}`+"\n\n"+
					"data: [DONE]\n\n")
				return
			}
			w.Header().Set("Content-Type", "application/json")
			io.WriteString(w, `{"choices":[{"index":0,"message":{"role":"assistant","content":"The color is violet."},"finish_reason":"stop"}],`+
				`"usage":{"prompt_tokens":9,"completion_tokens":5,"total_tokens":14}}`)
		default:
			http.NotFound(w, r)
		}
	}))
	t.Cleanup(engine.Close)
	return engine, func() []string {
		mu.Lock()
		defer mu.Unlock()
		return append([]string(nil), received...)
	}
}

type endpointProcess struct {
	cmd     *exec.Cmd
	url     string
	keyFile string
	output  func() string // All that the command wrote until now. It is complete only after the command stopped.
}

// startEndpoint builds the command and starts it on a port that the system selects, with the key files in a temporary folder.
// The test does not select the port: another process could take it before the command listens.
// When the test ends, it stops the command and checks that its output holds no key.
// Each of settings is one more NAME=value setting of the command.
func startEndpoint(t *testing.T, engineURL string, settings ...string) endpointProcess {
	t.Helper()
	dir := t.TempDir()
	binary := filepath.Join(dir, "atlas-endpoint")
	if out, err := exec.Command("go", "build", "-buildvcs=false", "-o", binary, ".").CombinedOutput(); err != nil {
		t.Fatalf("go build: %v\n%s", err, out)
	}
	keyFile, tokenFile := filepath.Join(dir, "endpoint-key"), filepath.Join(dir, "service-token")
	if err := os.WriteFile(keyFile, []byte(firstKey), 0o600); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(tokenFile, []byte(serviceToken+"\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	outputFile, err := os.Create(filepath.Join(dir, "output"))
	if err != nil {
		t.Fatal(err)
	}
	defer outputFile.Close()
	output := func() string {
		text, err := os.ReadFile(outputFile.Name())
		if err != nil {
			t.Error(err)
		}
		return string(text)
	}

	cmd := exec.Command(binary)
	cmd.Env = append(os.Environ(), "HOME="+dir, "ATLAS_INFERENCE_URL="+engineURL, "ATLAS_SERVICE_TOKEN_FILE="+tokenFile,
		"ATLAS_ENDPOINT_KEY_FILE="+keyFile, "ATLAS_PROXY_HOST=127.0.0.1", "ATLAS_PROXY_PORT=0")
	cmd.Env = append(cmd.Env, settings...)
	cmd.Stdout, cmd.Stderr = outputFile, outputFile
	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		if cmd.ProcessState == nil {
			_ = cmd.Process.Signal(syscall.SIGTERM)
			_ = cmd.Wait()
		}
		for _, key := range []string{firstKey, "client-key-two", serviceToken} {
			if strings.Contains(output(), key) {
				t.Errorf("the output of the endpoint holds a key:\n%s", output())
			}
		}
	})

	return endpointProcess{cmd: cmd, url: "http://" + waitForAddress(t, output), keyFile: keyFile, output: output}
}

// waitForAddress gives the address in the line that the command writes when it listens.
func waitForAddress(t *testing.T, output func() string) string {
	t.Helper()
	for deadline := time.Now().Add(10 * time.Second); time.Now().Before(deadline); time.Sleep(10 * time.Millisecond) {
		if _, rest, found := strings.Cut(output(), "atlas-endpoint listening address="); found {
			if address, _, complete := strings.Cut(rest, "\n"); complete {
				return address
			}
		}
	}
	t.Fatalf("the endpoint did not listen in 10 seconds. Its output:\n%s", output())
	return ""
}

// send sends one request with the client key, when key is not empty, and gives the status and the body of the reply.
func send(t *testing.T, method, url, key string, body any) (int, string) {
	t.Helper()
	var payload io.Reader
	if body != nil {
		encoded, err := json.Marshal(body)
		if err != nil {
			t.Fatal(err)
		}
		payload = bytes.NewReader(encoded)
	}
	req, err := http.NewRequest(method, url, payload)
	if err != nil {
		t.Fatal(err)
	}
	req.Header.Set("User-Agent", "opencode/latest/2.2.7/cli")
	if key != "" {
		req.Header.Set("Authorization", "Bearer "+key)
	}
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	reply, err := io.ReadAll(resp.Body)
	if err != nil {
		t.Fatal(err)
	}
	return resp.StatusCode, string(reply)
}
