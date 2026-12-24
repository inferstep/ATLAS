// Command atlas-harness is the harness of the ATLAS editor extensions. It runs one task: it sends the
// requests to the endpoint, runs the file tools and asks the user for permission.
//
// It reads JSON lines from the standard input and writes JSON lines to the standard output.
// README.md describes each line. docs/adr/0029 gives the reasons for this form.
package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
)

// maxRequests is the largest number of requests that one task sends to the endpoint.
const maxRequests = 50

const systemPrompt = `You are a coding assistant in an editor. You work on the files of the user's workspace.
Use the tools to read and change files. Each path is relative to the workspace.
You cannot run commands. When the work is complete, tell the user in a few sentences what you did.`

// task is the first input line. The extension also sends fields that the program does not use.
type task struct {
	Message             string    `json:"message"`
	WorkingDir          string    `json:"working_dir"`
	Mode                string    `json:"mode"`
	SessionAllowedTools []string  `json:"session_allowed_tools"`
	History             []message `json:"history"`
}

// harness holds the state of the one task that the program runs.
type harness struct {
	endpoint endpoint
	output   *json.Encoder
	stop     context.CancelFunc
	answers  answers

	workspace    string // The absolute path of the workspace, with no symlink in it.
	root         *os.Root
	mode         string
	sessionTools map[string]bool // The tools that the user allowed for the session.
}

func main() {
	address := os.Getenv("ATLAS_PROXY_URL") //nolint:forbidigo // ADR 0029 gives the address in the environment.
	key := os.Getenv("ATLAS_API_KEY")       //nolint:forbidigo // ADR 0029 gives the key in the environment.
	run(os.Stdin, os.Stdout, address, key)
}

// run runs the task of the first input line. Its last output line is always one done event.
func run(input io.Reader, output io.Writer, address, key string) {
	ctx, stop := context.WithCancel(context.Background())
	defer stop()
	h := &harness{endpoint: endpoint{address: address, key: key}, output: json.NewEncoder(output), stop: stop}

	reason, err := h.start(ctx, json.NewDecoder(input))
	switch {
	case ctx.Err() != nil:
		h.done("stopped", "The input closed, or an answer line was not valid.")
	case err != nil:
		h.emit("error", map[string]any{"error": h.endpoint.withoutKey(err.Error())})
		h.done("failed", "")
	case reason != "":
		h.done("incomplete", reason)
	default:
		h.done("completed", "")
	}
}

// start reads the task, opens the workspace and runs the task.
// A reason tells why the task is incomplete.
func (h *harness) start(ctx context.Context, input *json.Decoder) (reason string, err error) {
	var t task
	if err := input.Decode(&t); err != nil {
		return "", fmt.Errorf("the first input line is not a task: %w", err)
	}
	if h.endpoint.address == "" {
		return "", errors.New("ATLAS_PROXY_URL is not set")
	}
	if h.endpoint.key == "" {
		return "", errors.New("ATLAS_API_KEY is not set")
	}
	if !filepath.IsAbs(t.WorkingDir) {
		return "", fmt.Errorf("working_dir is not an absolute path: %q", t.WorkingDir)
	}
	if h.workspace, err = filepath.EvalSymlinks(t.WorkingDir); err != nil {
		return "", fmt.Errorf("the workspace does not open: %w", err)
	}
	if h.root, err = os.OpenRoot(h.workspace); err != nil {
		return "", fmt.Errorf("the workspace does not open: %w", err)
	}
	defer func() { _ = h.root.Close() }() // Each file is closed before this.

	h.mode = t.Mode
	h.sessionTools = map[string]bool{}
	for _, tool := range t.SessionAllowedTools {
		h.sessionTools[tool] = true
	}
	go func() {
		h.answers.read(input)
		h.stop()
	}()

	messages := []message{{Role: "system", Content: systemPrompt}}
	messages = append(messages, t.History...)
	messages = append(messages, message{Role: "user", Content: t.Message})
	return h.converse(ctx, messages)
}

