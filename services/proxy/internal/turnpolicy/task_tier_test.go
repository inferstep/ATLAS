package turnpolicy

import "testing"

func TestClassifyAgentTierTrivialChatStaysT0(t *testing.T) {
	for _, msg := range []string{
		"hi", "Hello", "hey", "thanks", "thank you", "ok", "yes", "no",
		"perfect", "got it", "cool", "bye",
	} {
		if got := ClassifyAgentTier(msg); got != Tier0Conversational {
			t.Errorf("ClassifyAgentTier(%q) = %v, want T0", msg, got)
		}
	}
}

func TestClassifyAgentTierEmptyOrSubFiveCharsStaysT0(t *testing.T) {
	for _, msg := range []string{"", " ", "  \n", "abc", "a"} {
		if got := ClassifyAgentTier(msg); got != Tier0Conversational {
			t.Errorf("ClassifyAgentTier(%q) = %v, want T0", msg, got)
		}
	}
}

func TestClassifyAgentTierRealTaskDefaultsToT2(t *testing.T) {
	// These were T1 under the old cascade — too quick a fall-through.
	// New rule: anything that isn't trivial chat is T2 minimum, so V3
	// has a chance to fire on every real task.
	t2Prompts := []string{
		"fix the issues in the flask web app",
		"why isn't this rendering",
		"add a button to the page",
		"the form submission is broken",
		"can you check what's wrong",
		"make a quick utility",
		"refactor this function",
		"remove the unused import",
	}
	for _, msg := range t2Prompts {
		if got := ClassifyAgentTier(msg); got < Tier2Medium {
			t.Errorf("ClassifyAgentTier(%q) = %v, want >= T2", msg, got)
		}
	}
}

func TestClassifyAgentTierMultiComponentIsTreatedAsWork(t *testing.T) {
	// This asserted Tier3Hard when ClassifyAgentTier had a multi-component
	// branch. That branch was removed because T3 was indistinguishable from
	// T2 at every consumer: TierMaxTurns leaves T1/T2/T3 uncapped alike,
	// shouldGeneratePlan tests only Tier0Conversational, and v3-service
	// reads the tier into a log line without branching on it. The contract
	// that actually holds is that these are work, not chat.
	workPrompts := []string{
		"build a full application with frontend and backend authentication",
		"set up middleware, database, and authentication for the api",
	}
	for _, msg := range workPrompts {
		if ClassifyAgentTier(msg) == Tier0Conversational {
			t.Errorf("ClassifyAgentTier(%q) = T0 — a multi-component build must not be capped at 5 turns", msg)
		}
	}
}

// The 2026-07-21 dogfooding regression. This message names no file, matches
// no task-verb list, and is not a question — it describes desired behaviour.
// Classified T0 it was capped at 5 turns and produced a zero-tool-call
// non-answer instead of an edit.
func TestClassifyAgentTierBehaviourDescriptionIsWork(t *testing.T) {
	msgs := []string{
		"the snake is still moving way too fast, please slow it down significantly",
		"the sidebar overlaps the content on narrow screens",
		"it crashes when the list is empty",
	}
	for _, msg := range msgs {
		if ClassifyAgentTier(msg) == Tier0Conversational {
			t.Errorf("ClassifyAgentTier(%q) = T0 — describing broken behaviour is a task; "+
				"absence of a recognized task word is not evidence of chat", msg)
		}
	}
}

func TestClassifyAgentTierGreetingsAndQuestionsAreConversational(t *testing.T) {
	for _, msg := range []string{"hi", "thanks", "ok", "yep", "  hello  "} {
		if got := ClassifyAgentTier(msg); got != Tier0Conversational {
			t.Errorf("ClassifyAgentTier(%q) = %v, want T0", msg, got)
		}
	}
	for _, msg := range []string{
		"why does the game store direction as a string",
		"what does the verifier actually score here",
		"is the sandbox mounted read-only?",
	} {
		if got := ClassifyAgentTier(msg); got != Tier0Conversational {
			t.Errorf("ClassifyAgentTier(%q) = %v, want T0 (question shape)", msg, got)
		}
	}
}

// A question that is also a request must be treated as the request.
func TestClassifyAgentTierTaskWinsOverQuestionShape(t *testing.T) {
	for _, msg := range []string{
		"can you fix the login bug?",
		"could you add a logout button to the navbar?",
		"why is it broken - can you repair the parser?",
	} {
		if got := ClassifyAgentTier(msg); got != Tier2Medium {
			t.Errorf("ClassifyAgentTier(%q) = %v, want T2 — task intent outranks question shape", msg, got)
		}
	}
}

