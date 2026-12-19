// /chat: the test chat. The terminal interface sends one message with the
// installed `atlas chat --json` to the endpoint whose events it shows, and then
// shows the saved turn of that chat with `atlas record`. It holds no tool and no
// reader of the saved format: the core does that work.

package app

import (
	"encoding/json"
	"fmt"
	"strings"
	"time"

	tea "github.com/charmbracelet/bubbletea"
	"github.com/itigges22/atlas-tui/internal/termtext"
)

// chatTimeLimit is how long /chat waits for `atlas chat`. A test makes it shorter.
var chatTimeLimit = 10 * time.Minute

// savedTurnWait is how long /chat tries to find the saved turn: the endpoint
// saves the turn after it sends the reply. `atlas doctor --live` waits as long.
// A test makes it shorter.
var savedTurnWait = 10 * time.Second

// savedTurnRetry is the time between two tries of `atlas record`.
const savedTurnRetry = 500 * time.Millisecond

// toolLineLimit is the number of characters of a tool call or a tool result line.
const toolLineLimit = 200

// chatMsg is the text of /chat for the notes pane.
type chatMsg string

// chatOutput is the part of the output of `atlas chat --json` that the view shows.
type chatOutput struct {
	Reply    *string `json:"reply"`
	TurnID   *string `json:"turn_id"`
	Messages []struct {
		Role      string `json:"role"`
		Content   string `json:"content"`
		ToolCalls []struct {
			Function struct {
				Name      string `json:"name"`
				Arguments string `json:"arguments"`
			} `json:"function"`
		} `json:"tool_calls"`
	} `json:"messages"`
}

// slashChat sends the text after "/chat" to the test chat in the background (/chat MESSAGE).
func (m *tuiModel) slashChat(input string) tea.Cmd {
	message := strings.TrimSpace(strings.TrimPrefix(input, "/chat"))
	if message == "" {
		m.note("usage: /chat MESSAGE")
		return nil
	}
	m.note("/chat: the message went to the endpoint. The reply and the saved turn come here.")
	proxyURL := m.proxyURL
	return func() tea.Msg { return chatMsg(runChat(message, proxyURL)) }
}

// runChat runs `atlas chat --json` with message against the endpoint at
// proxyURL and returns the lines of the chat and of its saved turn.
func runChat(message, proxyURL string) string {
	out, problem := runAtlas("/chat", []string{"chat", "--json"}, message,
		[]string{"ATLAS_PROXY_URL=" + proxyURL}, chatTimeLimit)
	if problem != "" {
		return problem
	}
	var chat chatOutput
	if err := json.Unmarshal(out, &chat); err != nil || chat.Reply == nil {
		return "/chat: the output of atlas chat is not the JSON of atlas chat --json."
	}
	lines := []string{"Message: " + message}
	for _, sent := range chat.Messages {
		for _, call := range sent.ToolCalls {
			line := fmt.Sprintf("Tool call: %s %s", call.Function.Name, call.Function.Arguments)
			lines = append(lines, termtext.Truncate(line, toolLineLimit))
		}
		if sent.Role == "tool" {
			lines = append(lines, termtext.Truncate("Tool result: "+sent.Content, toolLineLimit))
		}
	}
	lines = append(lines, "Reply: "+*chat.Reply)
	if chat.TurnID == nil {
		lines = append(lines, "/chat: the endpoint gave no turn ID, so the saved turn cannot be shown.")
	} else {
		lines = append(lines, savedTurnText(*chat.TurnID))
	}
	return strings.Join(lines, "\n")
}

// savedTurnText runs `atlas record` for the turn until it finds the turn, for at
// most savedTurnWait, and returns the lines of /record for it.
func savedTurnText(turnID string) string {
	deadline := time.Now().Add(savedTurnWait)
	for {
		// The form with "=" keeps a turn ID that starts with "-" from being read as an option.
		out, problem := runAtlas("/chat", []string{"record", "--json", "--turn=" + turnID}, "", nil, recordTimeLimit)
		if problem == "" {
			return recordText(out)
		}
		if !time.Now().Before(deadline) {
			return fmt.Sprintf("/chat: turn %s is not saved after %g s. %s", turnID, savedTurnWait.Seconds(), problem)
		}
		time.Sleep(savedTurnRetry)
	}
}
