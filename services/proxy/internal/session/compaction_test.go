package session

import (
	"encoding/json"
	"net/http"
	"os"
	"path/filepath"
	"reflect"
	"slices"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

// The OpenCode 2.2.7 shapes come from docs/reports/4.0/client-compaction.md.
var openCodeCompaction = CompactionRules{
	SummaryPrompts: []string{"You MUST summarize the conversation", "Update the existing checkpoint in the conversation above"},
	Checkpoint:     "<conversation-checkpoint>", SummaryStart: "<summary>", SummaryEnd: "</summary>",
	RecentStart: "<recent-context>", RecentEnd: "</recent-context>", UserEntry: "[User]: ",
	EntryMarkers: []string{"[User]: ", "[Assistant]: ", "[Assistant tool call]: ", "[Tool result]: ", "[Tool error]: ",
		"[Synthetic context]: ", "[Shell]: ", "[Skill activated: ", "[Attached "},
}

const (
	summaryPrompt = "You MUST summarize the conversation above into a summary."
	updatePrompt  = "Update the existing checkpoint in the conversation above into one consolidated summary."
)

func checkpointText(summary string) string {
	return "<conversation-checkpoint>\n<summary>\n" + summary + "\n</summary>\n</conversation-checkpoint>"
}

// An empty session ID sends no session header.
func openCodeKey(sessionID string, messages []openai.Message) Key {
	headers := http.Header{}
	if sessionID != "" {
		headers.Set(openCodeHeader, sessionID)
	}
	return Identify(openCodeHeader, headers, messages)
}

// openCodeRequest reopens the store and begins an agent turn.
func openCodeRequest(t *testing.T, opts Options, sessionID string, request openai.Request) *Turn {
	t.Helper()
	turn, err := NewStore(opts).BeginRequest(t.Context(), AgentTurn, openCodeKey(sessionID, request.Messages), request)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(turn.Close)
	return turn
}

func savedCompactions(t *testing.T, dataDir string) []Event {
	t.Helper()
	paths, err := filepath.Glob(filepath.Join(dataDir, "sessions", "*", "events"))
	if err != nil {
		t.Fatal(err)
	}
	var found []Event
	for _, path := range paths {
		for _, event := range readRecords[Event](t, path) {
			if event.Kind == Compacted {
				found = append(found, event)
			}
		}
	}
	return found
}

// recordFailedReply makes the reply write fail: the store refuses a log that other users can read.
func recordFailedReply(t *testing.T, turn *Turn, reply openai.Message) {
	t.Helper()
	messages := filepath.Join(turn.dir, "messages")
	if err := os.Chmod(messages, 0o640); err != nil {
		t.Fatal(err)
	}
	if err := turn.RecordReply(reply); err == nil {
		t.Fatal("the reply write did not fail")
	}
	if err := os.Chmod(messages, 0o600); err != nil {
		t.Fatal(err)
	}
}

// savedCorrections reads the texts of the correction events from the session files under dataDir.
func savedCorrections(t *testing.T, dataDir string) []string {
	t.Helper()
	paths, err := filepath.Glob(filepath.Join(dataDir, "sessions", "*", "events"))
	if err != nil {
		t.Fatal(err)
	}
	var texts []string
	for _, path := range paths {
		for _, event := range readRecords[Event](t, path) {
			if event.Kind == Correction {
				texts = append(texts, event.Text)
			}
		}
	}
	return texts
}

func pathFactTexts(events []Event) []string {
	var texts []string
	for _, event := range events {
		if event.Text != "" {
			texts = append(texts, event.Text)
		}
	}
	return texts
}

func TestVerifiedCompactionCarriesOnlyTheSummarizedBranch(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), Compaction: openCodeCompaction, ResultFacts: lineFacts}
	tools := []openai.Tool{{Type: "function", Function: openai.FunctionDefinition{Name: "read"}}}
	system := textMessage("system", "You are a coding agent.")
	call := openai.Message{Role: "assistant", ToolCalls: []openai.ToolCall{readCall("1", `{"path":"app"}`)}}
	shared := []openai.Message{system, textMessage("user", "Add a login page."), call, toolResult("1", "raw tool output")}

	first := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: shared[:2], Tools: tools})
	first.Record(Event{Kind: PinnedRequest, Text: "Add a login page."})
	recordReply(t, first, call)
	first.Close()

	// Two branches answer the same tool result with their own correction, ledger fact and repair.
	branch := func(correction, ledgerFact, answer string) []openai.Message {
		messages := append(slices.Clone(shared), textMessage("user", correction))
		turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: messages, Tools: tools})
		turn.Record(Event{Kind: Correction, Text: correction})
		turn.Record(Event{Kind: LedgerFact, Text: ledgerFact})
		turn.Record(Event{Kind: Repair, Repair: "malformed call"})
		recordReply(t, turn, textMessage("assistant", answer))
		turn.Close()
		return append(messages, textMessage("assistant", answer))
	}
	oauth := branch("Use OAuth, not email links.", "login.html exists", "The page uses OAuth.")
	summarizing := openCodeRequest(t, opts, "ses_1",
		openai.Request{Messages: append(slices.Clone(oauth), textMessage("user", summaryPrompt)), Tools: tools})
	recordReply(t, summarizing, textMessage("assistant", "The login page uses OAuth."))
	summarizing.Close()
	// The other branch is more recent than the summary.
	emailLinks := branch("Use email links.", "signup.html exists", "The page uses email links.")

	compacted := []openai.Message{system, textMessage("user", checkpointText("The login page uses OAuth."))}
	turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: compacted, Tools: tools})
	want := []PathFact{
		{PinnedRequest, "Add a login page.", FromBeforeCompaction},
		{Correction, "Use OAuth, not email links.", FromBeforeCompaction},
		{LedgerFact, "login.html exists", FromBeforeCompaction},
	}
	if !reflect.DeepEqual(turn.Carried, want) {
		t.Fatalf("carried = %+v, want %+v", turn.Carried, want)
	}
	if !reflect.DeepEqual(turn.Messages, compacted) || len(turn.Events) != 0 || turn.RepairCount != 0 {
		t.Fatalf("compacted turn = %+v", turn)
	}
	start := turn.head
	turn.Close()

	saved := savedCompactions(t, opts.DataDir)
	if len(saved) != 1 || saved[0].Head != start || !reflect.DeepEqual(saved[0].Carried, want) {
		t.Fatalf("saved transfers = %+v", saved)
	}

	// Each original branch keeps its own facts and carries nothing.
	again := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: append(oauth, textMessage("user", "Add a logout link."))})
	if again.Carried != nil || !slices.Equal(pathFactTexts(again.Events), []string{"Add a login page.", "Use OAuth, not email links.", "login.html exists"}) {
		t.Fatalf("OAuth branch: carried %+v, events %+v", again.Carried, again.Events)
	}
	again.Close()
	again = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: append(emailLinks, textMessage("user", "Add a logout link."))})
	if again.Carried != nil || !slices.Equal(pathFactTexts(again.Events), []string{"Add a login page.", "Use email links.", "signup.html exists"}) {
		t.Fatalf("email link branch: carried %+v, events %+v", again.Carried, again.Events)
	}
}

