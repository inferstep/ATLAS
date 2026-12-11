package verifier

import (
	"encoding/json"
	"regexp"
	"strings"
)

// This file is a Go copy of succeeded() in scripts/research/client_results.py: the success rule
// that agreed with the reader on 199 of 200 client results (docs/reports/4.0/client-result-replay.md).
// The rule reads only change and shell results, so the branch for the execute tool is left out.
// Python reads \b, \d and \s with Unicode classes and Go reads them as ASCII.
// The two differ only when a non-ASCII letter, digit or space touches a match.

var (
	shellError = regexp.MustCompile(`(?mi)Traceback \(most recent call last\):|^(?:Assertion|Syntax|Indentation)Error\b|` +
		`(?:command not found|No such file or directory|Permission denied)(?:$|\n)|` +
		`^.*command exited with (?:non-zero status|code [1-9])`)
	testFailed = regexp.MustCompile(`(?m)^FAILED\b|^FAIL[:\s]|\b[1-9]\d* (?:failed|errors?)\b`)
	testPassed = regexp.MustCompile(`(?mi)\b[1-9]\d* passed\b|^OK$|^PASS\b|all (?:test cases|tests) passed`)
)

// succeeded reads a client result of a change tool (shell false) or of the shell tool (shell true).
func succeeded(text string, shell bool) bool {
	if errorResult(text) {
		return false
	}
	return !shell || (!shellError.MatchString(text) && testOutcome(text) != "fail")
}

// errorResult copies error_message(): the result is a JSON object whose "error" is an object.
func errorResult(text string) bool {
	if !strings.HasPrefix(text, "{") {
		return false
	}
	var value map[string]json.RawMessage
	if json.Unmarshal([]byte(text), &value) != nil {
		return false
	}
	var errorObject map[string]any
	return json.Unmarshal(value["error"], &errorObject) == nil && errorObject != nil
}

// testOutcome copies test_outcome(): "fail", "pass" or "unknown".
func testOutcome(text string) string {
	if errorResult(text) || shellError.MatchString(text) || testFailed.MatchString(text) {
		return "fail"
	}
	if testPassed.MatchString(text) {
		return "pass"
	}
	return "unknown"
}
