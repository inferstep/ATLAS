package candidates

import (
	"encoding/json"
	"os"
	"reflect"
	"slices"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

const recording = "../../../../tests/conformance/opencode/2.2.7-failed-runs/"

// The test joins two recordings in code: a turn with one failed check, and then the cut reply
// and the row that the client wrote after it. That row keeps the position when the client profile lists it.
func TestChainPositionAfterAClientRow(t *testing.T) {
	var cutReply struct {
		Messages []openai.Message `json:"messages"`
	}
	readJSON(t, "../../../../tests/conformance/opencode/2.2.7-two-tasks/03.json", &cutReply)
	prefix := failedTurn(t)[:8]
	messages := slices.Concat(prefix, cutReply.Messages[5:7])
	tools := verifier.Tools{Map: profiles.Tools}
	want := ChainPosition(prefix, tools)
	if len(want.Failed) == 0 {
		t.Fatal("the recorded turn has no failed check")
	}

	if got := ChainPosition(messages, tools); len(got.Failed) != 0 {
		t.Errorf("without the list: got failed checks %v, want none", got.Failed)
	}
	tools.ClientRows = profiles.Compaction.ClientRows
	if got := ChainPosition(messages, tools); !reflect.DeepEqual(got, want) {
		t.Errorf("with the list: got %+v, want %+v", got, want)
	}
}

func TestChainPositionForEachNumberOfFailedChecks(t *testing.T) {
	messages := []openai.Message{{Role: "user", Content: json.RawMessage(`"Print the sum."`)}}
	for failed, want := range []Position{
		{Stage: ""}, {Stage: "pr_cot"}, {Stage: "refinement"}, {Stage: "pr_cot"}, {Stage: "refinement"}, {Stage: "pr_cot"}, {Stop: true},
	} {
		got := ChainPosition(messages, clientTools)

		if got.Stage != want.Stage || got.Stop != want.Stop || len(got.Failed) != failed {
			t.Errorf("%d failed checks: got %+v, want stage %q and stop %v", failed, got, want.Stage, want.Stop)
		}
		messages = append(messages, writeAndTest(failed, "print(14)\n", "1 failed\n\nExit code: 1")...)
	}
}

func readJSON(t *testing.T, path string, value any) {
	t.Helper()
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(data, value); err != nil {
		t.Fatal(err)
	}
}