func TestSummaryCarriesOnlyTheFactsOfItsAttempt(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), Compaction: openCodeCompaction}
	system := textMessage("system", "You are a coding agent.")
	summaryRequest := []openai.Message{system, textMessage("user", "Add a login page."), textMessage("user", summaryPrompt)}
	// The client sends the summary request again after a reply. Each attempt records its own ledger fact.
	for _, attempt := range []struct{ fact, summary string }{{"login.html exists", "Login page added."}, {"login.css exists", "Login page styled."}} {
		turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: summaryRequest})
		turn.Record(Event{Kind: LedgerFact, Text: attempt.fact})
		recordReply(t, turn, textMessage("assistant", attempt.summary))
		turn.Close()
	}

	compacted := openCodeRequest(t, opts, "ses_1",
		openai.Request{Messages: []openai.Message{system, textMessage("user", checkpointText("Login page added."))}})
	want := []PathFact{{LedgerFact, "login.html exists", FromBeforeCompaction}}
	if !reflect.DeepEqual(compacted.Carried, want) {
		t.Fatalf("carried %+v, want %+v", compacted.Carried, want)
	}
}

func TestSummaryWithoutToolsCarriesOnlyItsOwnPath(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), Compaction: openCodeCompaction}
	system := textMessage("system", "You are a coding agent.")
	work := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: []openai.Message{system, textMessage("user", "Add a login page.")},
		Tools: []openai.Tool{{Type: "function", Function: openai.FunctionDefinition{Name: "read"}}}})
	work.Record(Event{Kind: PinnedRequest, Text: "Add a login page."})
	// The engine reported a context error, so the work request has no reply.
	work.Close()

	// The recovery request has no tools. It sends the conversation as text, then the summary prompt.
	recovery := []openai.Message{system, textMessage("user", "user: Add a login page."), textMessage("user", summaryPrompt)}
	summarizing := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: recovery})
	recordReply(t, summarizing, textMessage("assistant", "The user wants a login page."))
	summarizing.Close()

	compacted := openCodeRequest(t, opts, "ses_1",
		openai.Request{Messages: []openai.Message{system, textMessage("user", checkpointText("The user wants a login page."))}})
	// The summary is verified, but its path does not identify the work path.
	if compacted.Carried != nil || len(savedCompactions(t, opts.DataDir)) != 1 {
		t.Fatalf("carried %+v, transfers %+v", compacted.Carried, savedCompactions(t, opts.DataDir))
	}
}

