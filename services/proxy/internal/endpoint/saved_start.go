package endpoint

import (
	"bytes"
	"context"
	"crypto/sha256"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"os"
	"path"
	"slices"
	"strconv"
	"time"
)

// A saved start is a file with the state of an engine slot after Part 1 of a prompt: the system text and the tool
// definitions. A new session with the same Part 1 restores the file, so its user does not wait until the engine evaluates
// Part 1 again (docs/reports/4.0/saved-start-repair.md). Each failure here leaves the request to the normal evaluation.
const (
	savedStartFiles = 2 // The largest number of files. The oldest one leaves first.
	// shortcut: the engine can use a file only when Part 1 is longer than the sliding window of the model. This is two times
	// the window of the measured model. For a model with a larger window, read the size of the window from the engine.
	minimumStartTokens = 2048
	savedStartName     = "atlas-start-%x.slot"
	probeName          = "atlas-probe.slot"
)

// checkpointMark starts the part of a slot file that holds the context checkpoints. A new session does not use them,
// and without them the file is smaller and the restore is faster.
var checkpointMark = []byte("SCKP\x01\x00\x00\x00")

// firstBody gives the body for the first engine call of a request, and prepares the engine slot for it.
func (h ChatCompletions) firstBody(ctx context.Context, id string, fields *chatFields, sent []byte) []byte {
	body := h.withCompiledPrompt(ctx, id, fields, sent)
	if !h.SavedStart || h.slots == nil || fields.passThrough {
		return body
	}
	partOne, ok := partOneOf(body, fields.slot)
	if !ok {
		return body
	}
	slotHasIt := h.slots.setPartOne(fields.slot, partOne)
	// A session that starts at the same time as another one does not wait for the files. It uses the normal evaluation.
	if fields.newSession && partOne != "" && !slotHasIt && h.slots.files.TryLock() {
		defer h.slots.files.Unlock()
		h.useSavedStart(ctx, id, fields.slot, []byte(partOne), body)
	}
	return body
}

// partOneOf gives a request for only Part 1 of the body, or "" when the body has no system text or no tools.
// It is not ok when the body does not use the slot, because the client named another one.
func partOneOf(body []byte, slot int) (partOne string, ok bool) {
	request, err := decodeChat(body)
	if err != nil || string(request.fields["id_slot"]) != strconv.Itoa(slot) {
		return "", false
	}
	if len(request.messages) == 0 || string(request.messages[0]["role"]) != `"system"` || request.fields["tools"] == nil {
		return "", true
	}
	fields := map[string]any{"messages": request.messages[:1], "add_generation_prompt": false}
	for _, name := range []string{"tools", "chat_template_kwargs", "reasoning_effort"} { // They can change the text of Part 1.
		if value, exists := request.fields[name]; exists {
			fields[name] = value
		}
	}
	return string(encodeJSON(fields)), true
}

// useSavedStart puts Part 1 into the slot from its file. With no file, it makes the file first.
func (h ChatCompletions) useSavedStart(ctx context.Context, id string, slot int, partOne, body []byte) {
	folder, err := os.OpenRoot(h.SavedStartFolder)
	if err != nil {
		return
	}
	defer func() { _ = folder.Close() }()
	tokens := h.startTokens(ctx, partOne, body)
	if tokens == nil {
		return
	}
	file, err := h.savedStartFile(ctx, tokens)
	if err != nil {
		return
	}

	if _, err := folder.Stat(file); err != nil {
		if !h.makeSavedStartFile(ctx, id, slot, folder, file, tokens) {
			return
		}
	}

	started := time.Now()
	if err := h.slotFile(ctx, slot, "restore", file, len(tokens)); err != nil {
		if ctx.Err() == nil {
			_ = folder.Remove(file)
			h.recordStage(id, "saved_start", started, "failed", err)
		}
		return
	}
	h.recordStage(id, "saved_start", started, "complete", nil)
}

// makeSavedStartFile makes a saved start file that does not exist. It gives false when the caller must not restore a file.
func (h ChatCompletions) makeSavedStartFile(ctx context.Context, id string, slot int, folder *os.Root, file string, tokens []int) bool {
	// shortcut: one failed save stops new files until the endpoint restarts, try again after a time when a short failure is seen in use
	if h.slots.saveFailed {
		return false
	}
	if !h.engineUses(ctx, slot, folder) {
		return false
	}
	started := time.Now()
	if err := h.makeSavedStart(ctx, slot, folder, file, tokens); err != nil {
		_ = folder.Remove(file)
		if ctx.Err() == nil {
			h.slots.saveFailed = true
			h.recordStage(id, "saved_start_file", started, "failed", err)
		}
		return false
	}
	h.recordStage(id, "saved_start_file", started, "complete", nil)
	return true
}

