package candidates

import (
	"encoding/json"
	"fmt"
	"path/filepath"
	"regexp"
	"slices"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/shellcmd"
	"github.com/itigges22/atlas-proxy/internal/transcript"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

// The names of the change tools and of the shell tool are in verifier.Tools.
const readTool = "read"

// keepTools holds the tools whose result keeps all copies. These tools change no file.
var keepTools = []string{"skill", "grep", "glob"}

// The client shows at most readLimit lines in one read. It cuts a long line and ends it with cutLine.
const (
	readLimit = 2000
	cutLine   = "... (line truncated to 2000 chars)"
)

// arguments holds the arguments of the client tools that read, change or run files.
type arguments struct {
	Path       string  `json:"path,omitempty"`
	Content    *string `json:"content,omitempty"`
	OldString  *string `json:"oldString,omitempty"`
	NewString  *string `json:"newString,omitempty"`
	ReplaceAll bool    `json:"replaceAll,omitempty"`
	Offset     any     `json:"offset,omitempty"`
	Limit      any     `json:"limit,omitempty"`
	Command    string  `json:"command,omitempty"`
}

// readArguments gives the zero value for arguments that do not have the expected form.
func readArguments(text string) arguments {
	var args arguments
	if json.Unmarshal([]byte(text), &args) != nil {
		return arguments{}
	}
	return args
}

// knownFiles holds the known text of each file by its clean path.
type knownFiles map[string]string

// KnownText gives the text of each file that the messages establish, by the clean path of the file.
// It reads all the messages, not only the open turn. A text that can be wrong counts as not known.
func KnownText(messages []openai.Message, tools verifier.Tools) map[string]string {
	files := knownFiles{}
	history := transcript.Derive(messages, transcript.AgentTurn, nil)
	for _, result := range history.Facts {
		call, ok := history.CallForResult(result)
		if !ok {
			continue
		}
		args := readArguments(call.Arguments)
		switch {
		case slices.Contains(keepTools, call.Name):
		case call.Name == readTool:
			if result.Text != nil {
				files.read(args, *result.Text)
			}
		case call.Name == tools.Shell:
			if !keepsFiles(args.Command) {
				clear(files)
			}
		case slices.Contains(tools.Change, call.Name) && result.Text != nil:
			if verifier.Succeeded(*result.Text, false) {
				files.change(args)
			}
		default:
			// shortcut: a tool with no rule here removes all copies, because it can change files.
			// Add its name when the recordings show a tool that is used often and changes no file.
			clear(files)
		}
	}
	return files
}

// read sets the copy when the result shows the complete file. Another read tells nothing about the copy.
func (files knownFiles) read(args arguments, result string) {
	rows := strings.Split(result, "\n")
	lines := rows[1:]
	if args.Offset != nil || args.Limit != nil || len(lines) >= readLimit || strings.Contains(result, "\r") ||
		rows[0] != fmt.Sprintf("Read file %s, lines 1-%d", args.Path, len(lines)) {
		return
	}
	for i, line := range lines {
		text, numbered := strings.CutPrefix(line, fmt.Sprintf("%d: ", i+1))
		if !numbered || strings.HasSuffix(text, cutLine) {
			return
		}
		lines[i] = text
	}
	files[filepath.Clean(args.Path)] = strings.Join(lines, "\n")
}

// change follows a successful write or edit. It removes the copy when the call does not tell the new text.
func (files knownFiles) change(args arguments) {
	if args.Path == "" {
		clear(files)
		return
	}
	path := filepath.Clean(args.Path)
	before, known := files[path]
	after, ok := args.apply(before, known)
	for other := range files {
		if other == path || canNameOneFile(path, other) {
			delete(files, other)
		}
	}
	if ok {
		files[path] = after
	}
}

// apply gives the text of the file after a write or an edit, or false when the call does not tell that text.
func (args arguments) apply(before string, known bool) (string, bool) {
	if args.Content != nil {
		return *args.Content, true
	}
	if !known || args.OldString == nil || args.NewString == nil {
		return "", false
	}
	count := occurrences(before, *args.OldString)
	if count == 1 || (count > 1 && args.ReplaceAll) {
		return strings.ReplaceAll(before, *args.OldString, *args.NewString), true
	}
	return "", false
}

// occurrences counts the places where part starts in text. Two places can overlap.
func occurrences(text, part string) int {
	if part == "" {
		return 0
	}
	count := 0
	for i := range len(text) {
		if strings.HasPrefix(text[i:], part) {
			count++
		}
	}
	return count
}

// canNameOneFile tells if one path is absolute and ends with the other path.
// The messages do not tell the folder of the client, so the two can be the same file.
func canNameOneFile(a, b string) bool {
	return (filepath.IsAbs(a) && strings.HasSuffix(a, "/"+b)) || (filepath.IsAbs(b) && strings.HasSuffix(b, "/"+a))
}

// readPrograms only read files and folders, or print text.
var readPrograms = []string{"cd", "ls", "pwd", "cat", "head", "tail", "grep", "wc", "echo"}

var (
	// hiddenCommand starts a here-document, a substitution or a subshell: a command that the part does not show.
	hiddenCommand = regexp.MustCompile("<<|\\$\\(|`|[<>]\\(|^\\s*\\(")
	// quotedText is text that the shell does not read as an operator.
	quotedText = regexp.MustCompile(`\\.|'[^']*'|"(?:\\.|[^"\\])*"`)
	// harmlessOutput joins two streams or drops one, and writes no file.
	harmlessOutput = regexp.MustCompile(`>&\d+(\s|$)|>\s*/dev/null(\s|$)`)
	// codeOption gives an interpreter its code on the command line or on its input, also with joined options (bash -lc).
	codeOption = regexp.MustCompile(
		`^(\S*/)?(sh|bash|dash|ksh|zsh|python[\d.]*|node|ruby|perl|php)( -\S+)* (-[a-zA-Z]*[cepr]|--eval|--print|-)(\s|=|$)`)
	// quotedCode gives any program its code as quoted text after a code option (bun -e "...", deno eval "...").
	quotedCode = regexp.MustCompile(`\s(-[cepEr]|--eval|--print|eval)\s+["']`)
	// inputCode gives a program its input and no file to run, so the input is the code (python3 < fix.py).
	inputCode = regexp.MustCompile(`^\S+( -\S+)* (<|/dev/stdin(\s|$))`)
	// savedDownload writes the body of a web page to a file.
	savedDownload = regexp.MustCompile(
		`^(wget|curl .*(-[a-zA-Z]*[oO]|--output|--remote-name)|https? .*(-[a-zA-Z]*[od]|--output|--download))\b`)
)

// keepsFiles tells if a shell command changes no file that the messages show.
// A check run keeps the files: it runs the work, and the next change of a file sets its copy again.
// shortcut: a check run that writes source files (python3 -m autopep8 -i, npm run fix) keeps the copies. Add a rule when a recording shows a wrong copy after such a command.
func keepsFiles(command string) bool {
	parts, _, _ := shellcmd.SplitTopLevelShell(command)
	return strings.TrimSpace(command) != "" && !slices.ContainsFunc(parts, canChangeFiles)
}

// canChangeFiles judges one top-level part of a shell command.
func canChangeFiles(part string) bool {
	if strings.TrimSpace(part) == "" {
		return false
	}
	output := harmlessOutput.ReplaceAllString(quotedText.ReplaceAllString(part, ""), " ")
	if hiddenCommand.MatchString(part) || strings.Contains(output, ">") {
		return true
	}
	words := shellcmd.ProgramWords(shellcmd.ShellFields(part))
	if len(words) > 0 && slices.Contains(readPrograms, filepath.Base(words[0])) {
		return false
	}
	line := strings.Join(words, " ")
	_, inline := shellcmd.InlineCode(part)
	if inline || codeOption.MatchString(line) || quotedCode.MatchString(part) || inputCode.MatchString(line) || savedDownload.MatchString(line) {
		return true
	}
	return !shellcmd.SegmentEvidenceKind(part).Verifies()
}
