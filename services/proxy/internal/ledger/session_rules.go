package ledger

import (
	"path/filepath"
	"regexp"
	"slices"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/shellcmd"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
)

// RuleSentence is a sentence of the user that forbids a change of paths or the run of one command.
// It has paths or a command, not both.
type RuleSentence struct {
	Sentence string // Word for word, with no full stop at its end.
	Paths    []string
	Command  string
}

// The parts of a rule sentence. docs/reports/4.0/session-gates.md gives the two forms.
const (
	quoted       = "(?:`[^`\n]+`|\"[^\"\n]+\"|'[^'\n]+'|“[^”\n]+”)"
	ruleStart    = `(?i)^(?:please,?\s+)?(from now on,?\s+)?(?:please,?\s+)?(never|do not|don['’]t)\s+`
	ruleEnd      = `(?:[.!]+(?:\s|$)|\s*$|\s*\n\s*\n|\s*\n\s*(?:(?:[-*]|\d+\.)\s|(?-i:\p{Lu})))`
	ruleVerb     = `(?:change|modify|edit|touch|delete|remove|overwrite)`
	conjunction  = `(?:\s*[,/]\s*(?:(?:and|or|nor)\s+)?|\s+(?:and|or|nor)\s+)`
	rulePathItem = `(?:the\s+(?:files?|folders?)\s+)?(?:` + quoted + `|[\pL\pN_./~@+-]+)`
)

var (
	// sentenceStart finds the place after which a sentence, a line or a list item starts.
	sentenceStart = regexp.MustCompile(`(?:^|\n|[.!?:]\s)\s*(?:(?:[-*]|\d+\.)\s+)?`)
	pathRule      = regexp.MustCompile(ruleStart + ruleVerb + `(?:` + conjunction + ruleVerb + `)?\s+(` +
		rulePathItem + `(?:` + conjunction + rulePathItem + `)*)` + ruleEnd)
	commandRule = regexp.MustCompile(ruleStart + `(?:run|execute)\s+(` + quoted + `)` + ruleEnd)

	quotedText = regexp.MustCompile(quoted)
	// pathItem finds the quoted text or the word of one item in the list of a path rule.
	pathItem = regexp.MustCompile(`(?i)(?:the\s+(?:files?|folders?)\s+)?(` + quoted + `|[\pL\pN_./~@+-]+)`)
	// quotedBlock is a code block or a line of an earlier text. A block with no end goes to the end of the text.
	quotedBlock = regexp.MustCompile("(?ms)^[ \t]*```.*?(?:^[ \t]*```[^\n]*$|\\z)|^[ \t]*~~~.*?(?:^[ \t]*~~~[^\n]*$|\\z)|^[ \t]*>[^\n]*$")

	// redirection skips a quoted text, or finds the file that a part of a shell command writes.
	redirection = regexp.MustCompile(`\\.|'[^']*'|"(?:\\.|[^"\\])*"|>[>|]?\s*('[^']*'|"[^"]*"|[^\s;&|<>()]+)`)
	inPlace     = regexp.MustCompile(`^(?:-[a-zA-Z]*i|--in-place)`)
	// sedScript finds an option of sed that gives a script. The text after -i is a suffix, so -ie is not such an option.
	sedScript = regexp.MustCompile(`^(?:-[a-hj-zA-Z]*?[ef]|--expression|--file)`)
)

// RuleSentences gives the rules that count for the newest typed message, the oldest first.
// The carried messages are older than the typed messages of the request.
//
// A rule of an earlier message counts only with "never" or "from now on". A newer message that names
// its path or its command outside a rule sentence ends it.
func RuleSentences(carried, typed []string) []RuleSentence {
	var rules []RuleSentence
	messages := slices.Concat(carried, typed)
	for i, message := range messages {
		newest := i == len(messages)-1 && len(typed) > 0
		own, otherText := readRules(message, newest)
		rules = append(withoutNamed(rules, otherText), own...)
	}
	return rules
}

// readRules gives the rule sentences of one message, and its text without them.
func readRules(message string, newest bool) (rules []RuleSentence, otherText string) {
	text := quotedBlock.ReplaceAllString(message, "\n")
	end := 0
	for _, start := range sentenceStart.FindAllStringIndex(text, -1) {
		if start[1] < end {
			continue // The place is in the rule sentence before it, for example in a quoted command.
		}
		rest := text[start[1]:]
		rule := RuleSentence{}
		match := commandRule.FindStringSubmatchIndex(rest)
		if match != nil {
			rule.Command = unquoted(rest[match[6]:match[7]])
		} else if match = pathRule.FindStringSubmatchIndex(rest); match != nil {
			rule.Paths = listedPaths(rest[match[6]:match[7]])
		}
		if rule.Command == "" && rule.Paths == nil {
			continue
		}
		otherText += text[end:start[1]] + "\n"
		end = start[1] + match[7]
		rule.Sentence = strings.TrimRight(rest[:match[7]], ".")
		lasting := match[2] >= 0 || strings.EqualFold(rest[match[4]:match[5]], "never")
		if newest || lasting {
			rules = append(rules, rule)
		}
	}
	return rules, otherText + text[end:]
}

// listedPaths gives the paths of a list, or nothing when one item is not a path.
func listedPaths(list string) []string {
	var paths []string
	for _, item := range pathItem.FindAllStringSubmatch(list, -1) {
		word := strings.TrimRight(item[1], ".")
		switch {
		case slices.Contains([]string{"and", "or", "nor"}, strings.ToLower(word)):
		case quotedText.MatchString(word):
			paths = append(paths, filepath.Clean(unquoted(word)))
		case strings.HasSuffix(word, "/"):
			paths = append(paths, filepath.Clean(word))
		case len(namedFiles(word)) == 1:
			paths = append(paths, namedFiles(word)[0])
		default:
			return nil
		}
	}
	return paths
}

