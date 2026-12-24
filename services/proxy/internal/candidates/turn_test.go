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

// The recorded turn has six failed check runs, with a repeated run and reads between them.
// A row of positions.json gives the number of messages of one recorded request and the position it must give.
func TestTurnPositionOnTheRecordedTurn(t *testing.T) {
	var body struct {
		Messages []openai.Message `json:"messages"`
	}
	readJSON(t, recording+"17.json", &body)
	var rows []struct {
		Request  int    `json:"request"`
		Messages int    `json:"messages"`
		Stage    string `json:"stage"`
		Failed   []int  `json:"failed"`
		Stop     bool   `json:"stop"`
	}
	readJSON(t, recording+"positions.json", &rows)
	if len(rows) != 17 {
		t.Fatalf("positions.json has %d rows, want one for each of the 17 requests", len(rows))
	}
	tools := verifier.Tools{Map: profiles.Tools}

	for _, row := range rows {
		got := TurnPosition(body.Messages[:row.Messages], tools)

		if got.Stage != row.Stage || !slices.Equal(got.Failed, row.Failed) || got.Stop != row.Stop {
			t.Errorf("request %d: got %+v, want stage %q, failed %v, stop %v",
				row.Request, got, row.Stage, row.Failed, row.Stop)
		}
	}
}

// The test joins two recordings in code: the turn up to its first failed check, and then the cut reply
// and the row that the client wrote after it. That row keeps the position when the client profile lists it.
func TestTurnPositionAfterAClientRow(t *testing.T) {
	var failedRuns, cutReply struct {
		Messages []openai.Message `json:"messages"`
	}
	readJSON(t, recording+"17.json", &failedRuns)
	readJSON(t, "../../../../tests/conformance/opencode/2.2.7-two-tasks/03.json", &cutReply)
	var rows []struct {
		Messages int   `json:"messages"`
		Failed   []int `json:"failed"`
	}
	readJSON(t, recording+"positions.json", &rows)
	var prefix []openai.Message
	for _, row := range rows {
		if len(row.Failed) > 0 {
			prefix = failedRuns.Messages[:row.Messages]
			break
		}
	}
	messages := slices.Concat(prefix, cutReply.Messages[5:7])
	tools := verifier.Tools{Map: profiles.Tools}
	want := TurnPosition(prefix, tools)
	if len(want.Failed) == 0 {
		t.Fatal("the recorded turn has no failed check")
	}

	if got := TurnPosition(messages, tools); len(got.Failed) != 0 {
		t.Errorf("without the list: got failed checks %v, want none", got.Failed)
	}
	tools.ClientRows = profiles.Compaction.ClientRows
	if got := TurnPosition(messages, tools); !reflect.DeepEqual(got, want) {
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
