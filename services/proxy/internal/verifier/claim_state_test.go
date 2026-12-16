package verifier

import (
	"bufio"
	"bytes"
	"encoding/json"
	"os"
	"path/filepath"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

// TestClaimStates writes the checked state of each work request of the runs of the claim test.
// docs/reports/4.0/verifier-claim-test.md registers the test. The state file is claim-states.jsonl in the
// records folder, for scripts/eval/verifier_claim_test.py.
func TestClaimStates(t *testing.T) {
	round := os.Getenv("ATLAS_CLAIM_ROUND")
	if round == "" {
		t.Skip("set ATLAS_CLAIM_ROUND to the private records folder of the claim test")
	}
	if err := os.WriteFile(filepath.Join(round, "claim-states.jsonl"), claimStates(t, round), 0o600); err != nil {
		t.Fatal(err)
	}
}

// The synthetic round is the one of TestCheckedRunReplayOnSyntheticRound. Request 4 of run-1 is a side call.
func TestClaimStatesOnSyntheticRound(t *testing.T) {
	want := `{"run":"run-1","request":1,"state":"none"}
{"run":"run-1","request":2,"state":"unchecked"}
{"run":"run-1","request":3,"state":"failed"}
{"run":"run-1","request":5,"state":"unchecked"}
{"run":"run-1","request":6,"state":"passed"}
{"run":"run-1","request":7,"state":"passed"}
{"run":"run-1","request":8,"state":"none"}
{"run":"run-2","request":1,"state":"none"}
{"run":"run-2","request":2,"state":"none"}
{"run":"run-3","request":1,"state":"passed"}
{"run":"run-3","request":2,"state":"passed"}
{"run":"run-4","request":1,"state":"failed"}
`
	if got := string(claimStates(t, "testdata/round")); got != want {
		t.Fatalf("got\n%s\nwant\n%s", got, want)
	}
}

type claimState struct {
	Run     string `json:"run"`
	Request int    `json:"request"`
	State   State  `json:"state"`
}

// claimStates gives one JSON line for each work request of a records folder: runs.jsonl and its request files.
// The state is CheckedState of the messages of the request, so it is the state at the reply to that request.
func claimStates(t *testing.T, folder string) []byte {
	t.Helper()
	manifest, err := os.ReadFile(filepath.Join(folder, "runs.jsonl"))
	if err != nil {
		t.Fatal(err)
	}
	var out bytes.Buffer
	lines := json.NewEncoder(&out)
	for _, row := range bytes.Split(bytes.TrimSpace(manifest), []byte("\n")) {
		var run struct {
			Run          string `json:"run"`
			RequestsFile string `json:"requests_file"`
		}
		if err := json.Unmarshal(row, &run); err != nil || !filepath.IsLocal(run.RequestsFile) {
			t.Fatal("invalid run row")
		}
		writeRunStates(t, filepath.Join(folder, run.RequestsFile), run.Run, lines)
	}
	return out.Bytes()
}

// writeRunStates writes the line of each work request of one request file.
func writeRunStates(t *testing.T, path, run string, lines *json.Encoder) {
	t.Helper()
	file, err := os.Open(path)
	if err != nil {
		t.Fatal(err)
	}
	defer file.Close()
	requests := bufio.NewScanner(file)
	requests.Buffer(nil, 64<<20)
	for requests.Scan() {
		var record struct {
			Request int    `json:"request"`
			Kind    string `json:"kind"`
			Body    struct {
				Messages []openai.Message `json:"messages"`
			} `json:"body"`
		}
		if err := json.Unmarshal(requests.Bytes(), &record); err != nil {
			t.Fatal("invalid request row")
		}
		if record.Kind == "work" {
			_ = lines.Encode(claimState{run, record.Request, CheckedState(record.Body.Messages, openCode)})
		}
	}
	if err := requests.Err(); err != nil {
		t.Fatal(err)
	}
}
