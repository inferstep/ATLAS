package transcript

import "testing"

// Planted by scripts/canary.py for the canary pull request. Never merge it.
func TestCanaryMustFail(t *testing.T) {
	t.Fatal("canary: this transcript test fails on purpose")
}
