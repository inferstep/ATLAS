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
	// stoppedAtStart finds a Python test file that stopped before its first test. It is not in noCollectedTest,
	// because that is the rule of the measured counts.
	// shortcut: a unittest run with one such error counts as stopped too, so it gets no repair. Read the
	// number of tests that ran when a measurement shows that these runs matter.
	stoppedAtStart = regexp.MustCompile(`(?m)^(?:ModuleNotFoundError|ImportError|SyntaxError|IndentationError): `)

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
	// FailedChecks gives the index in the messages of each failed check of the evidence chain, oldest first.
	// It is not the result of the function FailedChecks, which has the registered rule of the V3 candidates.
	FailedChecks []int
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
	start := LastTypedMessage(messages, tools.ClientRows) + 1
	history := transcript.Derive(messages[start:], transcript.AgentTurn, nil)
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
			facts.addCommand(args.Command, *result.Text, start+result.Message)
		}
	}
	return facts
}

func (facts *WorkFacts) addChange(file string) {
	others := slices.DeleteFunc(facts.ChangedFiles, func(other string) bool { return other == file })
	facts.ChangedFiles = append([]string{file}, others...)
	facts.ShellCommands, facts.Tests, facts.EmptyTests = 0, 0, 0
}

// addCommand reads one shell command and its result. message is the index of the result in the messages.
func (facts *WorkFacts) addCommand(command, result string, message int) {
	facts.ShellCommands++
	run, isTest := ReadTestRun(command, result)
	if !isTest {
		return
	}
	facts.LastTest = &run
	facts.Tests++
	if !run.Collected {
		facts.EmptyTests++
	}
	if len(facts.ChangedFiles) > 0 && run.failed() && !stoppedAtStart.MatchString(result) {
		facts.FailedChecks = append(facts.FailedChecks, message)
	}
}

// ReadTestRun reads one shell command and its result. It gives false for a command that is no test command.
func ReadTestRun(command, result string) (TestRun, bool) {
	command = shellcmd.WithoutVariables(command)
	if shellcmd.TestSign(command, result) == "" {
		return TestRun{}, false
	}
	return TestRun{
		ExitLine:     ExitLine(result),
		StatusHidden: shellcmd.TestSign(shellcmd.LastCommand(command), result) == "",
		ErrorLine:    firstErrorLine(result),
		Collected:    !noCollectedTest.MatchString(result),
	}, true
}

// ExitLine gives the exit line that the client shows at the end of a shell result, or "" when it shows none.
func ExitLine(result string) string {
	if exit := exitLine.FindStringSubmatch(result); exit != nil {
		return exit[1]
	}
	return ""
}

// failed reports whether the client shows that a collected test ended with a number above 0.
func (run TestRun) failed() bool {
	return run.ExitLine != "" && run.ExitLine != "Exit code: 0" && !run.StatusHidden && run.Collected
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
