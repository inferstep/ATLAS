package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"slices"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/wire"
)

func TestServiceSettings(t *testing.T) {
	const names = "ATLAS_V3_URL ATLAS_V3_MODEL_CALLS ATLAS_V3_REPAIRS"
	for name, tc := range map[string]struct {
		settings   map[string]string
		wantURL    string
		wantLimits wire.V3Limits
		refused    bool
	}{
		"no setting": {
			wantURL: "http://localhost:8070", wantLimits: wire.V3Limits{ModelCalls: 40, Candidates: 6, Repairs: 2}},
		"the smallest counts": {
			settings: map[string]string{"ATLAS_V3_URL": "http://v3.test:9000/", "ATLAS_V3_MODEL_CALLS": "0", "ATLAS_V3_REPAIRS": "0"},
			wantURL:  "http://v3.test:9000", wantLimits: wire.V3Limits{ModelCalls: 0, Candidates: 6, Repairs: 0}},
		"an address with no scheme": {settings: map[string]string{"ATLAS_V3_URL": "localhost:8070"}, refused: true},
		"model calls below zero":    {settings: map[string]string{"ATLAS_V3_MODEL_CALLS": "-1"}, refused: true},
		"model calls not whole":     {settings: map[string]string{"ATLAS_V3_MODEL_CALLS": "1.5"}, refused: true},
		"repairs not a number":      {settings: map[string]string{"ATLAS_V3_REPAIRS": "two"}, refused: true},
	} {
		t.Run(name, func(t *testing.T) {
			for _, setting := range strings.Fields(names) {
				t.Setenv(setting, tc.settings[setting])
			}

			url, limits, err := serviceSettings()

			if (err != nil) != tc.refused {
				t.Fatalf("got error %v, want refused %v", err, tc.refused)
			}
			if !tc.refused && (url != tc.wantURL || limits != tc.wantLimits) {
				t.Errorf("got %q %+v, want %q %+v", url, limits, tc.wantURL, tc.wantLimits)
			}
		})
	}
}

// The command starts with the evidence chain off, also with a V3 address where no service runs and with a count
// that the command refuses when the evidence chain is on. The V3 service gets no request.
func TestTheEndpointStartsWithTheEvidenceChainOffAndSendsTheServiceNoRequest(t *testing.T) {
	var serviceRequests atomic.Int32
	service := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) { serviceRequests.Add(1) }))
	defer service.Close()
	stopped := httptest.NewServer(http.NotFoundHandler())
	stopped.Close()
	recording, err := os.ReadFile("../../../../tests/conformance/opencode/2.5.1-read-result.json")
	if err != nil {
		t.Fatal(err)
	}
	for name, settings := range map[string][]string{
		"no switch setting":        {"ATLAS_V3_URL=" + service.URL},
		"the switch is off":        {"ATLAS_EVIDENCE_CHAIN=false", "ATLAS_V3_URL=" + service.URL, "ATLAS_V3_REPAIRS=two"},
		"off and no service there": {"ATLAS_EVIDENCE_CHAIN=false", "ATLAS_V3_URL=" + stopped.URL},
	} {
		engine, _ := newFakeEngine(t)

		endpoint := startEndpoint(t, engine.URL, settings...)
		status, reply := send(t, http.MethodPost, endpoint.url+"/v1/chat/completions", firstKey, json.RawMessage(recording))

		if status != http.StatusOK || !strings.Contains(reply, "violet") || serviceRequests.Load() != 0 {
			t.Errorf("%s: status %d, %d service requests, reply %s", name, status, serviceRequests.Load(), reply)
		}
	}
}