func TestSameSummaryOnTwoPathsCarriesNothing(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), Compaction: openCodeCompaction}
	system := textMessage("system", "You are a coding agent.")
	for _, task := range []string{"Add a login page.", "Add a signup page."} {
		turn := openCodeRequest(t, opts, "ses_1",
			openai.Request{Messages: []openai.Message{system, textMessage("user", task), textMessage("user", summaryPrompt)}})
		turn.Record(Event{Kind: PinnedRequest, Text: task})
		recordReply(t, turn, textMessage("assistant", "Two pages."))
		turn.Close()
	}
	compacted := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: []openai.Message{system, textMessage("user", checkpointText("Two pages."))}})
	if compacted.Carried != nil || len(savedCompactions(t, opts.DataDir)) != 0 {
		t.Fatalf("an ambiguous summary carried %+v", compacted.Carried)
	}
}

func TestChangedStartWithoutVerifiedSummaryCarriesNothing(t *testing.T) {
	system := textMessage("system", "You are a coding agent.")
	work := []openai.Message{system, textMessage("user", "Add a login page."), textMessage("assistant", "The page is ready.")}
	const summary = "The login page uses OAuth."
	cases := []struct {
		name      string
		rules     CompactionRules
		exchange  string // How the summary request ended: "completed", "pending", "failed" or "none".
		sessionID string // The changed start has no session header when this is empty.
		start     string
	}{
		{"ordinary text", openCodeCompaction, "completed", "ses_1", "Start again with a signup page."},
		{"quoted checkpoint", openCodeCompaction, "completed", "ses_1", "Why do I see this?\n" + checkpointText(summary)},
		{"literal checkpoint prefix", openCodeCompaction, "completed", "ses_1", "<conversation-checkpoint> is in my log. What is it?"},
		{"checkpoint with no exchange", openCodeCompaction, "none", "ses_1", checkpointText(summary)},
		{"pending summary request", openCodeCompaction, "pending", "ses_1", checkpointText(summary)},
		{"failed summary reply", openCodeCompaction, "failed", "ses_1", checkpointText(summary)},
		{"mismatched summary", openCodeCompaction, "completed", "ses_1", checkpointText("The login page uses email links.")},
		{"prefix of the summary", openCodeCompaction, "completed", "ses_1", checkpointText("The login page")},
		{"missing profile match", CompactionRules{}, "completed", "ses_1", checkpointText(summary)},
		{"exchange of another session", openCodeCompaction, "completed", "ses_2", checkpointText(summary)},
		{"headerless unmatched fingerprint", openCodeCompaction, "completed", "", checkpointText(summary)},
	}
	falseCarries := 0
	for _, c := range cases {
		opts := Options{DataDir: t.TempDir(), Compaction: c.rules}
		turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: work[:2]})
		turn.Record(Event{Kind: PinnedRequest, Text: "Add a login page."})
		recordReply(t, turn, work[2])
		turn.Close()
		if c.exchange != "none" {
			summarizing := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: append(slices.Clone(work), textMessage("user", summaryPrompt))})
			switch c.exchange {
			case "completed":
				recordReply(t, summarizing, textMessage("assistant", summary))
			case "failed":
				recordFailedReply(t, summarizing, textMessage("assistant", summary))
			}
			summarizing.Close()
		}

		changedStart := []openai.Message{system, textMessage("user", c.start)}
		changed := openCodeRequest(t, opts, c.sessionID, openai.Request{Messages: changedStart})
		if changed.Carried != nil || len(savedCompactions(t, opts.DataDir)) != 0 {
			falseCarries++
			t.Errorf("%s: carried %+v", c.name, changed.Carried)
		}
		if !reflect.DeepEqual(changed.Messages, changedStart) || len(changed.Events) != 0 || changed.Retry != "" || changed.Status != "" {
			t.Errorf("%s: changed start = %+v", c.name, changed)
		}
		changed.Close()
	}
	if falseCarries != 0 {
		t.Errorf("false carries = %d of %d negative cases", falseCarries, len(cases))
	}
}

