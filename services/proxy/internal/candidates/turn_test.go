package candidates

import (
	"encoding/json"
	"os"
	"slices"
	"testing"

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
	tools := verifier.Tools{Change: []string{"write", "edit"}, Shell: "shell"}

	for _, row := range rows {
		got := TurnPosition(body.Messages[:row.Messages], tools)

		if got.Stage != row.Stage || !slices.Equal(got.Failed, row.Failed) || got.Stop != row.Stop {
			t.Errorf("request %d: got %+v, want stage %q, failed %v, stop %v",
				row.Request, got, row.Stage, row.Failed, row.Stop)
		}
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