func fakeWriteEngine(t *testing.T, modelCode string) *httptest.Server {
	t.Helper()
	writeArgs, _ := json.Marshal(map[string]string{"path": "total.py", "content": modelCode})
	engineReply, _ := json.Marshal(map[string]any{
		"choices": []map[string]any{{
			"index": 0,
			"message": map[string]any{
				"role": "assistant",
				"tool_calls": []map[string]any{{
					"id":   "call_1",
					"type": "function",
					"function": map[string]string{
						"name":      "write",
						"arguments": string(writeArgs),
					},
				}},
			},
			"finish_reason": "tool_calls",
		}},
		"usage": map[string]int{"prompt_tokens": 9, "completion_tokens": 4, "total_tokens": 13},
	})
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Authorization") != "Bearer "+serviceToken {
			w.WriteHeader(http.StatusUnauthorized)
			return
		}
		switch r.URL.Path {
		case "/health":
		case "/props":
			io.WriteString(w, `{"default_generation_settings":{"n_ctx":8192}}`)
		case "/apply-template":
			io.WriteString(w, `{"prompt":"the prompt of the request"}`)
		case "/tokenize":
			io.WriteString(w, `{"tokens":[1,2,3,4,5]}`)
		case "/v1/chat/completions":
			w.Header().Set("Content-Type", "application/json")
			_, _ = w.Write(engineReply)
		default:
			http.NotFound(w, r)
		}
	}))
	t.Cleanup(engine.Close)
	return engine
}

func TestTheEndpointSendsTheServiceTokenToTheV3Service(t *testing.T) {
	const modelCode = "import sys\n\n\ndef read_numbers(path):\n    numbers = []\n    for line in open(path):\n        numbers.append(line)\n    return numbers\n\n\nprint(sum(read_numbers(\"numbers.txt\")))\n"
	const v3Code = "import sys\n\n\ndef read_numbers(path):\n    numbers = []\n    for line in open(path):\n        numbers.append(int(line))\n    return numbers\n\n\nprint(sum(read_numbers(\"numbers.txt\")))\n"

	engine := fakeWriteEngine(t, modelCode)

	var mu sync.Mutex
	var v3Auth []string
	v3 := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		v3Auth = append(v3Auth, r.Header.Values("Authorization")...)
		mu.Unlock()
		if r.URL.Path != "/v3/generate" || r.Header.Get("Authorization") != "Bearer "+serviceToken {
			http.Error(w, "unauthorized", http.StatusUnauthorized)
			return
		}
		data, _ := json.Marshal(wire.V3GenerateResponse{Code: v3Code, Passed: true, PhaseSolved: "pr_cot"})
		w.Header().Set("Content-Type", "text/event-stream")
		fmt.Fprintf(w, "event: result\ndata: %s\n\ndata: [DONE]\n\n", data)
	}))
	defer v3.Close()

	recording, err := os.ReadFile("../../../../tests/conformance/opencode/2.2.7-failed-runs/17.json")
	if err != nil {
		t.Fatal(err)
	}
	// The first eight messages end with a failed check run. Only a failed test command starts a repair, so the check is pytest here.
	recording = bytes.ReplaceAll(recording, []byte("python3 total.py"), []byte("pytest"))
	var request map[string]any
	if err := json.Unmarshal(recording, &request); err != nil {
		t.Fatal(err)
	}
	request["messages"] = request["messages"].([]any)[:8]
	request["stream"] = false
	delete(request, "stream_options")

	endpoint := startEndpoint(t, engine.URL, "ATLAS_EVIDENCE_CHAIN=true", "ATLAS_V3_URL="+v3.URL)
	status, reply := send(t, http.MethodPost, endpoint.url+"/v1/chat/completions", firstKey, request)

	if status != http.StatusOK || !strings.Contains(reply, "int(line)") {
		t.Fatalf("status %d, reply %s; want 200 with V3 replacement", status, reply)
	}
	mu.Lock()
	gotAuth := append([]string(nil), v3Auth...)
	mu.Unlock()
	if !slices.Equal(gotAuth, []string{"Bearer " + serviceToken}) {
		t.Errorf("V3 received Authorization headers %q, want [Bearer %s]", gotAuth, serviceToken)
	}
	_ = endpoint.cmd.Process.Signal(syscall.SIGTERM)
	_ = endpoint.cmd.Wait()
	logs := endpoint.output()
	for _, secret := range []string{serviceToken, firstKey} {
		if strings.Contains(logs, secret) {
			t.Errorf("endpoint output leaked secret %q:\n%s", secret, logs)
		}
	}
}
