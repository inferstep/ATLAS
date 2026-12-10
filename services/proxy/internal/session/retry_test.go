package session

import (
	"encoding/json"
	"path/filepath"
	"reflect"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

func reopenRequest(t *testing.T, options Options, request openai.Request) *Turn {
	t.Helper()
	key := Identify("", nil, request.Messages)
	turn, err := NewStore(options).BeginRequest(t.Context(), AgentTurn, key, request)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(turn.Close)
	return turn
}

func TestUnansweredRetryKeepsOnlyItsRepairs(t *testing.T) {
	opts := Options{DataDir: t.TempDir()}
	request := openai.Request{Messages: []openai.Message{textMessage("user", "work")}}
	prefix := reopenRequest(t, opts, request)
	prefix.Record(Event{Kind: Repair, Turn: 1})
	prefix.Close()

	sibling := openai.Request{Messages: append(request.Messages, textMessage("user", "left"))}
	left := reopenRequest(t, opts, sibling)
	left.Record(Event{Kind: Repair, Turn: 2})
	left.Close()

	request.Messages = append(request.Messages, textMessage("user", "right"))
	first := reopenRequest(t, opts, request)
	first.Record(Event{Kind: Repair, Turn: 1})
	first.Record(Event{Kind: TurnStarted, Turn: 2})
	first.Record(Event{Kind: Repair, Turn: 2})
	first.Record(Event{Kind: Repair, Turn: 2})
	// A completion event does not prove that the caller saved its reply.
	first.Record(Event{Kind: TurnFinished, Turn: 2})
	first.Close()

	retry := reopenRequest(t, opts, request)
	if retry.Retry != UnansweredRetry || retry.RepairCount != 2 {
		t.Fatalf("retry %q with %d repairs", retry.Retry, retry.RepairCount)
	}
	retry.Record(Event{Kind: Repair, Turn: 2})
	if retry.RepairCount != 3 {
		t.Fatalf("repair count after more work = %d", retry.RepairCount)
	}
	retry.Close()

	saved := reopenRequest(t, opts, request)
	if saved.Retry != UnansweredRetry || saved.RepairCount != 3 {
		t.Fatalf("saved retry %q with %d repairs", saved.Retry, saved.RepairCount)
	}
}

func TestAnsweredRetryGeneratesSiblingReplies(t *testing.T) {
	opts := Options{DataDir: t.TempDir()}
	request := openai.Request{Model: "model A", Messages: []openai.Message{textMessage("user", "work")}}
	answers := []string{"A", "B"}
	calls := 0
	generate := func(turn *Turn) {
		reply := textMessage("assistant", answers[calls])
		calls++
		if err := turn.RecordReply(reply); err != nil {
			t.Fatal(err)
		}
	}

	first := reopenRequest(t, opts, request)
	first.Record(Event{Kind: Repair, Repair: "repair for A"})
	generate(first)
	first.Close()
	request.Model = "model B"
	retry := reopenRequest(t, opts, request)
	if retry.Retry != AnsweredRetry || retry.RepairCount != 0 {
		t.Fatalf("answered retry %q with %d repairs", retry.Retry, retry.RepairCount)
	}
	retry.Record(Event{Kind: Repair, Repair: "repair for B"})
	generate(retry)
	retry.Close()

	key := Identify("", nil, request.Messages)
	rows := readRecords[messageRecord](t, filepath.Join(opts.DataDir, "sessions", key.String(), "messages"))
	if len(rows) != 3 || rows[1].Parent != rows[0].Hash || rows[2].Parent != rows[0].Hash {
		t.Fatalf("reply tree = %+v", rows)
	}
	if calls != 2 || rows[1].ContentHash != contentHash(textMessage("assistant", "A")) || rows[2].ContentHash != contentHash(textMessage("assistant", "B")) {
		t.Fatalf("generated %d answers, stored %+v", calls, rows)
	}

	for _, answer := range answers {
		continuation := openai.Request{Messages: append(request.Messages, textMessage("assistant", answer))}
		turn := reopenRequest(t, opts, continuation)
		turn.Record(Event{Kind: Repair, Repair: "continued from " + answer})
		turn.Close()
	}
	attempts := [][]Event{first.Events, retry.Events}
	for i, answer := range answers {
		continuation := openai.Request{Messages: append(request.Messages, textMessage("assistant", answer))}
		saved := reopenRequest(t, opts, continuation)
		if len(saved.Events) != 3 || !reflect.DeepEqual(saved.Events[:2], attempts[i]) || saved.Events[2].Repair != "continued from "+answer {
			t.Fatalf("reply %s got events %+v", answer, saved.Events)
		}
		saved.Close()
	}

}

func TestModelChangeKeepsPathAndSelectsRequestedProfile(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), ModelProfiles: map[string]json.RawMessage{
		"A": json.RawMessage(`{"budget":100}`), "B": json.RawMessage(`{"budget":200}`),
	}}
	request := openai.Request{Model: "A", Messages: []openai.Message{textMessage("user", "first")}}
	first := reopenRequest(t, opts, request)
	if string(first.Profile) != `{"budget":100}` {
		t.Fatalf("first profile = %s", first.Profile)
	}
	first.Record(Event{Kind: Repair, Repair: "earlier work"})
	reply := textMessage("assistant", "done")
	if err := first.RecordReply(reply); err != nil {
		t.Fatal(err)
	}
	first.Close()

	request.Model = "B"
	request.Messages = append(request.Messages, reply, textMessage("user", "next"))
	changed := reopenRequest(t, opts, request)
	if string(changed.Profile) != `{"budget":200}` || !reflect.DeepEqual(changed.Messages, request.Messages) {
		t.Fatalf("new profile %s, transcript %+v", changed.Profile, changed.Messages)
	}
	changed.Close()
	saved := reopenRequest(t, opts, request)
	if len(saved.Events) != 3 || saved.Events[1].Repair != "earlier work" {
		t.Fatalf("saved history = %+v", saved.Events)
	}
	change := saved.Events[2]
	if change.Kind != ModelChanged || change.PreviousModel != "A" || change.Model != "B" || change.Head != saved.head {
		t.Fatalf("change = %+v", change)
	}
	saved.Close()
	request.Messages = append(request.Messages, textMessage("user", "one more"))
	same := reopenRequest(t, opts, request)
	if !reflect.DeepEqual(same.Events, saved.Events) {
		t.Fatalf("repeated model choice added an event: %+v", same.Events)
	}
}

func TestDisabledStoreKeepsCurrentFactsProfileAndRepairCount(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), Disabled: true, ModelProfiles: map[string]json.RawMessage{"A": json.RawMessage(`{"budget":100}`)}, ResultFacts: lineFacts}
	request := openai.Request{Model: "A", Messages: []openai.Message{textMessage("user", "work"),
		{Role: "assistant", ToolCalls: []openai.ToolCall{readCall("call", `{}`)}}, toolResult("call", "visible")}}
	for range 2 {
		turn := reopenRequest(t, opts, request)
		if turn.Status != StoreOff || turn.RepairCount != 0 || string(turn.Profile) != `{"budget":100}` {
			t.Fatalf("disabled turn = %+v", turn)
		}
		if !reflect.DeepEqual(turn.Facts, []Fact{{1, 0, "visible", FromRequest}}) {
			t.Fatalf("incoming facts = %+v", turn.Facts)
		}
		turn.Record(Event{Kind: Repair})
		if turn.RepairCount != 1 {
			t.Fatalf("current repairs = %d", turn.RepairCount)
		}
		turn.Close()
	}
}