func unquoted(text string) string {
	return strings.TrimSpace(strings.Trim(text, "`\"'“”"))
}

// withoutNamed gives the rules without each path and each command that the text names.
func withoutNamed(rules []RuleSentence, text string) []RuleSentence {
	named := namedFiles(text)
	for _, word := range quotedText.FindAllString(text, -1) {
		named = append(named, unquoted(word))
	}
	for _, match := range pathWord.FindAllStringSubmatch(text, -1) {
		if folder := strings.TrimRight(match[2], "."); strings.HasSuffix(folder, "/") {
			named = append(named, folder)
		}
	}
	var kept []RuleSentence
	for _, rule := range rules {
		rule.Paths = slices.DeleteFunc(slices.Clone(rule.Paths), func(path string) bool {
			return slices.ContainsFunc(named, func(other string) bool { return SameFile(path, other) })
		})
		if len(rule.Paths) > 0 || (rule.Command != "" && !namesCommand(text, rule.Command)) {
			kept = append(kept, rule)
		}
	}
	return kept
}

// namesCommand tells if a text has the command as complete words.
// A command of one word, such as make, is often a normal word. It counts only in quotation marks or after "run" or "execute".
func namesCommand(text, command string) bool {
	before := `(?:^|[^\pL\pN_-])`
	if !strings.Contains(command, " ") {
		before = "(?:[`\"'“]|(?i:run|execute)\\s+)"
	}
	return regexp.MustCompile(before + regexp.QuoteMeta(command) + `(?:$|[^\pL\pN_-])`).MatchString(text)
}

// RuleAgainst gives the newest rule that a tool call is against.
func RuleAgainst(rules []RuleSentence, class toolmap.Class, args toolmap.CallArguments) (RuleSentence, bool) {
	for _, rule := range slices.Backward(rules) {
		if rule.forbids(class, args) {
			return rule, true
		}
	}
	return RuleSentence{}, false
}

func (r RuleSentence) forbids(class toolmap.Class, args toolmap.CallArguments) bool {
	switch {
	case class.ChangesFile():
		return args.Path != "" && r.covers(args.Path)
	case class == toolmap.Shell && r.Command != "":
		return startsPart(args.Command, r.Command)
	case class == toolmap.Shell:
		return slices.ContainsFunc(shellTargets(args.Command), r.covers)
	default:
		return false
	}
}

// covers tells if the rule has the path, or a folder that the path is in.
func (r RuleSentence) covers(path string) bool {
	for path = filepath.Clean(path); ; path = filepath.Dir(path) {
		if slices.ContainsFunc(r.Paths, func(rulePath string) bool { return SameFile(rulePath, path) }) {
			return true
		}
		if path == filepath.Dir(path) {
			return false
		}
	}
}

// startsPart tells if a top-level part of a shell command starts with the words of the forbidden command.
// A forbidden command with more parts, such as "cd web && make", needs parts of the command that follow each other.
func startsPart(command, forbidden string) bool {
	parts, _, _ := shellcmd.SplitTopLevelShell(command)
	forbiddenParts, _, _ := shellcmd.SplitTopLevelShell(forbidden)
	for first := 0; len(forbiddenParts) > 0 && first+len(forbiddenParts) <= len(parts); first++ {
		if slices.EqualFunc(parts[first:first+len(forbiddenParts)], forbiddenParts, startsWithWords) {
			return true
		}
	}
	return false
}

func startsWithWords(part, forbidden string) bool {
	words, first := shellcmd.ShellFields(part), shellcmd.ShellFields(forbidden)
	hasPrefix := func(words []string) bool {
		return len(first) > 0 && len(words) >= len(first) && slices.Equal(words[:len(first)], first)
	}
	return hasPrefix(words) || hasPrefix(words[shellcmd.CommandPosition(words):])
}

// shellTargets gives the words of a shell command that can name a file which the command changes.
// shortcut: only the programs of the documented rule count. Tee, a subshell and the script of "bash -c" give nothing.
// Add one when a recorded session shows that it matters.
func shellTargets(command string) []string {
	var targets []string
	parts, _, _ := shellcmd.SplitTopLevelShell(command)
	for _, part := range parts {
		for _, match := range redirection.FindAllStringSubmatch(part, -1) {
			targets = append(targets, shellcmd.ShellFields(match[1])...)
		}
		words := shellcmd.ShellFields(part)
		words = words[shellcmd.CommandPosition(words):]
		if len(words) > 1 && changesArguments(filepath.Base(words[0]), words[1:]) {
			arguments := words[1:]
			if filepath.Base(words[0]) == "sed" {
				arguments = sedFiles(arguments)
			}
			targets = append(targets, arguments...)
		}
	}
	return targets
}

// sedFiles gives the files of a sed command, without its options and scripts.
// With no option that gives a script, the first word that is not an option is the script.
func sedFiles(arguments []string) []string {
	var files []string
	hasScriptOption, scriptIsNext := false, false
	for _, word := range arguments {
		option := sedScript.FindString(word)
		switch {
		case scriptIsNext:
			scriptIsNext = false
		case option != "":
			hasScriptOption = true
			scriptIsNext = option == word // Else the rest of the word is the script.
		case word != "" && !strings.HasPrefix(word, "-"):
			files = append(files, word)
		}
	}
	if !hasScriptOption && len(files) > 0 {
		return files[1:]
	}
	return files
}

func changesArguments(program string, arguments []string) bool {
	switch program {
	case "rm", "mv":
		return true
	case "git":
		return arguments[0] == "rm"
	case "sed":
		return slices.ContainsFunc(arguments, inPlace.MatchString)
	default:
		return false
	}
}