func TestRepeatedCheckpointAndSecondCompactionCarryEachFactOnce(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), Compaction: openCodeCompaction}
	system := textMessage("system", "You are a coding agent.")
	work := []openai.Message{system, textMessage("user", "Add a login page."), textMessage("assistant", "The page uses OAuth.")}
	turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: work[:2]})
	turn.Record(Event{Kind: PinnedRequest, Text: "Add a login page."})
	turn.Record(Event{Kind: Correction, Text: "Use OAuth."})
	recordReply(t, turn, work[2])
	turn.Close()
	turn = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: append(slices.Clone(work), textMessage("user", summaryPrompt))})
	recordReply(t, turn, textMessage("assistant", "Login page with OAuth."))
	turn.Close()

	carried := []PathFact{{PinnedRequest, "Add a login page.", FromBeforeCompaction}, {Correction, "Use OAuth.", FromBeforeCompaction}}
	compacted := []openai.Message{system, textMessage("user", checkpointText("Login page with OAuth."))}
	turn = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: compacted})
	if !reflect.DeepEqual(turn.Carried, carried) {
		t.Fatalf("first checkpoint carried %+v", turn.Carried)
	}
	turn.Close()
	turn = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: compacted})
	if turn.Retry != UnansweredRetry || !reflect.DeepEqual(turn.Carried, carried) {
		t.Fatalf("unanswered resend: retry %q, carried %+v", turn.Retry, turn.Carried)
	}
	recordReply(t, turn, textMessage("assistant", "I will add the button."))
	turn.Close()
	turn = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: compacted})
	if turn.Retry != AnsweredRetry || !reflect.DeepEqual(turn.Carried, carried) {
		t.Fatalf("answered resend: retry %q, carried %+v", turn.Retry, turn.Carried)
	}
	recordReply(t, turn, textMessage("assistant", "I added the button."))
	turn.Close()

	// The extension follows the reply of the second attempt.
	extended := append(slices.Clone(compacted), textMessage("assistant", "I added the button."), textMessage("user", "Add a logout link."))
	turn = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: extended})
	if turn.Retry != "" || !reflect.DeepEqual(turn.Carried, carried) || len(turn.Events) != 0 {
		t.Fatalf("extension: retry %q, carried %+v, events %+v", turn.Retry, turn.Carried, turn.Events)
	}
	turn.Record(Event{Kind: LedgerFact, Text: "logout.html exists"})
	turn.Record(Event{Kind: Correction, Text: "Use OAuth."})
	recordReply(t, turn, textMessage("assistant", "The logout link works."))
	turn.Close()
	if saved := savedCompactions(t, opts.DataDir); len(saved) != 1 {
		t.Fatalf("one compaction saved %d transfers", len(saved))
	}

	update := append(slices.Clone(extended), textMessage("assistant", "The logout link works."), textMessage("user", updatePrompt))
	turn = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: update})
	recordReply(t, turn, textMessage("assistant", "Login with OAuth and a logout link."))
	turn.Close()
	turn = openCodeRequest(t, opts, "ses_1",
		openai.Request{Messages: []openai.Message{system, textMessage("user", checkpointText("Login with OAuth and a logout link."))}})
	want := append(slices.Clone(carried), PathFact{LedgerFact, "logout.html exists", FromBeforeCompaction})
	if !reflect.DeepEqual(turn.Carried, want) {
		t.Fatalf("second compaction carried %+v, want %+v", turn.Carried, want)
	}
	turn.Close()
	if saved := savedCompactions(t, opts.DataDir); len(saved) != 2 || !reflect.DeepEqual(saved[1].Carried, want) {
		t.Fatalf("saved transfers = %+v", saved)
	}

	// The fact of the compacted path stays on that path.
	original := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: append(slices.Clone(work), textMessage("user", "Add a signup page."))})
	if original.Carried != nil || !slices.Equal(pathFactTexts(original.Events), []string{"Add a login page.", "Use OAuth."}) {
		t.Fatalf("original path: carried %+v, events %+v", original.Carried, original.Events)
	}
}

