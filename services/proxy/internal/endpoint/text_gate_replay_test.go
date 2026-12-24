package endpoint

import (
	"encoding/json"
	"os"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
)

// textReplay is the replay with the text gates on.
type textReplay struct {
	route                          *storedRoute
	requests, textReplies          int
	matches                        map[string]int // By check and grade of the run, for example "announced_tool pass".
	moreModelCalls, changedReplies int
}

// TestTextGateReplay is the harm replay of the text gates (docs/reports/4.0/text-gates.md) on private records.
// ATLAS_TEXT_REPLAY_FIT and ATLAS_TEXT_REPLAY_FRESH name the folders of the runs, and each folder has a runs.jsonl.
// The engine gives the stored reply again as the repair, so each client must get its stored reply. The test prints only counts.
func TestTextGateReplay(t *testing.T) {
	if os.Getenv("ATLAS_TEXT_REPLAY_FIT") == "" {
		t.Skip("ATLAS_TEXT_REPLAY_FIT names no folder")
	}
	seen := map[string]bool{}
	for _, group := range []string{"ATLAS_TEXT_REPLAY_FIT", "ATLAS_TEXT_REPLAY_FRESH"} {
		runs := newRuns(t, os.Getenv(group), seen)
		t.Run(group, func(t *testing.T) {
			t.Parallel()
			replay := &textReplay{matches: map[string]int{}, route: newStoredRoute(t, ChatCompletions{FormChecks: true, TextGates: true})}
			for _, run := range runs {
				replay.sendRun(t, run)
			}
			t.Logf("runs %d, requests with a reply %d, text replies %d", len(runs), replay.requests, replay.textReplies)
			t.Logf("matches by check and grade %v, more model calls %d, changed replies %d", replay.matches, replay.moreModelCalls, replay.changedReplies)
			if replay.changedReplies != 0 {
				t.Error("the client got another reply than the stored one")
			}
		})
	}
}

func (r *textReplay) sendRun(t *testing.T, run storedRun) {
	records, _ := clientRequests(t, readLines(t, run.requestsFile))
	for _, record := range records {
		stored, changed := r.route.send(t, record)
		r.requests++
		if changed {
			r.changedReplies++
		}
		if endsWithText(t, record.Body, stored) {
			r.textReplies++
		}
		if check := failedTextCheck(t, r.route.log.String()); check != "" {
			r.matches[check+" "+run.grade]++
			r.moreModelCalls += len(r.route.generations) - 1
		}
	}
}

// endsWithText tells if a reply to the user is complete and has text and no tool call.
// A session title, which has no tool definitions, and a summary for a compaction are no such replies.
func endsWithText(t *testing.T, body []byte, reply clientReply) bool {
	t.Helper()
	var client openai.Request
	var fields struct{ Tools []json.RawMessage }
	if json.Unmarshal(body, &client) != nil || json.Unmarshal(body, &fields) != nil {
		t.Fatal("a stored request is not readable")
	}
	summary := ChatCompletions{CompactionPrompts: profiles.Compaction.SummaryPrompts}.compaction(client.Messages)
	return len(fields.Tools) > 0 && !summary && reply.finish == "stop" &&
		finalText(reply.message) && strings.TrimSpace(*reply.message.Content) != ""
}

// failedTextCheck gives the check of the "text check" row in the route log, or "".
func failedTextCheck(t *testing.T, log string) string {
	t.Helper()
	for line := range strings.Lines(log) {
		var row struct{ Msg, Check string }
		if err := json.Unmarshal([]byte(line), &row); err != nil {
			t.Fatal(err)
		}
		if row.Msg == "text check" {
			return row.Check
		}
	}
	return ""
}
