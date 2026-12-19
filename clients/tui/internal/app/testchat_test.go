// Tests for /chat: the test chat of `atlas chat --json` and its saved turn of `atlas record`.
// Each test puts a small fake `atlas` program on PATH (putFakeAtlas of record_test.go).
// The fake has no other program on PATH, so it uses only the commands of sh.

package app

import (
	"fmt"
	"strings"
	"testing"
	"time"
)

// assertInOrder fails the test when view does not hold each of want, in this order.
func assertInOrder(t *testing.T, view string, want []string) {
	t.Helper()
	rest := view
	for _, line := range want {
		at := strings.Index(rest, line)
		if at < 0 {
			t.Fatalf("the view has no line %q after the lines before it:\n%s", line, view)
		}
		rest = rest[at+len(line):]
	}
}

func TestChatShowsTheReplyAndItsSavedTurn(t *testing.T) {
	putFakeAtlas(t, `case "$*" in
"chat --json")
  [ "$ATLAS_PROXY_URL" = "http://localhost:8090" ] || { echo "wrong ATLAS_PROXY_URL: $ATLAS_PROXY_URL" >&2; exit 2; }
  IFS= read -r message
  [ "$message" = "Which color?" ] || { echo "atlas chat: wrong input: $message" >&2; exit 2; }
  printf '%s' '{"reply": "The color is violet.", "turn_id": "req-1", "messages": [
   {"role": "user", "content": "Which color?"},
   {"role": "assistant", "content": null, "tool_calls": [{"id": "call-1", "type": "function",
    "function": {"name": "read_file", "arguments": "{\"path\": \"notes.txt\"}"}}]},
   {"role": "tool", "tool_call_id": "call-1", "content": "{\"error\": \"Could not complete the file operation.\"}"},
   {"role": "assistant", "content": "The color is violet."}]}' ;;
"record --json --turn=req-1")
  printf '%s' '[{"format_version": 1, "turn_id": "req-1", "task_id": "task-1", "level": 0,
   "span": {"started_at": 100, "ended_at": 101.5}, "summary": {"outcome": "successful"},
   "events": [{"type": "stage_end", "stage": "engine", "payload": {"record_type": "stage", "outcome": "complete",
    "span": {"started_at": 100, "ended_at": 100.25}}}]}]' ;;
*) echo "atlas: wrong arguments: $*" >&2; exit 2 ;;
esac`)

	view := typeCommand(t, "/chat   Which color?  ")

	assertInOrder(t, view, []string{
		"/chat: the message went to the endpoint.",
		"Message: Which color?",
		`Tool call: read_file {"path": "notes.txt"}`,
		`Tool result: {"error": "Could not complete the file operation."}`,
		"Reply: The color is violet.",
		"Turn req-1 (task-1, level 0): successful, 1.500 s",
		"stage           engine        complete, 250 ms",
	})
}

func TestChatCutsALongToolLine(t *testing.T) {
	long := strings.Repeat("a", 300)
	putFakeAtlas(t, `case "$1" in
chat) printf '%s' '{"reply": "Done.", "turn_id": null, "messages": [
   {"role": "assistant", "tool_calls": [{"function": {"name": "write_file", "arguments": "`+long+`"}}]}]}' ;;
*) echo "atlas record ran." >&2; exit 1 ;;
esac`)

	// The notes pane wraps a long line, so this test reads the text of the note.
	text := runChat("Write it.", "http://localhost:8090")

	if !strings.Contains(text, "Tool call: write_file "+strings.Repeat("a", 177)+"…\n") {
		t.Errorf("the note does not have the tool call cut at 200 characters:\n%s", text)
	}
}

func TestChatFindsTheSavedTurnAtTheSecondTry(t *testing.T) {
	tried := t.TempDir() + "/tried"
	putFakeAtlas(t, fmt.Sprintf(`case "$1" in
chat) printf '%%s' '{"reply": "Violet.", "turn_id": "req-2", "messages": []}' ;;
record)
  [ -e %[1]q ] || { : > %[1]q; echo "atlas record: There is no saved turn req-2." >&2; exit 1; }
  printf '%%s' '[{"format_version": 1, "turn_id": "req-2", "task_id": "task-2", "level": 1,
   "span": {"started_at": 1, "ended_at": 2}, "summary": {"outcome": "successful"}, "events": []}]' ;;
esac`, tried))

	view := typeCommand(t, "/chat Which color?")

	assertInOrder(t, view, []string{"Reply: Violet.", "Turn req-2 (task-2, level 1): successful, 1.000 s"})
	if strings.Contains(view, "There is no saved turn") {
		t.Errorf("the view shows the error of the first try:\n%s", view)
	}
}