func TestRecordsFromBeforeSummaryEvidenceVerifyNothing(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), Compaction: openCodeCompaction}
	system := textMessage("system", "You are a coding agent.")
	dir := filepath.Join(opts.DataDir, "sessions", openCodeKey("ses_1", nil).String())
	if err := os.MkdirAll(dir, 0o700); err != nil {
		t.Fatal(err)
	}
	// Earlier records have no summary mark on their replies.
	var lines []byte
	parent := ""
	for _, message := range []openai.Message{system, textMessage("user", "Add a login page."),
		textMessage("user", summaryPrompt), textMessage("assistant", "Login page with OAuth.")} {
		content := contentHash(message)
		hash := digest([]string{parent, content}).String()
		row, err := json.Marshal(map[string]any{"hash": hash, "parent": parent, "content_hash": content, "message": message})
		if err != nil {
			t.Fatal(err)
		}
		lines = append(lines, append(row, '\n')...)
		parent = hash
	}
	if err := os.WriteFile(filepath.Join(dir, "messages"), lines, 0o600); err != nil {
		t.Fatal(err)
	}

	compacted := []openai.Message{system, textMessage("user", checkpointText("Login page with OAuth."))}
	for range 2 {
		turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: compacted})
		if turn.Carried != nil || turn.Status != "" {
			t.Fatalf("earlier records: carried %+v, status %q", turn.Carried, turn.Status)
		}
		turn.Close()
	}
	if saved := savedCompactions(t, opts.DataDir); len(saved) != 0 {
		t.Fatalf("earlier records saved transfers %+v", saved)
	}
}

func TestStorageOffKeepsTheTranscriptAndCurrentFacts(t *testing.T) {
	system := textMessage("system", "You are a coding agent.")
	work := []openai.Message{system, textMessage("user", "Add a login page."), textMessage("assistant", "The page uses OAuth.")}
	compacted := []openai.Message{system, textMessage("user", checkpointText("Login page with OAuth.")),
		{Role: "assistant", ToolCalls: []openai.ToolCall{readCall("1", `{}`)}}, toolResult("1", "visible")}
	conversation := func(opts Options) *Turn {
		turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: work[:2]})
		turn.Record(Event{Kind: PinnedRequest, Text: "Add a login page."})
		recordReply(t, turn, work[2])
		turn.Close()
		turn = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: append(slices.Clone(work), textMessage("user", summaryPrompt))})
		recordReply(t, turn, textMessage("assistant", "Login page with OAuth."))
		turn.Close()
		return openCodeRequest(t, opts, "ses_1", openai.Request{Messages: compacted})
	}
	unavailable := t.TempDir()
	if err := os.WriteFile(filepath.Join(unavailable, "sessions"), []byte("existing file"), 0o600); err != nil {
		t.Fatal(err)
	}
	currentFacts := []Fact{{2, 0, "visible", FromRequest}}

	for name, opts := range map[string]Options{
		"disabled":    {DataDir: t.TempDir(), Disabled: true, Compaction: openCodeCompaction, ResultFacts: lineFacts},
		"unavailable": {DataDir: unavailable, Compaction: openCodeCompaction, ResultFacts: lineFacts},
	} {
		turn := conversation(opts)
		if turn.Status != StoreOff || turn.Carried != nil || !reflect.DeepEqual(turn.Messages, compacted) || !reflect.DeepEqual(turn.Facts, currentFacts) {
			t.Errorf("%s storage: status %q, carried %+v, facts %+v", name, turn.Status, turn.Carried, turn.Facts)
		}
		turn.Close()
	}
	turn := conversation(Options{DataDir: t.TempDir(), Compaction: openCodeCompaction, ResultFacts: lineFacts})
	if turn.Status != "" || !reflect.DeepEqual(turn.Carried, []PathFact{{PinnedRequest, "Add a login page.", FromBeforeCompaction}}) ||
		!reflect.DeepEqual(turn.Messages, compacted) || !reflect.DeepEqual(turn.Facts, currentFacts) {
		t.Errorf("usable storage: status %q, carried %+v, facts %+v", turn.Status, turn.Carried, turn.Facts)
	}
}

