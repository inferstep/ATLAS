package gates

import (
	"bytes"
	"fmt"
	"strconv"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

// LoopGate checks one candidate. Each tool argument stream has its own history.
type LoopGate struct {
	Enabled   bool
	Reasoning bool // The check of the reasoning text. It does not depend on Enabled.
	answer    loopText
	arguments map[int]*loopText
	reasoning reasoningText
}

// ReasoningLoop is the reason of the failure that CheckReasoning returns.
const ReasoningLoop = "reasoning text repeats"

// CheckReasoning returns the reason to stop the engine after one fragment of reasoning text.
func (g *LoopGate) CheckReasoning(fragment string) *Failure {
	if g.Reasoning && g.reasoning.feed(fragment) {
		return &Failure{Check: "loop", Reason: ReasoningLoop}
	}
	return nil
}

// CheckDelta returns the reason to stop the engine and request a repair.
func (g *LoopGate) CheckDelta(delta openai.Delta) *Failure {
	if !g.Enabled {
		return nil
	}
	if delta.Content != nil && g.answer.feed(*delta.Content) {
		return &Failure{Check: "loop", Reason: "answer text repeats"}
	}
	for _, call := range delta.ToolCalls {
		if call.Function == nil || call.Function.Arguments == "" {
			continue
		}
		if g.arguments == nil {
			g.arguments = make(map[int]*loopText)
		}
		history := g.arguments[call.Index]
		if history == nil {
			history = new(loopText)
			g.arguments[call.Index] = history
		}
		if history.feed(call.Function.Arguments) {
			return &Failure{Call: call.Index + 1, Check: "loop", Reason: fmt.Sprintf("arguments repeat in tool call %d", call.Index+1)}
		}
	}
	return nil
}

// CheckReply checks the text of a complete candidate. A stream reader calls CheckDelta
// for each fragment instead. Both readers call CheckCalls when the proposals are complete.
func (g *LoopGate) CheckReply(reply openai.AssistantReply) *Failure {
	if failure := g.CheckDelta(openai.Delta{Content: reply.Content}); failure != nil {
		return failure
	}
	for i, call := range reply.ToolCalls {
		argument := openai.ToolCallDelta{Index: i, Function: &openai.FunctionDelta{Arguments: call.Function.Arguments}}
		if failure := g.CheckDelta(openai.Delta{ToolCalls: []openai.ToolCallDelta{argument}}); failure != nil {
			return failure
		}
	}
	return nil
}

// Check at fixed byte offsets so engine chunk boundaries do not affect the decision.
const checkStep = 32

// A separator line or a few equal fixture lines must finish.
// So the repeated text must fill 256 bytes with copies of a unit of at most 64 bytes.
const (
	repeatWindow = 256
	repeatUnit   = 64
)

// A counting loop changes only its digits. Number lists and tables shorter than 512 bytes must finish,
// and so must rows longer than 16 bytes.
const (
	counterWindow = 512
	counterUnit   = 16
)

// A loop can repeat a long unit, such as a block of branches, so two copies of one unit must fill the long window.
const (
	longWindow = 2048
	longUnit   = longWindow / 2
)

// A loop can repeat a block of several lines, so three copies of one unit of at least 128 bytes stop the text.
// A run of equal lines must finish, so the copies must not also be copies of a shorter unit.
const (
	blockCopies  = 3
	blockMinUnit = 128
)

type loopText struct {
	tail []byte
}

func (t *loopText) feed(fragment string) bool {
	for len(fragment) > 0 {
		n := min(checkStep-len(t.tail)%checkStep, len(fragment))
		t.tail = append(t.tail, fragment[:n]...)
		fragment = fragment[n:]
		if len(t.tail)%checkStep != 0 {
			continue
		}
		if repeatsText(t.tail) || repeatsCounter(t.tail) || repeatsLongText(t.tail) || repeatsBlock(t.tail) {
			return true
		}
		if len(t.tail) == longWindow {
			t.tail = t.tail[:copy(t.tail, t.tail[checkStep:])]
		}
	}
	return false
}

func repeatsText(tail []byte) bool {
	return len(tail) >= repeatWindow && periodic(tail[len(tail)-repeatWindow:], repeatUnit)
}

func repeatsLongText(tail []byte) bool {
	return len(tail) >= longWindow && periodic(tail[len(tail)-longWindow:], longUnit)
}

func repeatsBlock(tail []byte) bool {
	for unit := blockMinUnit; unit <= len(tail)/blockCopies; unit++ {
		copies := tail[len(tail)-blockCopies*unit:]
		if bytes.Equal(copies[unit:], copies[:len(copies)-unit]) && !periodic(copies, blockMinUnit-1) {
			return true
		}
	}
	return false
}

func repeatsCounter(tail []byte) bool {
	if len(tail) < counterWindow {
		return false
	}
	window := tail[len(tail)-counterWindow:]
	shape := bytes.Clone(window)
	for i, ch := range shape {
		if isDigit(ch) {
			shape[i] = '0'
		}
	}
	numbers, ok := numbersByStart(window)
	if !ok {
		return false
	}
	for unit := 1; unit <= counterUnit; unit++ {
		if bytes.Equal(shape[unit:], shape[:len(shape)-unit]) && constantStep(numbers, unit) {
			return true
		}
	}
	return false
}

// A counting loop increments its numbers, and data does not.
// One long number has no three copies to compare, so it is not a counting loop.
func constantStep(numbers []int64, unit int) bool {
	compared := false
	for i := 0; i+2*unit < len(numbers); i++ {
		first, second, third := numbers[i], numbers[i+unit], numbers[i+2*unit]
		if first < 0 || second < 0 || third < 0 {
			continue
		}
		if third-second != second-first {
			return false
		}
		compared = true
	}
	return compared
}

// numbersByStart gives the value of each number at its start offset, and -1 at other offsets.
// A number is a maximal run of digits that touches neither end of the window.
// It reports false when a number does not fit in int64.
func numbersByStart(window []byte) ([]int64, bool) {
	numbers := make([]int64, len(window))
	for i := range numbers {
		numbers[i] = -1
	}
	for start := 1; start < len(window); start++ {
		if !isDigit(window[start]) || isDigit(window[start-1]) {
			continue
		}
		end := start
		for end < len(window) && isDigit(window[end]) {
			end++
		}
		if end == len(window) {
			break
		}
		value, err := strconv.ParseInt(string(window[start:end]), 10, 64)
		if err != nil {
			return nil, false
		}
		numbers[start] = value
	}
	return numbers, true
}

func isDigit(ch byte) bool {
	return '0' <= ch && ch <= '9'
}

// periodic reports whether the text consists of copies of one unit of at most maxUnit bytes.
func periodic(text []byte, maxUnit int) bool {
	for unit := 1; unit <= maxUnit; unit++ {
		if bytes.Equal(text[unit:], text[:len(text)-unit]) {
			return true
		}
	}
	return false
}
