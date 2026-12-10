package gates

import (
	"bytes"
	"fmt"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

// LoopGate checks one candidate. Each tool argument stream has its own history.
type LoopGate struct {
	Enabled   bool
	answer    loopText
	arguments map[int]*loopText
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

// CheckReply checks a complete candidate. Stream producers use CheckDelta as each
// fragment arrives, followed by CheckCalls when the proposals are complete.
func (g *LoopGate) CheckReply(task []Execution, reply openai.AssistantReply) *Failure {
	if !g.Enabled {
		return nil
	}
	if failure := g.CheckDelta(openai.Delta{Content: reply.Content}); failure != nil {
		return failure
	}
	for i, call := range reply.ToolCalls {
		argument := openai.ToolCallDelta{Index: i, Function: &openai.FunctionDelta{Arguments: call.Function.Arguments}}
		if failure := g.CheckDelta(openai.Delta{ToolCalls: []openai.ToolCallDelta{argument}}); failure != nil {
			return failure
		}
	}
	return g.CheckCalls(task, reply.ToolCalls)
}

const (
	shortWindow = 128
	longWindow  = 4096
	longStride  = 256
)

type loopText struct {
	tail []byte
}

// Check at fixed byte offsets so engine chunk boundaries do not affect the decision.
func (t *loopText) feed(fragment string) bool {
	for len(fragment) > 0 {
		n := min(32-len(t.tail)%32, len(fragment))
		t.tail = append(t.tail, fragment[:n]...)
		fragment = fragment[n:]
		end := len(t.tail)
		if end >= shortWindow && end%32 == 0 && periodic(t.tail[end-shortWindow:]) {
			return true
		}
		if end == longWindow {
			if repeatedBlocks(t.tail) {
				return true
			}
			t.tail = t.tail[:copy(t.tail, t.tail[longStride:])]
		}
	}
	return false
}

func periodic(tail []byte) bool {
	var shape [shortWindow]byte
	copy(shape[:], tail)
	for i, ch := range shape {
		if ch >= '0' && ch <= '9' {
			shape[i] = '0'
		}
	}
	for period := 1; period <= len(shape)/3; period++ {
		if bytes.Equal(shape[period:], shape[:len(shape)-period]) {
			return true
		}
	}
	return false
}

// Require a third occurrence. An edit can legitimately copy old text into its replacement.
func repeatedBlocks(window []byte) bool {
	const block = 16
	const probe = 1024
	matches := 0
	for i := len(window) - probe; i < len(window); i += block {
		part := window[i : i+block]
		first := bytes.Index(window[:i], part)
		if first >= 0 && bytes.Contains(window[first+block:i], part) {
			matches++
		}
	}
	return 3*matches >= 2*(probe/block)
}
