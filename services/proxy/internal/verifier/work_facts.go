package verifier

import (
	"path/filepath"
	"regexp"
	"slices"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/shellcmd"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
	"github.com/itigges22/atlas-proxy/internal/transcript"
)

const errorLineLimit = 200 // The largest number of characters of TestRun.ErrorLine.

var (
	// noCollectedTest is NO_COLLECTED_TEST of scripts/research/evidence_chain_count.py.
	noCollectedTest = regexp.MustCompile(`(?i)collected 0 items|no tests ran|Ran 0 tests|No module named pytest|command not found|` +
		`ERROR collecting|errors? during collection`)
	exitLine  = regexp.MustCompile(`(?:^|\n)(Exit code: \d+)\s*$`)
	errorLine = regexp.MustCompile(`^E |(?:Error|Exception)\b`)
)

// WorkFacts holds what the client messages show about the open turn.
// The rules are in docs/reports/4.0/evidence-chain.md.
type WorkFacts struct {
	ChangedFiles []string // The files with an applied change, the latest change first.
	LastTest     *TestRun // The last test command of the turn, or nil.
	// These counts start again at each applied change.
	ShellCommands int
	Tests         int // Test commands.
	EmptyTests    int // Test commands that collected no test.
}

// TestRun holds what the client shows about one test command. An empty text means that the client did not show it.
type TestRun struct {
	ExitLine     string
	StatusHidden bool // A later part of the command line sets the exit status.
	ErrorLine    string
	Collected    bool // False when the result says that no test ran.
}

// ReadWorkFacts reads the open turn: the messages after the last typed user message.
func ReadWorkFacts(messages []openai.Message, tools Tools) WorkFacts {
	turn := messages[LastTypedMessage(messages, tools.ClientRows)+1:]
	history := transcript.Derive(turn, transcript.AgentTurn, nil)
	var facts WorkFacts
	for _, result := range history.Facts {
		call, ok := history.CallForResult(result)
		if !ok || result.Text == nil {
			continue
		}
		args, _ := tools.Map.CallArguments(call.Name, call.Arguments) // An argument that is not readable is "".
		switch tools.Map.Class(call.Name) {
		case toolmap.Write, toolmap.Edit:
			if args.Path != "" && Succeeded(*result.Text, false) {
				facts.addChange(filepath.Clean(args.Path))
			}
		case toolmap.Shell:
			facts.addCommand(args.Command, *result.Text)
		}
	}
	return facts
}

func (facts *WorkFacts) addChange(file string) {
	others := slices.DeleteFunc(facts.ChangedFiles, func(other string) bool { return other == file })
	facts.ChangedFiles = append([]string{file}, others...)
	facts.ShellCommands, facts.Tests, facts.EmptyTests = 0, 0, 0
}

func (facts *WorkFacts) addCommand(command, result string) {
	facts.ShellCommands++
	command = shellcmd.WithoutVariables(command)
	if shellcmd.TestSign(command, result) == "" {
		return
	}
	run := TestRun{
		StatusHidden: shellcmd.TestSign(shellcmd.LastCommand(command), result) == "",
		ErrorLine:    firstErrorLine(result),
		Collected:    !noCollectedTest.MatchString(result),
	}
	if exit := exitLine.FindStringSubmatch(result); exit != nil {
		run.ExitLine = exit[1]
	}
	facts.LastTest = &run
	facts.Tests++
	if !run.Collected {
		facts.EmptyTests++
	}
}

// firstErrorLine gives the first line that starts with "E " or that holds a name that ends with Error or Exception.
func firstErrorLine(result string) string {
	for line := range strings.Lines(result) {
		if errorLine.MatchString(line) {
			characters := []rune(strings.TrimSpace(line))
			return string(characters[:min(len(characters), errorLineLimit)])
		}
	}
	return ""
}
