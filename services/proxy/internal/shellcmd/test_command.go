package shellcmd

import (
	"regexp"
	"strings"
)

// This file is a Go copy of fact 1, the frozen rule that says if a shell command is a test: test_sign() of
// scripts/research/client_fact_rules.py. LastCommand is a copy of last_command() of evidence_chain_count.py.
// Do not improve the patterns here: docs/reports/4.0/evidence-chain.md uses the counts of the frozen rule.
// Python reads \b, \d, \s and \w with Unicode classes and Go reads them as ASCII.
// The two differ only when a non-ASCII letter, digit or space touches a match.

var (
	testRunner = regexp.MustCompile(`(?:^|[;&|\n]\s*)\s*(?:python[\d.]*\s+(?:-m\s+)?)?` +
		`(?:pytest\b|unittest\b|(?:\S*/)?(?:test_[\w.-]+|[\w.-]+_test)\.py\b|` +
		`go\s+test\b|cargo\s+test\b|(?:npm|make)\s+test\b|(?:diff|cmp)\s)|` +
		`(?:^|[;\n])\s*assert\s`)
	runsProgram = regexp.MustCompile(`(?:^|[\s;&|(])(?:(?:python[\d.]*|node|bash|sh|ruby|perl|php|deno|bun|go run)\b|\./)`)
	manualCheck = regexp.MustCompile(`(?i)#[^\n]*\b(?:expected|expect|should be|should return)\b|(?:^|[\s;"'])assert\s`)
	testReport  = regexp.MustCompile(`(?im)\btests?(?: cases?)? (?:passed|failed)\b|\b\d+ (?:passed|failed)\b|AssertionError|^\s*assert\s|` +
		`^Test(?: case)? #?\d+\b|\bexpected\b[^\n]*\bgot\b`)
	upperCaseReport = regexp.MustCompile(`(?m)^(?:PASS|FAIL)(?:ED)?\b|^OK$|[✓✗✔✘]`)

	variables = regexp.MustCompile(`(^|[;&|(\n]\s*)(?:\w+=(?:'[^']*'|"[^"]*"|[^\s'";&|])*[ \t]+)+`)

	// shellPart finds the text that does not split a command line (the start of a here-document, quotes,
	// redirections and &&) and, in the last group, the text that does.
	shellPart = regexp.MustCompile(`(?s)<<-?\s*(?:'(\w+)'|"(\w+)"|(\w+))|'[^']*'|"(?:\\.|[^"\\])*"|[<>]&|&>|&&|(\|\||[;|&\n])`)
)

// TestSign gives the sign that shows that a shell command is a test: "runner", "expected value" or
// "test report". It gives "" when the command and its result show no test.
func TestSign(command, result string) string {
	if testRunner.MatchString(command) {
		return "runner"
	}
	if !runsProgram.MatchString(command) {
		return ""
	}
	if manualCheck.MatchString(command) {
		return "expected value"
	}
	if testReport.MatchString(result) || upperCaseReport.MatchString(result) {
		return "test report"
	}
	return ""
}

// WithoutVariables removes the variables before each program name, for example PYTHONPATH=. before pytest.
func WithoutVariables(command string) string {
	return variables.ReplaceAllString(command, "$1")
}

// LastCommand gives the part of a command line that sets its exit status: the part after the last
// ";", "|", "||", "&" or new line. Text in quotes and in a here-document does not split the line.
func LastCommand(command string) string {
	command = strings.TrimSpace(command)
	last, at := 0, 0 // The start of the last part, and the place that the search has reached.
	for {
		rest := command[at:]
		found := shellPart.FindStringSubmatchIndex(rest)
		if found == nil {
			return command[last:]
		}
		groups := shellPart.FindStringSubmatch(rest)
		start, end := at+found[0], at+found[1]
		at = end
		if groups[4] != "" {
			last = end
		} else if word := groups[1] + groups[2] + groups[3]; word != "" {
			closing := regexp.MustCompile(`\n\s*` + word + `\b`).FindStringIndex(command[end:])
			if closing == nil {
				at = start + len("<<") // Not a here-document.
			} else {
				at = end + closing[1]
			}
		}
	}
}