func TestCheckpointPartGivesTheTypedMessageOncePerPath(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), Compaction: openCodeCompaction}
	system := textMessage("system", "You are a coding agent.")
	checkpoint := textMessage("user", "<conversation-checkpoint>\n<summary>\nLogin page with OAuth.\n</summary>\n"+
		"<recent-context>\n[User]: Add a logout link.\n</recent-context>\n</conversation-checkpoint>")
	call := openai.Message{Role: "assistant", ToolCalls: []openai.ToolCall{readCall("1", `{"path":"app"}`)}}

	turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: []openai.Message{system, checkpoint}})
	turn.RecordUserFacts()
	recordReply(t, turn, call)
	turn.Close()
	// The tool result continues the same path.
	turn = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: []openai.Message{system, checkpoint, call, toolResult("1", "app.go")}})
	turn.RecordUserFacts()
	turn.Close()

	if got := savedCorrections(t, opts.DataDir); !slices.Equal(got, []string{"Add a logout link."}) {
		t.Fatalf("corrections = %q, want the typed message once", got)
	}
}

func TestCheckpointPartGivesOnlyTheUserText(t *testing.T) {
	cases := []struct {
		name string
		part string
		want []string
	}{
		{"two paragraphs", "[User]: Add a logout link.\n\nPut it in the header.\n",
			[]string{"Add a logout link.\n\nPut it in the header."}},
		{"assistant, tool call and tool result after it",
			"[User]: Add a logout link.\n\n[Assistant]: I will read the header.\n[Assistant tool call]: read header.go\n[Tool result]: package app\n",
			[]string{"Add a logout link."}},
		{"skill line before it and attachment after it",
			"[Skill activated: review]\n\n[User]: Add a logout link.\n\n[Attached notes.md]\n",
			[]string{"Add a logout link."}},
	}
	system := textMessage("system", "You are a coding agent.")
	for _, c := range cases {
		opts := Options{DataDir: t.TempDir(), Compaction: openCodeCompaction}
		checkpoint := textMessage("user", "<conversation-checkpoint>\n<summary>\nLogin page with OAuth.\n</summary>\n"+
			"<recent-context>\n"+c.part+"</recent-context>\n</conversation-checkpoint>")

		turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: []openai.Message{system, checkpoint}})
		turn.RecordUserFacts()
		turn.Close()

		if got := savedCorrections(t, opts.DataDir); !slices.Equal(got, c.want) {
			t.Errorf("%s: corrections = %q, want %q", c.name, got, c.want)
		}
	}
}

func TestCheckpointPartGivesNoEntryWrittenByTheClient(t *testing.T) {
	rules := openCodeCompaction
	rules.ClientRows = []string{"The working directory has been changed to "}
	opts := Options{DataDir: t.TempDir(), Compaction: rules}
	system := textMessage("system", "You are a coding agent.")
	checkpoint := textMessage("user", "<conversation-checkpoint>\n<summary>\nLogin page with OAuth.\n</summary>\n"+
		"<recent-context>\n[User]: The working directory has been changed to /srv/app.\n\n[User]: Add a logout link.\n</recent-context>\n</conversation-checkpoint>")

	turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: []openai.Message{system, checkpoint}})
	turn.RecordUserFacts()
	turn.Close()

	if got := savedCorrections(t, opts.DataDir); !slices.Equal(got, []string{"Add a logout link."}) {
		t.Fatalf("corrections = %q, want exactly %q", got, []string{"Add a logout link."})
	}
}

func TestCheckpointPartTextThatWasCarriedGivesNoNewEvent(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), Compaction: openCodeCompaction}
	system := textMessage("system", "You are a coding agent.")
	work := []openai.Message{system, textMessage("user", "Add a login page."), textMessage("assistant", "The page is ready."),
		textMessage("user", "Add a logout link.")}
	turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: work})
	turn.RecordUserFacts()
	turn.Close()
	turn = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: append(slices.Clone(work), textMessage("user", summaryPrompt))})
	recordReply(t, turn, textMessage("assistant", "Login page with OAuth."))
	turn.Close()
	checkpoint := textMessage("user", "<conversation-checkpoint>\n<summary>\nLogin page with OAuth.\n</summary>\n"+
		"<recent-context>\n[User]: Add a logout link.\n</recent-context>\n</conversation-checkpoint>")

	turn = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: []openai.Message{system, checkpoint}})
	turn.RecordUserFacts()
	turn.Close()

	want := []PathFact{{PinnedRequest, "Add a login page.", FromBeforeCompaction}, {Correction, "Add a logout link.", FromBeforeCompaction}}
	if !reflect.DeepEqual(turn.Carried, want) || len(turn.Events) != 0 {
		t.Fatalf("carried %+v, events %+v", turn.Carried, turn.Events)
	}
	if got := savedCorrections(t, opts.DataDir); !slices.Equal(got, []string{"Add a logout link."}) {
		t.Fatalf("corrections = %q, want only the one of the old path", got)
	}
}