func TestChatShowsTheLastErrorWhenTheTurnIsNeverSaved(t *testing.T) {
	putFakeAtlas(t, `case "$1" in
chat) printf '%s' '{"reply": "Violet.", "turn_id": "req-3", "messages": []}' ;;
record) echo "atlas record: There is no saved turn req-3." >&2; exit 1 ;;
esac`)
	savedTurnWait = time.Second
	t.Cleanup(func() { savedTurnWait = 10 * time.Second })

	view := typeCommand(t, "/chat Which color?")

	assertInOrder(t, view, []string{
		"Reply: Violet.",
		"/chat: turn req-3 is not saved after 1 s. atlas record: There is no saved turn req-3.",
	})
}

func TestChatWithoutATurnIDRunsNoAtlasRecord(t *testing.T) {
	putFakeAtlas(t, `case "$1" in
chat) printf '%s' '{"reply": "Violet.", "turn_id": null, "messages": []}' ;;
*) echo "atlas record ran." >&2; exit 1 ;;
esac`)

	view := typeCommand(t, "/chat Which color?")

	assertInOrder(t, view, []string{"Reply: Violet.", "/chat: the endpoint gave no turn ID, so the saved turn cannot be shown."})
	if strings.Contains(view, "atlas record ran.") {
		t.Errorf("the view shows the output of atlas record:\n%s", view)
	}
}

func TestChatShowsTheErrorLineOfAFailedAtlasChat(t *testing.T) {
	putFakeAtlas(t, `case "$1" in
chat) echo "Sending the message." >&2; echo "atlas chat: The endpoint rejected the client key." >&2; exit 1 ;;
*) echo "atlas record ran." >&2; exit 1 ;;
esac`)

	view := typeCommand(t, "/chat Which color?")

	if !strings.Contains(view, "atlas chat: The endpoint rejected the client key.") {
		t.Errorf("the view has no error line:\n%s", view)
	}
	for _, unwanted := range []string{"Sending the message.", "atlas record ran.", "Reply:"} {
		if strings.Contains(view, unwanted) {
			t.Errorf("the view shows %q:\n%s", unwanted, view)
		}
	}
}

func TestChatShowsALineForOutputThatIsNotTheJSONOfAtlasChat(t *testing.T) {
	putFakeAtlas(t, `echo "The color is violet."`)

	view := typeCommand(t, "/chat Which color?")

	if !strings.Contains(view, "/chat: the output of atlas chat is not the JSON of atlas chat --json.") {
		t.Errorf("the view has no line for the output:\n%s", view)
	}
}

func TestChatWithoutAtlasOnPathTellsTheUserToInstallIt(t *testing.T) {
	t.Setenv("PATH", t.TempDir())

	view := typeCommand(t, "/chat Which color?")

	if !strings.Contains(view, "/chat needs the atlas command on PATH. Install ATLAS") {
		t.Errorf("the view has no install line:\n%s", view)
	}
}

func TestChatStopsAtTheTimeLimit(t *testing.T) {
	putFakeAtlas(t, `exec /bin/sleep 30`)
	chatTimeLimit = 200 * time.Millisecond
	t.Cleanup(func() { chatTimeLimit = 10 * time.Minute })

	started := time.Now()
	view := typeCommand(t, "/chat Which color?")

	if elapsed := time.Since(started); elapsed > 5*time.Second {
		t.Errorf("/chat took %s", elapsed)
	}
	if !strings.Contains(view, "/chat: atlas chat gave no answer in 0.2 s.") {
		t.Errorf("the view has no time limit line:\n%s", view)
	}
}

func TestChatWithoutAMessageShowsTheUsageAndStartsNothing(t *testing.T) {
	m := newTUIModel("http://localhost:8090")

	cmd, quit := m.handleSlash("/chat")

	if cmd != nil || quit {
		t.Errorf("/chat without a message started a command (%v) or quit (%v)", cmd != nil, quit)
	}
	if len(m.notes) != 1 || m.notes[0] != "usage: /chat MESSAGE" {
		t.Errorf("notes = %q, want the usage line only", m.notes)
	}
}

func TestChatShowsNoRawEscapeOfTheReply(t *testing.T) {
	putFakeAtlas(t, `printf '%s' '{"reply": "Violet\u001b]0;pwned\u0007.", "turn_id": null, "messages": []}'`)

	view := typeCommand(t, "/chat Which color?")

	if strings.Contains(view, "\x1b]0;pwned") {
		t.Errorf("the view holds the raw escape sequence of the reply:\n%q", view)
	}
	if !strings.Contains(view, "Reply: Violet\uFFFD]0;pwned\uFFFD.") {
		t.Errorf("the view does not show the reply with visible marks:\n%s", view)
	}
}
