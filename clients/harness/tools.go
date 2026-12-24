package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"unicode/utf8"
)

const (
	listFiles  = "list_files"
	readFile   = "read_file"
	writeFile  = "write_file"
	editFile   = "edit_file"
	deleteFile = "delete_file"
)

const (
	// maxReadBytes is the part of a file that read_file gives to the model.
	maxReadBytes = 64 << 10
	// maxListEntries is the number of entries that list_files gives to the model.
	maxListEntries = 500
	// maxBeforeBytes is the largest old file whose text goes into the result of a write or an edit.
	maxBeforeBytes = 1 << 20
)

// toolDefinitions is the "tools" field of each request.
const toolDefinitions = `[
{"type": "function", "function": {
  "name": "list_files",
  "description": "List the entries of one folder. A folder name ends with a slash.",
  "parameters": {"type": "object", "properties": {
    "path": {"type": "string", "description": "The folder, relative to the workspace. The default is the workspace."}}}}},
{"type": "function", "function": {
  "name": "read_file",
  "description": "Read a text file.",
  "parameters": {"type": "object", "required": ["path"], "properties": {
    "path": {"type": "string", "description": "The file, relative to the workspace."}}}}},
{"type": "function", "function": {
  "name": "write_file",
  "description": "Write a complete file. This replaces a file that exists. Use edit_file for a small change.",
  "parameters": {"type": "object", "required": ["path", "content"], "properties": {
    "path": {"type": "string", "description": "The file, relative to the workspace."},
    "content": {"type": "string", "description": "The complete new text of the file."}}}}},
{"type": "function", "function": {
  "name": "edit_file",
  "description": "Replace a text in a file. old_str must occur exactly once, unless replace_all is true.",
  "parameters": {"type": "object", "required": ["path", "old_str", "new_str"], "properties": {
    "path": {"type": "string", "description": "The file, relative to the workspace."},
    "old_str": {"type": "string", "description": "The exact text to replace, with its spaces and line ends."},
    "new_str": {"type": "string", "description": "The new text."},
    "replace_all": {"type": "boolean", "description": "Replace each occurrence of old_str."}}}}},
{"type": "function", "function": {
  "name": "delete_file",
  "description": "Delete one file. The user must permit each deletion.",
  "parameters": {"type": "object", "required": ["path"], "properties": {
    "path": {"type": "string", "description": "The file, relative to the workspace."}}}}}
]`

// arguments holds the arguments of each tool. A pointer is nil when the model left the argument out.
// The events show these values and not the text of the model, so the user permits what the tool does.
type arguments struct {
	Path       string  `json:"path"`
	Content    *string `json:"content,omitempty"`
	OldStr     *string `json:"old_str,omitempty"`
	NewStr     *string `json:"new_str,omitempty"`
	ReplaceAll bool    `json:"replace_all,omitempty"`
}

// toolResult is the result of a call that succeeded: the data for the event and the text for the model.
type toolResult struct {
	data map[string]any
	text string
}

func parseArguments(text string) (arguments, error) {
	var args arguments
	if err := json.Unmarshal([]byte(text), &args); err != nil {
		return arguments{}, fmt.Errorf("the arguments are not valid JSON for this tool: %w", err)
	}
	return args, nil
}

// checkCall refuses a call that must not run in any mode. It runs before the question to the user, and again
// before the change, because the files can change while the user thinks.
func checkCall(root *os.Root, tool string, args arguments) error {
	switch tool {
	case listFiles, readFile:
		return nil // The root refuses each path that leaves the workspace.
	case writeFile:
		if args.Content == nil {
			return errors.New("the argument content is missing")
		}
	case editFile:
		if args.OldStr == nil || *args.OldStr == "" || args.NewStr == nil {
			return errors.New("the argument old_str or new_str is missing")
		}
	case deleteFile:
	default:
		return fmt.Errorf("there is no tool with the name %q", tool)
	}
	return checkChangedPath(root, args.Path)
}

// checkChangedPath refuses to change a file outside the workspace, behind a symlink or in the data of Git.
func checkChangedPath(root *os.Root, path string) error {
	if !filepath.IsLocal(path) {
		return fmt.Errorf("%s is not a path in the workspace", path)
	}
	parts := strings.Split(filepath.Clean(path), string(filepath.Separator))
	for i, part := range parts {
		if isGitName(part) {
			return fmt.Errorf("%s is in the data of Git, and no tool changes that data", path)
		}
		info, err := root.Lstat(filepath.Join(parts[:i+1]...))
		if errors.Is(err, fs.ErrNotExist) {
			continue
		}
		if err != nil {
			return err
		}
		isLast := i == len(parts)-1
		switch {
		case info.Mode()&fs.ModeSymlink != 0:
			return fmt.Errorf("%s goes through a symlink, and no tool changes a file there", path)
		case isLast && !info.Mode().IsRegular():
			return fmt.Errorf("%s is not a file", path)
		case !isLast && !info.IsDir():
			return fmt.Errorf("%s goes through a file that is not a folder", path)
		}
	}
	return nil
}

// isGitName reports whether a part of a path is a name of the folder .git. Windows gives this folder the short
// name git~1, and it ignores dots and spaces at the end of a name and the text after a colon.
func isGitName(part string) bool {
	name, _, _ := strings.Cut(part, ":")
	name = strings.TrimRight(name, ". ")
	return strings.EqualFold(name, ".git") || strings.EqualFold(name, "git~1")
}

