package session

import (
	"bytes"
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"slices"
	"testing"
	"time"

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

func recordEvents(turn *Turn, attempt int, events ...Event) []Event {
	for i := range events {
		events[i].At = time.Unix(int64(i), 0).UTC()
		turn.Record(events[i])
		events[i].Head = turn.head
		events[i].Attempt = attempt
	}
	return events
}

func recordReply(t *testing.T, turn *Turn, reply openai.Message) {
	t.Helper()
	if err := turn.RecordReply(reply); err != nil {
		t.Fatal(err)
	}
}

func checkReopenedPath(t *testing.T, opts Options, messages []openai.Message, want []Event) {
	t.Helper()
	before, err := json.Marshal(messages)
	if err != nil {
		t.Fatal(err)
	}
	turn := reopenRequest(t, opts, openai.Request{Messages: messages})
	defer turn.Close()
	after, err := json.Marshal(turn.Messages)
	if err != nil || !bytes.Equal(after, before) {
		t.Errorf("reopened transcript = %s, want %s (error %v)", after, before, err)
	}
	if !reflect.DeepEqual(turn.Events, want) {
		t.Errorf("reopened events = %+v, want %+v", turn.Events, want)
	}
}

func TestToolCallSelectsEventsOfDeliveredReply(t *testing.T) {
	call := openai.Message{Role: "assistant", ToolCalls: []openai.ToolCall{readCall("call", "{}")}}
	withText := call
	withText.Content = json.RawMessage(`"reading file"`)
	for _, tc := range []struct {
		name      string
		delivered openai.Message
		edited    bool
	}{
		{"client removed text", withText, true},
		{"only call delivered", call, false},
	} {
		t.Run(tc.name, func(t *testing.T) {
			opts := Options{DataDir: t.TempDir()}
			request := openai.Request{Messages: []openai.Message{textMessage("user", "start")}}
			prefix := reopenRequest(t, opts, request)
			common := recordEvents(prefix, 0, Event{Kind: Repair, Repair: "common repair"})
			prefix.Close()

			request.Messages = append(request.Messages, textMessage("user", "read file"))
			turn := reopenRequest(t, opts, request)
			eventsFile := filepath.Join(turn.dir, "events")
			generated := recordEvents(turn, 0,
				Event{Kind: ModelSelected, Model: "reader"},
				Event{Kind: Repair, Repair: "missing path"},
				Event{Kind: TurnFinished, Usage: &openai.Usage{PromptTokens: 12, CompletionTokens: 3, TotalTokens: 15}},
			)
			recordReply(t, turn, tc.delivered)
			turn.Close()

			all := slices.Concat(common, generated)
			want := all
			if tc.edited {
				want = common
			}
			checkReopenedPath(t, opts, append(request.Messages, call), want)
			checkReopenedPath(t, opts, append(request.Messages, tc.delivered), all)
			if got := readRecords[Event](t, eventsFile); !reflect.DeepEqual(got, all) {
				t.Fatalf("events on disk = %+v, want %+v", got, all)
			}
		})
	}
}

func TestIdenticalRetryKeepsEachAttemptsEvents(t *testing.T) {
	opts := Options{DataDir: t.TempDir()}
	request := openai.Request{Messages: []openai.Message{textMessage("user", "start")}}
	prefix := reopenRequest(t, opts, request)
	common := recordEvents(prefix, 0, Event{Kind: Repair, Repair: "common repair"})
	prefix.Close()

	request.Messages = append(request.Messages, textMessage("user", "work"))
	reply := openai.Message{Role: "assistant", ToolCalls: []openai.ToolCall{readCall("call", "{}")}}
	bare := append(slices.Clone(request.Messages), reply)
	continuation := append(slices.Clone(bare), toolResult("call", "original contents"), textMessage("user", "continue"))
	first := reopenRequest(t, opts, request)
	dir := first.dir
	original := recordEvents(first, 0,
		Event{Kind: ModelSelected, Model: "first model"},
		Event{Kind: Repair, Repair: "first repair"},
		Event{Kind: TurnFinished, Usage: &openai.Usage{PromptTokens: 8, CompletionTokens: 2, TotalTokens: 10}},
	)
	recordReply(t, first, reply)
	first.Close()
	next := reopenRequest(t, opts, openai.Request{Messages: continuation})
	continued := recordEvents(next, 0, Event{Kind: TurnStarted, Turn: 2})
	next.Close()

	// The first attempt uses the log format that omits the attempt fields.
	messageFile := filepath.Join(dir, "messages")
	prior, err := os.ReadFile(messageFile)
	if err != nil || bytes.Contains(prior, []byte(`"reply_attempt"`)) {
		t.Fatalf("expected earlier messages without attempt fields: %s, %v", prior, err)
	}
	retry := reopenRequest(t, opts, request)
	newer := recordEvents(retry, 1,
		Event{Kind: ModelSelected, Model: "second model"},
		Event{Kind: Repair, Repair: "second repair"},
		Event{Kind: TurnFinished, Usage: &openai.Usage{PromptTokens: 9, CompletionTokens: 3, TotalTokens: 12}},
	)
	for range 2 {
		recordReply(t, retry, reply)
	}
	retry.Close()
	rows := readRecords[messageRecord](t, messageFile)
	if len(rows) != 6 {
		t.Fatalf("stored %d messages, want 6 including two occurrences of the reply", len(rows))
	}
	old, latest := rows[2], rows[5]
	if old.Parent != rows[1].Hash || latest.Parent != old.Parent || latest.Hash == old.Hash ||
		old.ReplyAttempt != 0 || latest.ReplyAttempt != 1 || !reflect.DeepEqual(old.Message, latest.Message) {
		t.Fatalf("expected distinct occurrences under one request, got %+v and %+v", old, latest)
	}

	other := textMessage("assistant", "different")
	sibling := reopenRequest(t, opts, request)
	different := recordEvents(sibling, 2, Event{Kind: Repair, Repair: "sibling repair"})
	recordReply(t, sibling, other)
	sibling.Close()
	unfinished := reopenRequest(t, opts, request)
	unassigned := recordEvents(unfinished, 3, Event{Kind: Repair, Repair: "unfinished repair"})
	unfinished.Close()

	checkReopenedPath(t, opts, bare, slices.Concat(common, newer))
	checkReopenedPath(t, opts, append(slices.Clone(bare), toolResult("call", "original contents and more")), slices.Concat(common, newer))
	checkReopenedPath(t, opts, continuation[:len(continuation)-1], slices.Concat(common, original))
	checkReopenedPath(t, opts, continuation, slices.Concat(common, original, continued))
	checkReopenedPath(t, opts, append(request.Messages, other), slices.Concat(common, different))
	all := slices.Concat(common, original, continued, newer, different, unassigned)
	if got := readRecords[Event](t, filepath.Join(dir, "events")); !reflect.DeepEqual(got, all) {
		t.Errorf("events on disk = %+v, want %+v", got, all)
	}
	after, err := os.ReadFile(messageFile)
	if err != nil || !bytes.HasPrefix(after, prior) {
		t.Errorf("earlier message records changed: %s, %v", after, err)
	}
}

func TestIdenticalTextRepliesFollowSavedContinuation(t *testing.T) {
	opts := Options{DataDir: t.TempDir()}
	request := openai.Request{Messages: []openai.Message{textMessage("user", "start")}}
	reply := textMessage("assistant", "done")
	bare := append(slices.Clone(request.Messages), reply)
	continuation := append(slices.Clone(bare), textMessage("user", "next"))

	first := reopenRequest(t, opts, request)
	original := recordEvents(first, 0, Event{Kind: Repair, Repair: "first repair"})
	recordReply(t, first, reply)
	first.Close()

	next := reopenRequest(t, opts, openai.Request{Messages: continuation})
	continued := recordEvents(next, 0, Event{Kind: Repair, Repair: "next repair"})
	next.Close()

	retry := reopenRequest(t, opts, request)
	newer := recordEvents(retry, 1, Event{Kind: Repair, Repair: "retry repair"})
	recordReply(t, retry, reply)
	retry.Close()

	checkReopenedPath(t, opts, bare, newer)
	checkReopenedPath(t, opts, continuation, slices.Concat(original, continued))
	checkReopenedPath(t, opts, append(slices.Clone(bare), textMessage("user", "other")), newer)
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

// A plan belongs to the messages of a request. An answered retry and each continuation have it, and a fork before it does not.
func TestAPlanStaysOnThePathOfItsRequest(t *testing.T) {
	opts := Options{DataDir: t.TempDir()}
	start := []openai.Message{textMessage("user", "start")}
	planned := append(slices.Clone(start), textMessage("assistant", "ready"), textMessage("user", "work"))
	fork := append(slices.Clone(start), textMessage("assistant", "ready"), textMessage("user", "other work"))
	first := reopenRequest(t, opts, openai.Request{Messages: planned})
	plan := recordEvents(first, 0, Event{Kind: Plan, Text: "> Read the file", Task: 2, Request: 7}, Event{Kind: Repair, Repair: "first repair"})[:1]
	recordReply(t, first, textMessage("assistant", "one"))
	first.Close()
	retry := reopenRequest(t, opts, openai.Request{Messages: planned})
	retryEvents := slices.Clone(retry.Events)
	recordReply(t, retry, textMessage("assistant", "two"))
	retry.Close()

	if !reflect.DeepEqual(retryEvents, plan) {
		t.Errorf("the retry has the events %+v, want %+v", retryEvents, plan)
	}
	checkReopenedPath(t, opts, append(slices.Clone(planned), textMessage("assistant", "two"), textMessage("user", "next")), plan)
	checkReopenedPath(t, opts, start, nil)
	checkReopenedPath(t, opts, fork, nil)
}