func TestSecondCompactionCarriesTheTypedMessageOfTheFirstCheckpoint(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), Compaction: openCodeCompaction}
	system := textMessage("system", "You are a coding agent.")
	work := []openai.Message{system, textMessage("user", "Add a login page."), textMessage("assistant", "The page is ready.")}
	turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: work[:2]})
	turn.RecordUserFacts()
	recordReply(t, turn, work[2])
	turn.Close()
	turn = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: append(slices.Clone(work), textMessage("user", summaryPrompt))})
	recordReply(t, turn, textMessage("assistant", "Login page with OAuth."))
	turn.Close()
	// The first checkpoint holds the message that the user typed when the client compacted.
	first := []openai.Message{system, textMessage("user", "<conversation-checkpoint>\n<summary>\nLogin page with OAuth.\n</summary>\n"+
		"<recent-context>\n[User]: Add a logout link.\n</recent-context>\n</conversation-checkpoint>")}
	turn = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: first})
	turn.RecordUserFacts()
	recordReply(t, turn, textMessage("assistant", "The logout link works."))
	turn.Close()
	update := append(slices.Clone(first), textMessage("assistant", "The logout link works."), textMessage("user", updatePrompt))
	turn = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: update})
	turn.RecordUserFacts()
	recordReply(t, turn, textMessage("assistant", "Login with OAuth and a logout link."))
	turn.Close()

	turn = openCodeRequest(t, opts, "ses_1",
		openai.Request{Messages: []openai.Message{system, textMessage("user", checkpointText("Login with OAuth and a logout link."))}})
	turn.RecordUserFacts()
	turn.Close()

	want := []PathFact{{PinnedRequest, "Add a login page.", FromBeforeCompaction}, {Correction, "Add a logout link.", FromBeforeCompaction}}
	if !reflect.DeepEqual(turn.Carried, want) {
		t.Fatalf("second compaction carried %+v, want %+v", turn.Carried, want)
	}
	if saved := savedCompactions(t, opts.DataDir); len(saved) != 2 || !reflect.DeepEqual(saved[1].Carried, want) {
		t.Fatalf("saved transfers = %+v", saved)
	}
}

func TestEmptyRecentStartGivesNoFactFromTheCheckpointPart(t *testing.T) {
	rules := openCodeCompaction
	rules.RecentStart = ""
	opts := Options{DataDir: t.TempDir(), Compaction: rules}
	system := textMessage("system", "You are a coding agent.")
	checkpoint := textMessage("user", "<conversation-checkpoint>\n<summary>\nLogin page with OAuth.\n</summary>\n"+
		"<recent-context>\n[User]: Add a logout link.\n</recent-context>\n</conversation-checkpoint>")
	call := openai.Message{Role: "assistant", ToolCalls: []openai.ToolCall{readCall("1", `{"path":"app"}`)}}

	turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: []openai.Message{system, checkpoint}})
	turn.RecordUserFacts()
	recordReply(t, turn, call)
	turn.Close()
	turn = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: []openai.Message{system, checkpoint, call, toolResult("1", "app.go")}})
	turn.RecordUserFacts()
	turn.Close()

	if got := savedCorrections(t, opts.DataDir); len(got) != 0 {
		t.Fatalf("corrections = %q, want none", got)
	}
}

// After a context error, OpenCode sends its summary request with no tools and with the conversation as one user row.
func TestConversationRowCarriesTheSavedUserMessages(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), Compaction: openCodeCompaction}
	system := textMessage("system", "You are a coding agent.")
	const task = "Add a login page.\n\nPut the form in the header."
	call := openai.Message{Role: "assistant", ToolCalls: []openai.ToolCall{readCall("1", `{"path":"app"}`)}}
	work := []openai.Message{system, textMessage("user", task), call, toolResult("1", "header.go"),
		textMessage("user", "Use OAuth, not email links.")}
	turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: work})
	turn.RecordUserFacts()
	turn.Close()

	conversation := textMessage("user", "[User]: "+task+"\n\n[Assistant tool call]: read {\"path\":\"app\"}\n\n"+
		"[Tool result]: header.go\n\n[User]: Use OAuth, not email links.")
	turn = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: []openai.Message{system, conversation, textMessage("user", summaryPrompt)}})
	turn.RecordUserFacts()
	recordReply(t, turn, textMessage("assistant", "Login page with OAuth."))
	turn.Close()

	turn = openCodeRequest(t, opts, "ses_1",
		openai.Request{Messages: []openai.Message{system, textMessage("user", checkpointText("Login page with OAuth."))}})
	want := []PathFact{{PinnedRequest, task, FromBeforeCompaction}, {Correction, "Use OAuth, not email links.", FromBeforeCompaction}}
	if !reflect.DeepEqual(turn.Carried, want) {
		t.Fatalf("carried %+v, want %+v", turn.Carried, want)
	}
}

