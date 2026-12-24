package endpoint

import (
	"cmp"
	"encoding/json"
	"os"
	"path"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

// scopeZeroCounts are the counts that docs/reports/4.0/session-scope.md adds to zeroCounts. Each one must be 0.
var scopeZeroCounts = []string{
	"packets that only the off position sends", "changed bodies with no card and no rule", "cards in a wrong place",
	"card facts that the messages do not show", "open failures with a later run",
	"session rules that are not in an earlier message", "earlier tasks with no card and no reason",
}

const (
	cardTitle    = "The work for that message, as the messages of the session show it:\n"
	leftOutTitle = "The card of the work for that message is left out for its size.\n"
)

// readerCard is a card that a reader can compare with the messages of its task.
type readerCard struct {
	Run     string
	Order   int
	Request int
	Task    int // The number of the typed message in the request.
	Card    string
}

// TestSessionScopeReplay is the replay of docs/reports/4.0/session-scope.md. It has the settings of TestCompiledPromptReplay.
// It also writes each different card of each run to the private file with the ending ".cards" beside the findings.
func TestSessionScopeReplay(t *testing.T) {
	replay := replayRuns(t, &promptReplay{sessionScope: true}, sendPromptRun)

	slices.SortFunc(replay.cards, func(a, b readerCard) int {
		return cmp.Or(cmp.Compare(a.Order, b.Order), cmp.Compare(a.Request, b.Request), cmp.Compare(a.Task, b.Task))
	})
	var lines []byte
	for _, card := range replay.cards {
		lines = append(append(lines, encodeJSON(card)...), '\n')
	}
	if err := os.WriteFile(os.Getenv("ATLAS_COMPILED_PROMPT_REPLAY_FINDINGS")+".cards", lines, 0o600); err != nil {
		t.Error(err)
	}
	if replay.counts["packets with a card"] < 100 {
		t.Errorf("%d packets have a card, want 100 or more", replay.counts["packets with a card"])
	}
	replay.report(t, append(scopeZeroCounts, zeroCounts...))
}

var (
	copiesInLog = regexp.MustCompile(`stage=compiled_prompt .* copies=(\d+) `)
	quotedText  = regexp.MustCompile(`"(?:[^"\\]|\\.)*"`)
)

// checkScope compares the new parts of a packet with the client messages. It does not use the ledger or the compiler.
// The packet has the messages before the index from.
func (r *promptRun) checkScope(client []openai.Message, from int, carried []string, packet string, sameBody bool, call int) {
	var typed []int
	for i, message := range client {
		if typedRow(message) {
			typed = append(typed, i)
		}
	}
	earlier := slices.Clone(carried)
	for i, start := range typed {
		if start < from && i < len(typed)-1 {
			earlier = append(earlier, textOf(client[start].Content))
		}
	}
	if len(typed) == 0 && len(earlier) > 0 {
		earlier = earlier[:len(earlier)-1] // The newest carried message is the current request.
	}

	rest := packet
	for range carried {
		rest = r.skipMessage(rest)
	}
	found := r.checkCards(client, typed, from, rest, call)
	if strings.Count(packet, "\n"+cardTitle) != found["cards"] {
		r.fault("cards in a wrong place")
	}
	found["session rules"] = r.checkRules(earlier, packet)
	if !sameBody && found["cards"]+found["cards left out for the size"]+found["session rules"] == 0 {
		r.fault("changed bodies with no card and no rule")
	}
	if call == 0 {
		found["carried messages, which have no card"] = len(carried)
		r.countScope(found)
	}
}

// checkCards finds the card after each earlier typed message. The rest is the packet from the first typed message on.
// It gives the counts of the packet.
func (r *promptRun) checkCards(client []openai.Message, typed []int, from int, rest string, call int) map[string]int {
	found := map[string]int{}
	for i, start := range typed {
		if start >= from || i == len(typed)-1 { // The kept part, or the current request.
			break
		}
		rest = r.skipMessage(rest)
		switch {
		case strings.HasPrefix(rest, "\n"+cardTitle):
			found["cards"]++
			r.checkCard(client, start, typed[i+1], i+1, strings.TrimPrefix(rest, "\n"+cardTitle), call, found)
		case strings.HasPrefix(rest, "\n"+leftOutTitle):
			found["cards left out for the size"]++
		case strings.Contains(r.on.log.String(), "scope_left_out=true"):
			found["earlier tasks with no card, because the new parts did not fit"]++
		default:
			r.fault("earlier tasks with no card and no reason")
		}
	}
	return found
}

// skipMessage gives the text after the next user message of the packet.
func (r *promptRun) skipMessage(packet string) string {
	_, after, found := strings.Cut(packet, "\nThe user wrote:\n")
	_, rest, closed := cutBlock(after)
	if !found || !closed {
		r.fault("user messages missing or changed")
	}
	return rest
}

// cutBlock reads the text between the fence at the start and the next equal fence.
func cutBlock(text string) (inside, rest string, ok bool) {
	fence, after, found := strings.Cut(text, "\n")
	if !found || len(fence) < 3 || strings.Trim(fence, "`") != "" {
		return "", text, false
	}
	return strings.Cut(after, "\n"+fence+"\n")
}

// countScope adds the counts of the client request. A private repair call has its own packet, and it does not count.
func (r *promptRun) countScope(found map[string]int) {
	for name, number := range found {
		r.add(name, number)
	}
	if found["cards"] > 0 {
		r.add("packets with a card", 1)
		if !r.hadCard {
			r.hadCard = true
			r.add("runs with a card", 1)
		}
	}
	if found["session rules"] > 0 {
		r.add("packets with a session rule", 1)
	}
	if strings.Contains(r.on.log.String(), "scope_left_out=true") {
		r.add("packets sent without the new parts", 1)
	}
	off, on := copiesInLog.FindStringSubmatch(r.off.log.String()), copiesInLog.FindStringSubmatch(r.on.log.String())
	copiesOff, _ := strconv.Atoi(off[1])
	copiesOn, _ := strconv.Atoi(on[1])
	if copiesOn < copiesOff {
		r.add("packets with fewer file copies", 1)
		r.add("file copies lost", copiesOff-copiesOn)
	}
}

// checkRules expects each sentence word for word in an earlier message. It gives the number of the sentences.
func (r *promptRun) checkRules(earlier []string, packet string) int {
	_, rest, found := strings.Cut(packet, "and a newer message can change it.\n\n")
	if !found {
		return 0
	}
	rules := 0
	for {
		sentence, after, ok := cutBlock(rest)
		if !ok {
			return rules
		}
		rules, rest = rules+1, after
		if !slices.ContainsFunc(earlier, func(text string) bool { return strings.Contains(text, sentence) }) {
			r.fault("session rules that are not in an earlier message")
		}
	}
}

// clientCall is one tool call of the client messages with its result.
type clientCall struct{ tool, path, command, result string }

func clientCalls(messages []openai.Message) []clientCall {
	var calls []clientCall
	for i, message := range messages {
		for _, toolCall := range message.ToolCalls {
			var arguments struct{ Path, Command string }
			_ = json.Unmarshal([]byte(toolCall.Function.Arguments), &arguments) // Broken arguments give no path and no command.
			one := clientCall{tool: toolCall.Function.Name, path: arguments.Path, command: arguments.Command}
			for _, later := range messages[i:] {
				if later.Role == "tool" && later.ToolCallID == toolCall.ID {
					one.result = textOf(later.Content)
					break
				}
			}
			calls = append(calls, one)
		}
	}
	return calls
}

// checkCard compares the rows of one card with the messages of its task, which are between the indexes start and end.
func (r *promptRun) checkCard(client []openai.Message, start, end, task int, rest string, call int, found map[string]int) {
	inTask, later := clientCalls(client[start:end]), clientCalls(client[end:])
	card := ""
	for {
		row, after, _ := strings.Cut(rest, "\n")
		card, rest = card+row+"\n", after
		inside, afterBlock, hasBlock := cutBlock(rest)
		if hasBlock {
			card, rest = card+strings.TrimSuffix(rest, afterBlock), afterBlock
		}
		shown := false
		switch {
		case strings.HasPrefix(row, "- Files that a tool wrote or edited: "):
			shown = pathsInCalls(row, inTask, "write", "edit")
		case strings.HasPrefix(row, "- Files that a tool only read: "):
			shown = pathsInCalls(row, inTask, "read")
		case strings.HasPrefix(row, "- Command "):
			shown = commandInCalls(row, inTask)
		case strings.HasPrefix(row, "- Older commands that are left out: "):
			shown = true
		case strings.HasPrefix(row, "- The newest result of the command "):
			shown = r.checkFailure(row, inside, inTask, later)
		case strings.HasPrefix(row, "- End: "):
			shown = checkEnd(row, inside, client[start:end], found)
		}
		if !shown {
			r.fault("card facts that the messages do not show")
		}
		if !shown || strings.HasPrefix(row, "- End: ") {
			break
		}
	}
	if call == 0 && !r.seenCards[card] {
		r.seenCards[card] = true
		r.mu.Lock()
		defer r.mu.Unlock()
		r.cards = append(r.cards, readerCard{r.name, r.order, r.number, task, card})
	}
}

// pathsInCalls expects a call of one of the tools, with no error, for each path of the row.
func pathsInCalls(row string, calls []clientCall, tools ...string) bool {
	for _, quoted := range quotedText.FindAllString(row, -1) {
		name, _ := strconv.Unquote(quoted)
		if !slices.ContainsFunc(calls, func(c clientCall) bool {
			return slices.Contains(tools, c.tool) && c.path != "" && path.Clean(c.path) == name && !strings.HasPrefix(c.result, `{"error"`)
		}) {
			return false
		}
	}
	return true
}

// sameCommand compares a command with the text in a row, which has only the first 200 characters of the first line.
func sameCommand(row, command string) bool {
	name, _ := strconv.Unquote(quotedText.FindString(row))
	if strings.Contains(row, `" (cut)`) {
		return strings.HasPrefix(command, name)
	}
	return command == name
}

// commandInCalls expects the exit line of the row in the result of the newest call. Two cut commands can have the same
// text in their rows, so then each call can be the one of the row.
func commandInCalls(row string, calls []clientCall) bool {
	return slices.ContainsFunc(calls, func(c clientCall) bool {
		newest := c
		for _, other := range calls {
			if other.command == c.command {
				newest = other
			}
		}
		_, exit, _ := strings.Cut(row[len("- Command ")+len(quotedText.FindString(row)):], ": ")
		exit = strings.TrimSuffix(exit, ", and a file changed after this run")
		noExit := exit == "the client shows no exit line" && !strings.HasPrefix(lastLine(newest.result), "Exit code: ")
		return c.command != "" && sameCommand(row, c.command) && (noExit || lastLine(newest.result) == exit)
	})
}

func lastLine(text string) string {
	lines := strings.Split(strings.TrimSpace(text), "\n")
	return lines[len(lines)-1]
}

// checkFailure expects the error text at the end of a result in the task, and no later run of that command.
func (r *promptRun) checkFailure(row, text string, inTask, later []clientCall) bool {
	inResult := false
	for i, c := range inTask {
		if c.command == "" || !sameCommand(row, c.command) || !strings.HasSuffix(c.result, text) {
			continue
		}
		inResult = true
		sameText := func(other clientCall) bool { return other.command == c.command }
		if !slices.ContainsFunc(inTask[i+1:], sameText) && !slices.ContainsFunc(later, sameText) {
			return true
		}
	}
	if inResult {
		r.fault("open failures with a later run")
	}
	return inResult
}

// checkEnd compares the last row with the last message of the model in the task.
func checkEnd(row, reply string, task []openai.Message, found map[string]int) bool {
	last := ""
	for _, message := range task {
		if message.Role == "assistant" {
			last = textOf(message.Content)
			if len(message.ToolCalls) > 0 {
				last = ""
			}
		}
	}
	switch {
	case row == "- End: no final reply":
		found["cards with no final reply"]++
		return strings.TrimSpace(last) == ""
	case strings.HasSuffix(row, " (cut):"):
		found["cut final replies"]++
		return reply == string([]rune(last)[:min(1600, len([]rune(last)))])
	}
	return last != "" && reply == last
}
