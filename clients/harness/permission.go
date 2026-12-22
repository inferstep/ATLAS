package main

import (
	"encoding/json"
	"fmt"
	"sync"
)

// needsAnswer is the permission rule. It reports whether the user must answer before the tool runs.
// An unknown mode acts as the mode default.
func needsAnswer(mode, tool string, sessionTools map[string]bool) bool {
	switch {
	case tool == listFiles || tool == readFile:
		return false
	case mode == "yolo":
		return false
	case tool == deleteFile:
		return true // A permission for the session never covers a deletion.
	case sessionTools[tool]:
		return false
	default:
		return mode != "accept-edits"
	}
}

// answer is each input line after the task.
type answer struct {
	ToolCallID string `json:"tool_call_id"`
	Decision   string `json:"decision"` // "allow" permits the call. Each other value denies it.
	Scope      string `json:"scope"`    // "session" permits the tool for the rest of the task.
}

// answers gives the answer of the user to the one open permission request.
type answers struct {
	mu     sync.Mutex
	count  int
	openID string // The ID of the open request. It is empty when no request is open.
	reply  chan answer
}

// expect opens a permission request. Each request gets a new ID, because a model can use one ID for two calls.
func (a *answers) expect() (id string, reply <-chan answer) {
	a.mu.Lock()
	defer a.mu.Unlock()
	a.count++
	a.openID = fmt.Sprintf("permission-%d", a.count)
	a.reply = make(chan answer, 1)
	return a.openID, a.reply
}

// read passes each answer to the open request, until the input closes or an answer is not valid.
// It drops an answer that has a different ID.
func (a *answers) read(input *json.Decoder) {
	for {
		var next answer
		if input.Decode(&next) != nil {
			return
		}
		a.mu.Lock()
		if a.openID != "" && next.ToolCallID == a.openID {
			a.openID = ""
			a.reply <- next
		}
		a.mu.Unlock()
	}
}