// startTokens gives the tokens of Part 1, or nil when the prompt of the body cannot start from a file with these tokens.
func (h ChatCompletions) startTokens(ctx context.Context, partOne, body []byte) []int {
	tokens, err := h.promptTokens(ctx, partOne)
	if err != nil || len(tokens) < minimumStartTokens {
		return nil
	}
	prompt, err := h.promptTokens(ctx, body)
	if err != nil || len(prompt) <= len(tokens) || !slices.Equal(prompt[:len(tokens)], tokens) {
		return nil
	}
	return tokens
}

// savedStartFile gives the name of the file for this Part 1, model and engine build.
func (h ChatCompletions) savedStartFile(ctx context.Context, tokens []int) (string, error) {
	var engine struct {
		Model string `json:"model_path"`
		Build string `json:"build_info"`
	}
	if err := h.engineGet(ctx, "/props", &engine); err != nil {
		return "", err
	}
	return fmt.Sprintf(savedStartName, sha256.Sum256(encodeJSON([]any{engine.Model, engine.Build, tokens}))), nil
}

// engineUses tells if the engine saves its slots in the folder. An engine outside Docker has another folder or none.
// It empties the slot and saves it, so the file of the check is small and holds no text of the user.
func (h ChatCompletions) engineUses(ctx context.Context, slot int, folder *os.Root) bool {
	if h.eraseSlot(ctx, slot) != nil || h.slotFile(ctx, slot, "save", probeName, 0) != nil {
		return false
	}
	return folder.Remove(probeName) == nil
}

// makeSavedStart evaluates Part 1 alone in the empty slot and saves it. It leaves the slot empty: the caller restores the file,
// so that each session with this Part 1 starts from the same state.
func (h ChatCompletions) makeSavedStart(ctx context.Context, slot int, folder *os.Root, file string, tokens []int) error {
	if err := removeOldFiles(folder); err != nil {
		return err
	}
	evaluation := encodeJSON(map[string]any{"prompt": tokens, "n_predict": 0, "id_slot": slot, "cache_prompt": true})
	if err := h.engineJSON(ctx, "/completion", evaluation, &struct{}{}); err != nil {
		return err
	}
	if err := h.slotFile(ctx, slot, "save", file, len(tokens)); err != nil {
		return err
	}
	if err := removeCheckpoints(folder, file); err != nil {
		return err
	}
	return h.eraseSlot(ctx, slot)
}

func (h ChatCompletions) eraseSlot(ctx context.Context, slot int) error {
	return h.engineJSON(ctx, fmt.Sprintf("/slots/%d?action=erase", slot), []byte("{}"), &struct{}{})
}

// slotFile saves the slot to the file or restores it. Another number of tokens than that of Part 1 is an error.
func (h ChatCompletions) slotFile(ctx context.Context, slot int, action, file string, tokens int) error {
	var reply struct {
		Saved    int `json:"n_saved"`
		Restored int `json:"n_restored"`
	}
	request := encodeJSON(map[string]string{"filename": file})
	if err := h.engineJSON(ctx, fmt.Sprintf("/slots/%d?action=%s", slot, action), request, &reply); err != nil {
		return err
	}
	if reply.Saved+reply.Restored != tokens { // The reply has only the number of its action.
		return errors.New("the slot file has another number of tokens than Part 1")
	}
	return nil
}

// removeOldFiles removes the oldest saved starts, so that one more fits in the limit.
func removeOldFiles(folder *os.Root) error {
	entries, err := fs.ReadDir(folder.FS(), ".")
	if err != nil {
		return err
	}
	var files []fs.FileInfo
	for _, entry := range entries {
		if ours, _ := path.Match("atlas-start-*.slot", entry.Name()); !ours {
			continue
		}
		file, err := entry.Info()
		if err != nil {
			return err
		}
		files = append(files, file)
	}
	slices.SortFunc(files, func(a, b fs.FileInfo) int { return a.ModTime().Compare(b.ModTime()) })
	for len(files) >= savedStartFiles {
		if err := folder.Remove(files[0].Name()); err != nil {
			return err
		}
		files = files[1:]
	}
	return nil
}

// removeCheckpoints cuts the file at the start of its context checkpoints. A file without them stays as it is.
func removeCheckpoints(folder *os.Root, name string) error {
	file, err := folder.OpenFile(name, os.O_RDWR, 0)
	if err != nil {
		return err
	}
	defer func() { _ = file.Close() }()
	block := make([]byte, 1<<20)
	for offset := int64(0); ; offset += int64(len(block) - len(checkpointMark) + 1) { // A mark can lie across two blocks.
		n, err := file.ReadAt(block, offset)
		if i := bytes.Index(block[:n], checkpointMark); i >= 0 {
			return file.Truncate(offset + int64(i))
		}
		if errors.Is(err, io.EOF) {
			return nil
		}
		if err != nil {
			return err
		}
	}
}
