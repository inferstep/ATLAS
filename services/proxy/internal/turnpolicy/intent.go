package turnpolicy

import "strings"

// fixIntentWords tracks vocabulary that signals "the user wants
// something repaired or verified." Reused by the verification gate
// to decide when "done" needs a build/test/run before it passes.
// Kept in sync with ClassifyAgentTier's fix-intent list.
var fixIntentWords = []string{
	"fix", "broken", "doesn't work", "doesn't", "does not work", "does not",
	"not working", "isn't working", "isn't", "is not", "aren't", "wasn't",
	"didn't", "won't", "can't", "bug", "issue", "problem", "error",
	"failed", "fails", "failing", "incorrect", "wrong", "verify",
	"render", "renders", "rendering", "load", "loads", "loading",
}

// IsExplainOnlyMessage reports an explicit "tell me, do not touch it"
// instruction: an explain/describe request paired with a no-edit directive.
//
// Position-based negation cannot catch this. In "…whether it is actually a
// bug. Do not change the code." the intent word comes BEFORE the directive,
// so a backward scan finds nothing — yet the instruction plainly governs the
// whole message. Measured: that prompt classified T2, ran the V3 pipeline,
// and wrote to files the user had just asked it to leave alone.
//
// Both halves are required. "fix the bug but don't change the public API" has
// the directive and is still real work; without the explain half it stays
// action intent.
func IsExplainOnlyMessage(lower string) bool {
	explain := false
	for _, w := range []string{"explain", "describe", "walk me through",
		"what does", "what is", "how does", "why does", "tell me"} {
		if strings.Contains(lower, w) {
			explain = true
			break
		}
	}
	if !explain {
		return false
	}
	for _, d := range []string{
		"do not change", "don't change", "dont change",
		"do not edit", "don't edit", "dont edit",
		"do not modify", "don't modify", "dont modify",
		"do not write", "don't write",
		// "fix" completes the set: the list already carries change/edit/
		// modify/write, and a user who says "tell me what is wrong -- do not
		// fix it yet" has forbidden mutation exactly as plainly. Measured: a
		// benchmark question carrying this phrasing was classified as work and
		// edited the fixture it was told to leave alone, twice.
		"do not fix", "don't fix", "dont fix",
		"without changing", "without editing", "without modifying",
		"no code changes", "just explain", "only explain", "explain only",
	} {
		if strings.Contains(lower, d) {
			return true
		}
	}
	return false
}

// IsFixIntentMessage returns true when the user prompt looks like a
// repair/verification request. The verification gate uses this to
// decide whether `done` requires a real verification step. Pure
// feature requests ("add a logout button") don't trip the gate —
// adding code doesn't always need a curl/test to declare done.
func IsFixIntentMessage(msg string) bool {
	lower := strings.ToLower(msg)
	if IsExplainOnlyMessage(lower) {
		return false
	}
	for _, w := range fixIntentWords {
		idx := 0
		for {
			i := strings.Index(lower[idx:], w)
			if i < 0 {
				break
			}
			at := idx + i
			// Same negation rule as IsActionIntentMessage: "explain whether
			// it is a bug, do not change the code" is a question about a
			// defect, not a request to repair one, and reading it as repair
			// intent handed it the write pipeline.
			if !negatedAt(lower, at) {
				return true
			}
			idx = at + len(w)
		}
	}
	return false
}

// actionIntentWords tracks verbs that signal "the user wants something
// CREATED, MODIFIED, or REPLACED on disk." Distinct from
// fixIntentWords (which is about repair/verification) — these match
// feature-build prompts where the model must emit a write_file /
// edit_file / structural_edit / delete_file before `done` is honest.
//
// May 10 2026 false-success case that motivated this: prompt was
// "Rewrite templates/dashboard.html to display a clean SaaS-style
// metrics dashboard..." Model spent 6 turns starting servers and
// curling the placeholder, never edited anything, declared `done`.
// The fix-intent gate didn't fire because "rewrite" isn't a
// fix-intent word — but it IS clearly an action-intent word that
// should have required a productive write.
var actionIntentWords = []string{
	"rewrite", "rewriting", "rewritten",
	"create", "creates", "creating", "created",
	"add", "adds", "adding", "added",
	"implement", "implements", "implementing", "implemented",
	"build", "builds", "building", "built",
	"write", "writes", "writing", "wrote",
	"refactor", "refactors", "refactoring", "refactored",
	"replace", "replaces", "replacing", "replaced",
	"update", "updates", "updating", "updated",
	"modify", "modifies", "modifying", "modified",
	"change", "changes", "changing", "changed",
	"make a", "make the", "make it",
	"convert", "converts", "converting", "converted",
	"redesign", "redesigning", "redesigned",
}

// IsActionIntentMessage returns true when the prompt clearly asks
// for a state change on disk (create/rewrite/refactor/etc.). The
// done-without-action gate uses this to bounce a `done` that wasn't
// preceded by any productive write — which would otherwise pass
// through silently because the fix-intent gate ignores feature work.
func IsActionIntentMessage(msg string) bool {
	lower := strings.ToLower(msg)
	if IsExplainOnlyMessage(lower) {
		return false
	}
	for _, w := range actionIntentWords {
		idx := 0
		for {
			i := strings.Index(lower[idx:], w)
			if i < 0 {
				break
			}
			at := idx + i
			if !negatedAt(lower, at) {
				return true
			}
			idx = at + len(w)
		}
	}
	return false
}

// negatedAt reports whether the action word at `at` is inside a negation —
// "do not change any code", "without editing", "no need to fix it".
//
// A plain substring scan reads "do not change any code" as a request to
// change code, so a question carrying that clause was classified T2 and got
// the whole write pipeline. Measured: the identical question scored T0
// without the clause and T2 with it, and the T2 run edited files the user had
// explicitly asked it to leave alone. Telling ATLAS not to touch anything
// made it more likely to.
//
// Scans a short window back rather than parsing: the negation always sits
// within a few words in the phrasings people actually use, and a wider window
// would start swallowing unrelated clauses ("I fixed the parser, now don't
// worry about X" must still read as action intent).
func negatedAt(lower string, at int) bool {
	const window = 24
	start := at - window
	if start < 0 {
		start = 0
	}
	before := lower[start:at]
	for _, neg := range []string{
		"do not ", "don't ", "dont ", "never ", "without ",
		"no need to ", "rather than ", "instead of ", "avoid ",
	} {
		if strings.Contains(before, neg) {
			return true
		}
	}
	return false
}