func TestConversationRowCarriesNoOtherUserEntry(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), Compaction: openCodeCompaction}
	opts.Compaction.ClientRows = []string{"Your last response hit the output token limit"}
	system := textMessage("system", "You are a coding agent.")
	notice := "Your last response hit the output token limit. Continue."
	shared := []openai.Message{system, textMessage("user", "Add a login page."), textMessage("assistant", "I will add")}
	// The last user row of each branch is a client notice, or a correction that only this branch holds.
	for _, last := range []string{notice, "Use email links."} {
		turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: append(slices.Clone(shared), textMessage("user", last))})
		turn.RecordUserFacts()
		turn.Close()
	}
	if got := savedCorrections(t, opts.DataDir); !slices.Equal(got, []string{"Use email links."}) {
		t.Fatalf("saved corrections = %q, want only the one of the other branch", got)
	}

	conversation := textMessage("user", "[User]: Add a login page.\n\n[Assistant tool call]: read {\"path\":\"app\"}\n\n"+
		"[Tool result]: header.go\n\n[User]: "+notice+"\n\n[User]: The store never saved this text.")
	turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: []openai.Message{system, conversation, textMessage("user", summaryPrompt)}})
	turn.RecordUserFacts()
	recordReply(t, turn, textMessage("assistant", "Login page."))
	turn.Close()

	turn = openCodeRequest(t, opts, "ses_1",
		openai.Request{Messages: []openai.Message{system, textMessage("user", checkpointText("Login page."))}})
	want := []PathFact{{PinnedRequest, "Add a login page.", FromBeforeCompaction}}
	if !reflect.DeepEqual(turn.Carried, want) {
		t.Fatalf("carried %+v, want %+v", turn.Carried, want)
	}
}

func TestSecondCompactionWithAConversationRowCarriesEarlierAndNewMessages(t *testing.T) {
	opts := Options{DataDir: t.TempDir(), Compaction: openCodeCompaction}
	system := textMessage("system", "You are a coding agent.")
	turn := openCodeRequest(t, opts, "ses_1", openai.Request{Messages: []openai.Message{system, textMessage("user", "Add a login page.")}})
	turn.RecordUserFacts()
	turn.Close()
	conversation := textMessage("user", "[User]: Add a login page.\n\n[Assistant tool call]: read {\"path\":\"app\"}\n\n[Tool result]: header.go")
	turn = openCodeRequest(t, opts, "ses_1", openai.Request{Messages: []openai.Message{system, conversation, textMessage("user", summaryPrompt)}})
	turn.RecordUserFacts()
	recordReply(t, turn, textMessage("assistant", "Login page."))
	turn.Close()

	checkpoint := textMessage("user", checkpointText("Login page."))
	turn = openCodeRequest(t, opts, "ses_1",
		openai.Request{Messages: []openai.Message{system, checkpoint, textMessage("assistant", "The page is ready."), textMessage("user", "Add a logout link.")}})
	turn.RecordUserFacts()
	turn.Close()
	conversation = textMessage("user", "[Assistant]: The page is ready.\n\n[User]: Add a logout link.\n\n"+
		"[Assistant tool call]: read {\"path\":\"app\"}\n\n[Tool result]: header.go")
	turn = openCodeRequest(t, opts, "ses_1",
		openai.Request{Messages: []openai.Message{system, checkpoint, conversation, textMessage("user", updatePrompt)}})
	turn.RecordUserFacts()
	recordReply(t, turn, textMessage("assistant", "Login page and logout link."))
	turn.Close()

	turn = openCodeRequest(t, opts, "ses_1",
		openai.Request{Messages: []openai.Message{system, textMessage("user", checkpointText("Login page and logout link."))}})
	want := []PathFact{{PinnedRequest, "Add a login page.", FromBeforeCompaction}, {Correction, "Add a logout link.", FromBeforeCompaction}}
	if !reflect.DeepEqual(turn.Carried, want) {
		t.Fatalf("second compaction carried %+v, want %+v", turn.Carried, want)
	}
}