// converse sends the messages and runs the tool calls of each reply, until a reply has no tool call.
func (h *harness) converse(ctx context.Context, messages []message) (reason string, err error) {
	for turn := 1; turn <= maxRequests; turn++ {
		reply, err := h.endpoint.send(ctx, messages, h.emitDelta)
		if err != nil {
			return "", err
		}
		if reply.finishReason == "length" {
			return "The reply reached the token limit.", nil
		}
		if len(reply.ToolCalls) == 0 {
			return "", nil
		}
		var results []message
		for i := range reply.ToolCalls {
			call := &reply.ToolCalls[i]
			result := h.runCall(ctx, call, turn)
			if ctx.Err() != nil {
				return "", ctx.Err()
			}
			results = append(results, message{Role: "tool", ToolCallID: call.ID, Content: result})
		}
		messages = append(append(messages, reply.message), results...)
	}
	return fmt.Sprintf("The task reached the limit of %d requests.", maxRequests), nil
}

// runCall runs one tool call, with the permission of the user where the rule needs it.
// It returns the text that the model gets as the result.
func (h *harness) runCall(ctx context.Context, call *toolCall, turn int) string {
	name := call.Function.Name
	args, err := parseArguments(call.Function.Arguments)
	if err != nil {
		// The call goes back to the engine in the next request. An engine can refuse a call that is not valid JSON.
		call.Function.Arguments = "{}"
	}
	h.emit("tool_call", map[string]any{"name": name, "args": args, "turn": turn})

	if err == nil {
		err = checkCall(h.root, name, args)
	}
	if err == nil && needsAnswer(h.mode, name, h.sessionTools) {
		err = h.askUser(ctx, name, args)
	}
	if ctx.Err() != nil {
		return "" // The task stopped, so no tool runs any more.
	}
	var result toolResult
	if err == nil {
		result, err = runTool(h.root, name, args)
	}
	if err != nil {
		h.emit("tool_result", map[string]any{"tool": name, "success": false, "error": err.Error()})
		return "Error: " + err.Error()
	}
	// The model gets the exact text, because it could write a marker into the file.
	if content, isRead := result.data["content"].(string); isRead {
		result.data["content"] = h.endpoint.withoutKey(content)
	}
	h.emit("tool_result", map[string]any{"tool": name, "success": true, "data": result.data})
	return result.text
}

// askUser asks the user about one call and waits for the answer. It gives an error when the call must not run.
func (h *harness) askUser(ctx context.Context, name string, args arguments) error {
	id, reply := h.answers.expect()
	request := map[string]any{
		"tool_name":    name,
		"args":         args,
		"message":      fmt.Sprintf("Allow %s for %s?", name, args.Path),
		"tool_call_id": id,
	}
	if name == deleteFile {
		request["one_time_only"] = true
		request["canonical_path"] = filepath.Join(h.workspace, args.Path)
	}
	h.emit("permission_request", request)

	select {
	case <-ctx.Done():
		return ctx.Err()
	case answer := <-reply:
		if answer.Decision != "allow" {
			h.emit("permission_denied", map[string]any{"tool": name})
			return errors.New("the user denied this call")
		}
		if answer.Scope == "session" {
			h.sessionTools[name] = true
		}
		return nil
	}
}

// emitDelta writes one piece of a reply as an event.
func (h *harness) emitDelta(content, reasoning string) {
	if reasoning != "" {
		h.emit("reasoning_token", map[string]any{"text": reasoning})
	}
	if content != "" {
		h.emit("text", map[string]any{"content": content})
	}
}

// done writes the last event. The summary is empty, because the text events hold the full answer.
func (h *harness) done(status, reason string) {
	data := map[string]any{"summary": "", "status": status}
	if reason != "" {
		data["reason"] = reason
	}
	h.emit("done", data)
}

// emit writes one event line. When nothing reads the output any more, the task stops.
func (h *harness) emit(kind string, data map[string]any) {
	event := struct {
		Type string         `json:"type"`
		Data map[string]any `json:"data"`
	}{kind, data}
	if err := h.output.Encode(event); err != nil {
		h.stop()
	}
}
