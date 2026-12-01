package turnpolicy

import "testing"

// A repair request: the verification gate asks for a passing run before done.
func TestIsFixIntentMessage(t *testing.T) {
	for _, c := range []struct {
		msg  string
		want bool
	}{
		{"fix the bug in app.py", true},
		{"the form submission is broken", true},
		{"why isn't this rendering", true},
		{"the page won't load", true},
		{"I'm getting an error", true},
		{"can you verify it works", true},
		{"add a logout button to the header", false},
		// No repair word: for this request only a red run arms the gate.
		{"build me a small API with a couple tests", false},
		{"the tests pass now, no need to fix anything", false},
	} {
		t.Run(c.msg, func(t *testing.T) {
			if got := IsFixIntentMessage(c.msg); got != c.want {
				t.Errorf("IsFixIntentMessage = %v, want %v", got, c.want)
			}
		})
	}
}

// A request to create or change something on disk: done needs a successful
// write first.
func TestIsActionIntentMessage(t *testing.T) {
	for _, c := range []struct {
		msg  string
		want bool
	}{
		{"rewrite templates/dashboard.html", true},
		{"Rewrite templates/dashboard.html to display a clean SaaS-style metrics dashboard", true},
		{"create a new flask blueprint", true},
		{"add a logout button to the header", true},
		{"implement a /health endpoint", true},
		{"build a metrics page", true},
		{"refactor app.py to use blueprints", true},
		{"replace the hero section with a new one", true},
		{"update the dashboard to show three KPI cards", true},
		{"modify the User model to track login_at", true},
		{"change the dashboard layout to flex", true},
		{"convert this to TypeScript", true},
		{"redesign templates/index.html for SaaS", true},
		{"thanks", false},
		{"what does this code do", false},
		{"explain the dashboard route", false},
		{"why isn't this working", false},
		// "remove" is in no word list; wantsStateChange covers it by what the run inspected.
		{"remove the debug logging from app.py", false},
		{"please explain this, do not change any code", false},
		{"the parser is fine, do not change it", false},
	} {
		t.Run(c.msg, func(t *testing.T) {
			if got := IsActionIntentMessage(c.msg); got != c.want {
				t.Errorf("IsActionIntentMessage = %v, want %v", got, c.want)
			}
		})
	}
}

// ClassifyAgentTier is in task_tier.go. These rows are the two rules of this file
// that it reads: an explain-only request is chat, and a negated clause in a
// real task does not make the task chat. The last two rows are task_tier.go's own
// rules: a question with no question mark, read by its opening words, is chat,
// and a bug report, which is neither task wording nor a question, is not.
func TestClassifyAgentTierReadsExplainOnlyAndNegation(t *testing.T) {
	for _, c := range []struct {
		msg  string
		chat bool
	}{
		{"In orders.py, what does find_duplicates do, and what is its time complexity? Just explain — do not change any code.", true},
		{"In orders.py, apply_discount(100, 10) returns 90.0 but a colleague says it should return 90. " +
			"Explain what is going on here and whether it is actually a bug. Do not change the code.", true},
		{"Explain how the retry logic works, without editing anything.", true},
		{"fix the parser but don't change the public API", false},
		{"refactor store.py without changing its behaviour", false},
		{"why does the game store direction as a string", true},
		{"the sidebar overlaps the content on narrow screens", false},
	} {
		t.Run(c.msg, func(t *testing.T) {
			if got := ClassifyAgentTier(c.msg); (got == Tier0Conversational) != c.chat {
				t.Errorf("ClassifyAgentTier = %v, want chat: %v", got, c.chat)
			}
		})
	}
}

// IsQuestionMessage is in task_tier.go.
func TestQuestionDetectedMidMessage(t *testing.T) {
	if !IsQuestionMessage("what does find_duplicates do? Just explain.") {
		t.Error("a question followed by a qualifier is still a question")
	}
	if !IsQuestionMessage("In orders.py, what does find_duplicates do") {
		t.Error("a question starter after a clause boundary must count")
	}
	if IsQuestionMessage("add a pause toggle to app.py") {
		t.Error("a plain instruction is not a question")
	}
}
