package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"strings"
	"sync"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/wire"
)

func TestV3StagesOff(t *testing.T) {
	known := strings.Join(v3Stages, ",")
	for name, tc := range map[string]struct {
		value   string
		want    map[string]bool
		refused bool
	}{
		"empty":      {value: "", want: map[string]bool{}},
		"two stages": {value: "plansearch,divsampling", want: map[string]bool{"plansearch": false, "divsampling": false}},
		"spaces around a name": {
			value: " plansearch , divsampling ",
			want:  map[string]bool{"plansearch": false, "divsampling": false},
		},
		"an unknown name":              {value: "plan_search", refused: true},
		"an empty name between commas": {value: "plansearch,,divsampling", refused: true},
		"an empty name at the end":     {value: "plansearch,", refused: true},
	} {
		t.Run(name, func(t *testing.T) {
			t.Setenv("ATLAS_V3_STAGES_OFF", tc.value)

			got, err := v3StagesOff()

			if tc.refused {
				if err == nil || !strings.Contains(err.Error(), "ATLAS_V3_STAGES_OFF") ||
					!strings.Contains(err.Error(), known) {
					t.Errorf("ATLAS_V3_STAGES_OFF=%q: got %v, error %v; want an error that names the setting and the known stages %s",
						tc.value, got, err, known)
				}
				return
			}
			if err != nil || !reflect.DeepEqual(got, tc.want) {
				t.Errorf("ATLAS_V3_STAGES_OFF=%q: got %v, error %v; want %v", tc.value, got, err, tc.want)
			}
		})
	}
}

// The endpoint program sends the stages object to the V3 service: the empty object with
// no setting or an empty setting, and each named stage as false with a setting.
func TestTheEndpointProgramSendsTheStagesToTheV3Service(t *testing.T) {
	const modelCode = "import sys\n\n\ndef read_numbers(path):\n    numbers = []\n    for line in open(path):\n        numbers.append(line)\n    return numbers\n\n\nprint(sum(read_numbers(\"numbers.txt\")))\n"
	const v3Code = "import sys\n\n\ndef read_numbers(path):\n    numbers = []\n    for line in open(path):\n        numbers.append(int(line))\n    return numbers\n\n\nprint(sum(read_numbers(\"numbers.txt\")))\n"

	engine := fakeWriteEngine(t, modelCode)

	var mu sync.Mutex
	var bodies []string
	v3 := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		body, err := io.ReadAll(r.Body)
		if err != nil {
			t.Error(err)
		}
		mu.Lock()
		bodies = append(bodies, string(body))
		mu.Unlock()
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

	for _, tc := range []struct {
		name     string
		settings []string
		want     string
	}{
		{"no setting", []string{"ATLAS_EVIDENCE_CHAIN=true", "ATLAS_V3_URL=" + v3.URL}, `"stages":{}`},
		{"an empty setting", []string{"ATLAS_EVIDENCE_CHAIN=true", "ATLAS_V3_URL=" + v3.URL, "ATLAS_V3_STAGES_OFF="}, `"stages":{}`},
		{"two stages off", []string{"ATLAS_EVIDENCE_CHAIN=true", "ATLAS_V3_URL=" + v3.URL,
			"ATLAS_V3_STAGES_OFF=plansearch,divsampling"}, `"stages":{"divsampling":false,"plansearch":false}`},
	} {
		t.Run(tc.name, func(t *testing.T) {
			mu.Lock()
			bodies = nil
			mu.Unlock()

			endpoint := startEndpoint(t, engine.URL, tc.settings...)
			status, reply := send(t, http.MethodPost, endpoint.url+"/v1/chat/completions", firstKey, request)

			if status != http.StatusOK || !strings.Contains(reply, "int(line)") {
				t.Fatalf("status %d, reply %s; want 200 with the V3 replacement", status, reply)
			}
			mu.Lock()
			defer mu.Unlock()
			if len(bodies) != 1 {
				t.Fatalf("the V3 service got %d requests, want 1", len(bodies))
			}
			if !strings.Contains(bodies[0], tc.want) {
				t.Errorf("the V3 service got %s, want it to hold %s", bodies[0], tc.want)
			}
		})
	}
}

func TestTheEndpointDoesNotStartWithAWrongV3StagesOff(t *testing.T) {
	dir := t.TempDir()
	binary := filepath.Join(dir, "atlas-endpoint")
	if out, err := exec.Command("go", "build", "-buildvcs=false", "-o", binary, ".").CombinedOutput(); err != nil {
		t.Fatalf("go build: %v\n%s", err, out)
	}
	known := strings.Join(v3Stages, ",")
	for _, settings := range [][]string{
		{"ATLAS_EVIDENCE_CHAIN=true", "ATLAS_V3_STAGES_OFF=plan_search"},
		{"ATLAS_EVIDENCE_CHAIN=true", "ATLAS_V3_STAGES_OFF=plansearch,,divsampling"},
	} {
		cmd := exec.Command(binary)
		cmd.Env = append(os.Environ(), "HOME="+dir, "ATLAS_SERVICE_TOKEN_FILE="+filepath.Join(dir, "absent-token"),
			"ATLAS_PROXY_HOST=127.0.0.1", "ATLAS_PROXY_PORT=0")
		cmd.Env = append(cmd.Env, settings...)

		output, err := cmd.CombinedOutput()

		if err == nil || !strings.Contains(string(output), "ATLAS_V3_STAGES_OFF") ||
			!strings.Contains(string(output), known) {
			t.Errorf("%v: error %v, output\n%s\nwant an error exit that names ATLAS_V3_STAGES_OFF and the known stages %s",
				settings, err, output, known)
		}
	}
}

// With the evidence chain off, the endpoint does not read ATLAS_V3_STAGES_OFF,
// so a wrong value does not stop the start.
func TestTheEndpointStartsWithAWrongV3StagesOffWhenTheEvidenceChainIsOff(t *testing.T) {
	engine, _ := newFakeEngine(t)

	endpoint := startEndpoint(t, engine.URL, "ATLAS_EVIDENCE_CHAIN=false",
		"ATLAS_V3_STAGES_OFF=plan_search,,divsampling")
	status, reply := send(t, http.MethodGet, endpoint.url+"/v1/models", firstKey, nil)

	if status != http.StatusOK {
		t.Errorf("GET /v1/models: %d %s, want 200", status, reply)
	}
}
