package verifier

import "testing"

// The cases of self_check() in scripts/research/client_results.py that read success,
// and shell results that the Python reading gives the results below for.
func TestSuccessReadingMatchesThePythonCopy(t *testing.T) {
	if Succeeded(`{"error":{"message":"missing"}}`, false) {
		t.Error("an error object is a success")
	}
	for text, want := range map[string]string{"2 passed": "pass", "FAILED": "fail", "": "unknown"} {
		if got := testOutcome(text); got != want {
			t.Errorf("testOutcome(%q) = %q, want %q", text, got, want)
		}
	}
	for text, want := range map[string]bool{
		"Traceback (most recent call last):\n  File x": false,
		"bash: foo: command not found":                 false,
		"command exited with code 2":                   false,
		"FAILED test_a.py::test_x":                     false,
		"1 failed, 2 passed":                           false,
		"3 passed in 0.1s":                             true,
		"ran 2 FAILED":                                 true,
		"hello":                                        true,
	} {
		if got := Succeeded(text, true); got != want {
			t.Errorf("shell result %q: got %v, want %v", text, got, want)
		}
	}
	for text, want := range map[string]bool{`{"error":{}}`: false, `{"error":null}`: true, "Wrote file successfully.": true} {
		if got := Succeeded(text, false); got != want {
			t.Errorf("change result %q: got %v, want %v", text, got, want)
		}
	}
}
