package candidates

import (
	"path/filepath"
	"regexp"
	"slices"
	"strconv"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/shellcmd"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
	"github.com/itigges22/atlas-proxy/internal/transcript"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

// readArguments gives the zero value for arguments that do not have the expected form.
func readArguments(call openai.FunctionCall, tools toolmap.Map) toolmap.CallArguments {
	args, err := tools.CallArguments(call.Name, call.Arguments)
	if err != nil {
		return toolmap.CallArguments{}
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
		args := readArguments(openai.FunctionCall{Name: call.Name, Arguments: call.Arguments}, tools.Map)
		class := tools.Map.Class(call.Name)
		switch {
		case class == toolmap.Read:
			if result.Text != nil {
				files.read(args, *result.Text, tools.Map[call.Name].CompleteRead)
			}
		case tools.Map.KeepsFiles(call.Name):
		case class == toolmap.Shell:
			if !KeepsFiles(args.Command) {
				clear(files)
			}
		case class.ChangesFile() && result.Text != nil:
			switch {
			case !verifier.Succeeded(*result.Text, false):
			case tools.Map.KnownResult(call.Name, *result.Text):
				files.change(args)
			default:
				files.remove(args.Path) // The result does not tell what the call did to the file.
			}
		default:
			// shortcut: a tool with no rule here removes all copies, because it can change files.
			// Set keeps_files in the profile when the recordings show a tool that is used often and changes no file.
			clear(files)
		}
	}
	return files
}

// UnknownResult gives the class of the first successful read, write or edit with a result of no known form,
// or "" when there is none.
func UnknownResult(messages []openai.Message, tools toolmap.Map) toolmap.Class {
	history := transcript.Derive(messages, transcript.AgentTurn, nil)
	for _, result := range history.Facts {
		call, ok := history.CallForResult(result)
		if !ok || result.Text == nil {
			continue
		}
		class := tools.Class(call.Name)
		if (class == toolmap.Read || class.ChangesFile()) && verifier.Succeeded(*result.Text, false) &&
			!tools.KnownResult(call.Name, *result.Text) {
			return class
		}
	}
	return ""
}

// CompleteText gives the text of a file when the result of a read shows the complete file.
// Another read tells nothing about the copy.
func CompleteText(args toolmap.CallArguments, result string, complete toolmap.CompleteRead) (string, bool) {
	rows := strings.Split(result, "\n")
	lines := rows[1:]
	firstRow := strings.NewReplacer("<path>", args.Path, "<lines>", strconv.Itoa(len(lines))).Replace(complete.FirstRow)
	if args.Offset != nil || args.Limit != nil || len(lines) >= complete.LineLimit || strings.Contains(result, "\r") ||
		rows[0] != firstRow {
		return "", false
	}
	for i, line := range lines {
		text, numbered := strings.CutPrefix(line, strings.ReplaceAll(complete.Row, "<number>", strconv.Itoa(i+1)))
		if !numbered || strings.HasSuffix(text, complete.CutLine) {
			return "", false
		}
		lines[i] = text
	}
	return strings.Join(lines, "\n"), true
}

// read sets the copy when the result shows the complete file. Another read tells nothing about the copy.
func (files knownFiles) read(args toolmap.CallArguments, result string, complete toolmap.CompleteRead) {
	if text, ok := CompleteText(args, result, complete); ok {
		files[filepath.Clean(args.Path)] = text
	}
}

// change follows a successful write or edit. It removes the copy when the call does not tell the new text.
func (files knownFiles) change(args toolmap.CallArguments) {
	before, known := files[filepath.Clean(args.Path)]
	after, ok := apply(args, before, known)
	files.remove(args.Path)
	if ok && args.Path != "" {
		files[filepath.Clean(args.Path)] = after
	}
}

// remove removes each copy that the path can name. With no path, it can be each file.
func (files knownFiles) remove(name string) {
	if name == "" {
		clear(files)
		return
	}
	path := filepath.Clean(name)
	for other := range files {
		if other == path || CanNameOneFile(path, other) {
			delete(files, other)
		}
	}
}

// apply gives the text of the file after a write or an edit, or false when the call does not tell that text.
func apply(args toolmap.CallArguments, before string, known bool) (string, bool) {
	if args.Content != nil {
		return *args.Content, true
	}
	if !known || args.OldText == nil || args.NewText == nil {
		return "", false
	}
	count := occurrences(before, *args.OldText)
	if count == 1 || (count > 1 && args.ReplaceAll) {
		return strings.ReplaceAll(before, *args.OldText, *args.NewText), true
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

// CanNameOneFile tells if one path is absolute and ends with the other path.
// The messages do not tell the folder of the client, so the two can be the same file.
func CanNameOneFile(a, b string) bool {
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

// KeepsFiles tells if a shell command changes no file that the messages show.
// A check run keeps the files: it runs the work, and the next change of a file sets its copy again.
// shortcut: a check run that writes source files (python3 -m autopep8 -i, npm run fix) keeps the copies. Add a rule when a recording shows a wrong copy after such a command.
func KeepsFiles(command string) bool {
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