// A conversationally-phrased BUILD request must not be misread as a question
// and capped at the conversational tier. The lost-and-found acceptance prompt
// (2026-09-15) described item fields as "(what it is, where it was found)";
// the ", where" relative clause tripped the question heuristic, so a full
// web-app build was classified T0 chat, capped at 12 turns, and never
// finished. A relative clause keeps subject-verb order; only an inverted
// clause ("what DOES x do") is a question.
func TestClassifyAgentTierDescriptiveWhClauseIsNotAQuestion(t *testing.T) {
	build := "our school office gets buried in lost property. i want a simple web " +
		"page where a staff member can post an item (what it is, where it was found) " +
		"and later, when someone comes for it, mark it as claimed with the claimants " +
		"name so it drops off the open list onto a claimed list. it needs to keep " +
		"working after the office pc restarts. python please, and put how to run it in a readme"
	if IsQuestionMessage(build) {
		t.Errorf("a descriptive field list (what it is, where it was found) must not read as a question")
	}
	if ClassifyAgentTier(build) == Tier0Conversational {
		t.Errorf("ClassifyAgentTier = T0 — a web-app build must not be capped at the conversational tier")
	}
	// Inversion is still a question, with or without a '?'. The clause opener
	// is the wh-word immediately after ", " or ". ".
	for _, q := range []string{
		"In orders.py, what does find_duplicates do",
		"the config loads. where is it read from",
		"looks fine. how do I run the tests",
	} {
		if !IsQuestionMessage(q) {
			t.Errorf("inverted wh-clause must read as a question: %q", q)
		}
	}
	// Relative clauses are descriptive, not questions.
	for _, d := range []string{
		"save the row with what it is and where it came from",
		"log when it happened and who it belonged to",
	} {
		if IsQuestionMessage(d) {
			t.Errorf("relative clause must not read as a question: %q", d)
		}
	}
}

// Audit follow-up: a field list with PAST-tense wh-clauses must not read as a
// question either. Past auxiliaries were dropped from the inverted-question
// set, so "(what was lost, where were they found)" stays a build request.
func TestPastTenseFieldClauseIsNotAQuestion(t *testing.T) {
	for _, d := range []string{
		"log an incident: what was lost, where were they found, who did report it",
		"store what was returned and where it had been",
	} {
		if IsQuestionMessage(d) {
			t.Errorf("a past-tense field list must not read as a question: %q", d)
		}
	}
	// Present-tense and modal questions are still detected mid-message.
	for _, q := range []string{
		"In orders.py, what does find_duplicates do",
		"the config loads. how do I run it",
	} {
		if !IsQuestionMessage(q) {
			t.Errorf("present/modal inverted question must still be detected: %q", q)
		}
	}
}

// Work requests with no task verb were read as questions: a wh-word matched
// as a prefix ("Whole", "Whenever", "However"), a subordinate "When ..."
// clause, an imperative "Do ...", a mid-message "Do not ...", or a "?" in a
// URL. Classified T0, the run was capped and never planned, and for a client
// that sends no contract the action gate never armed.
func TestVerblessWorkIsNotAQuestion(t *testing.T) {
	for _, msg := range []string{
		"Whole-number inputs should be rejected by the parser in calc.py",
		"Whenever a user submits the form, store the entry in entries.json",
		"Whatever port is free, serve the site on it with a small Flask app",
		"However you structure it, the CLI in tool.py needs a --verbose flag",
		"Whichever sorting approach you pick, the rows in report.py need ordering by date",
		"When the timer hits zero the page in index.html should flash red",
		"Do the same thing for the /users route",
		"solve.py should print the total of input.txt. Do not hardcode the answer.",
		"The endpoint at /api/items?page=2 returns nothing when the list is empty",
		"the pattern `a?b` in parse.py matches too much",
	} {
		if ClassifyAgentTier(msg) == Tier0Conversational {
			t.Errorf("ClassifyAgentTier(%q) = T0, want a work tier", msg)
		}
	}
}

// "who" followed by "is" reads as inverted, but only when "who" is a whole word.
func TestAWordThatOnlyStartsLikeAWhWordAsksNothing(t *testing.T) {
	if IsQuestionMessage("Run the lookup, whois the domain") {
		t.Error("the whois in a work request read as a question")
	}
	if !IsQuestionMessage("Run the lookup, who is the owner") {
		t.Error("a mid-message who is no longer reads as a question")
	}
}

// A "?" ends a clause only outside code and brackets, and a closing quote may
// follow it.
func TestAQuestionMarkEndsAClauseOnlyWhereItCan(t *testing.T) {
	for _, tc := range []struct {
		name, message string
		want          bool
	}{
		{"inside backticks", "the pattern `a? b` in parse.py matches too much", false},
		{"inside brackets", "add a field (optional? yes) to the form", false},
		{"before a closing double quote", `the page says "is this right?" at the top`, true},
		{"before a closing single quote", "the page says 'is this right?' at the top", true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			if got := hasClauseQuestionMark(tc.message); got != tc.want {
				t.Errorf("hasClauseQuestionMark(%q) = %v, want %v", tc.message, got, tc.want)
			}
		})
	}
}

// The questions stay questions.
func TestQuestionsStillClassifyAsQuestions(t *testing.T) {
	for _, msg := range []string{
		"why does the game store direction as a string",
		"what does the verifier actually score here",
		"what's the difference between run_command and run_background",
		"is the sandbox mounted read-only?",
		"When does the cache expire",
		"where is the config file read",
		"When did we switch to SQLite",
		"how is the retry delay computed",
		"who calls parse_config",
		"which file handles authentication",
		"Do you know which module owns the cache",
		"In orders.py, what does find_duplicates do",
		"what does find_duplicates do? Just explain.",
		"The docs mention a cache. Is it shared between sessions",
	} {
		if got := ClassifyAgentTier(msg); got != Tier0Conversational {
			t.Errorf("ClassifyAgentTier(%q) = %v, want T0", msg, got)
		}
	}
}