func runTool(root *os.Root, tool string, args arguments) (toolResult, error) {
	if err := checkCall(root, tool, args); err != nil {
		return toolResult{}, err
	}
	switch tool {
	case listFiles:
		return list(root, args.Path)
	case readFile:
		return read(root, args.Path)
	case writeFile:
		return write(root, filepath.Clean(args.Path), *args.Content)
	case editFile:
		return edit(root, filepath.Clean(args.Path), *args.OldStr, *args.NewStr, args.ReplaceAll)
	default:
		return remove(root, filepath.Clean(args.Path))
	}
}

func list(root *os.Root, path string) (toolResult, error) {
	if path == "" {
		path = "."
	}
	info, err := root.Stat(path)
	if err != nil {
		return toolResult{}, err
	}
	if !info.IsDir() {
		return toolResult{}, fmt.Errorf("%s is not a folder", path)
	}
	folder, err := root.Open(path)
	if err != nil {
		return toolResult{}, err
	}
	defer func() { _ = folder.Close() }() // The program only read it.
	found, err := folder.ReadDir(-1)
	if err != nil {
		return toolResult{}, err
	}
	slices.SortFunc(found, func(a, b fs.DirEntry) int { return strings.Compare(a.Name(), b.Name()) })
	total := len(found)
	found = found[:min(total, maxListEntries)]

	entries := []map[string]string{}
	var text strings.Builder
	for _, entry := range found {
		if entry.IsDir() {
			entries = append(entries, map[string]string{"name": entry.Name(), "type": "dir"})
			text.WriteString(entry.Name() + "/\n")
		} else {
			entries = append(entries, map[string]string{"name": entry.Name(), "type": "file"})
			text.WriteString(entry.Name() + "\n")
		}
	}
	if total == 0 {
		text.WriteString("The folder is empty.\n")
	}
	if total > maxListEntries {
		fmt.Fprintf(&text, "[The list is cut after %d entries. The folder has %d entries.]\n", maxListEntries, total)
	}
	return toolResult{data: map[string]any{"entries": entries}, text: text.String()}, nil
}

func read(root *os.Root, path string) (toolResult, error) {
	info, err := root.Stat(path)
	if err != nil {
		return toolResult{}, err
	}
	if !info.Mode().IsRegular() {
		return toolResult{}, fmt.Errorf("%s is not a file", path)
	}
	file, err := root.Open(path)
	if err != nil {
		return toolResult{}, err
	}
	defer func() { _ = file.Close() }() // The program only read it.
	content, err := io.ReadAll(io.LimitReader(file, maxReadBytes+1))
	if err != nil {
		return toolResult{}, err
	}
	text := string(content)
	if len(content) > maxReadBytes {
		text = fmt.Sprintf("%s\n[The text is cut after %d bytes. The file has %d bytes.]", content[:maxReadBytes], maxReadBytes, info.Size())
	}
	return toolResult{data: map[string]any{"content": text}, text: text}, nil
}

func write(root *os.Root, path, content string) (toolResult, error) {
	if err := root.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return toolResult{}, err
	}
	return save(root, path, content, "Wrote")
}

func edit(root *os.Root, path, oldText, newText string, replaceAll bool) (toolResult, error) {
	content, err := root.ReadFile(path)
	if err != nil {
		return toolResult{}, err
	}
	count := strings.Count(string(content), oldText)
	if count == 0 {
		return toolResult{}, fmt.Errorf("old_str is not in %s, so the file did not change", path)
	}
	if count > 1 && !replaceAll {
		return toolResult{}, fmt.Errorf("old_str occurs %d times in %s, so the file did not change", count, path)
	}
	return save(root, path, strings.ReplaceAll(string(content), oldText, newText), "Changed")
}

// save writes the text into the file. A file that exists keeps its mode, because the write does not replace the file.
// shortcut: a full disk can leave a part of the text. Write a second file and rename it when that occurs.
func save(root *os.Root, path, content, verb string) (toolResult, error) {
	before, isKnown := textBeforeChange(root, path)
	if err := root.WriteFile(path, []byte(content), 0o644); err != nil {
		return toolResult{}, err
	}
	summary := fmt.Sprintf("%s %s (%d bytes).", verb, path, len(content))
	data := map[string]any{"summary": summary}
	if isKnown {
		data["before"] = before
	}
	return toolResult{data: data, text: summary}, nil
}

// textBeforeChange reads the file that a call will change. A file that does not exist has an empty text.
// The text is not known when the file is too large, is not valid UTF-8 or cannot be read. The change still occurs then.
func textBeforeChange(root *os.Root, path string) (text string, isKnown bool) {
	file, err := root.Open(path)
	if errors.Is(err, fs.ErrNotExist) {
		return "", true
	}
	if err != nil {
		return "", false
	}
	defer func() { _ = file.Close() }() // The program only read it.
	content, err := io.ReadAll(io.LimitReader(file, maxBeforeBytes+1))
	if err != nil || len(content) > maxBeforeBytes || !utf8.Valid(content) {
		return "", false
	}
	return string(content), true
}

func remove(root *os.Root, path string) (toolResult, error) {
	if err := root.Remove(path); err != nil {
		return toolResult{}, err
	}
	summary := fmt.Sprintf("Deleted %s.", path)
	return toolResult{data: map[string]any{"summary": summary}, text: summary}, nil
}
