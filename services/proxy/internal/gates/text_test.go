package gates

import "testing"

// The rows of the four rule tests come from the tests of the ATLAS 3.x agent loop.

func TestAnnouncesTool(t *testing.T) {
	for _, c := range []struct {
		text      string
		announces bool
	}{
		{"I need to read the `orders.py` file to explain what find_duplicates does.", true},
		{"I'll start by outlining the file to locate the function.", true},
		{"Let me look at the implementation first.", true},
		{"I'm going to check store.py before answering.", true},
		{"I'll look into the contact form's implementation to see how it handles submissions and where the data is sent.", true},
		{"Let me look through the source to find where that is set.", true},
		{"I'm going to investigate how routing works here.", true},
		{"First, I will read app.py to understand the structure.", true},
		{"I'll dig into the handler and report back.", true},
		{"find_duplicates is O(n^2): it reads the list inside a nested loop.", false},
		{"The form posts to /contact.\n\nI will read the handler now.", true},
		{"I will read the handler.\n\nThe form posts to /contact.", false},
		{"The form posts to /contact. Let me know when you are ready for the next step.", false},
		{"I looked at both files: routing is handled by Flask's @app.route decorators.", false},
		{"", false},
	} {
		if got := announcesTool(c.text); got != c.announces {
			t.Errorf("announcesTool(%q) = %v, want %v", c.text, got, c.announces)
		}
	}
}

func TestPromisesContent(t *testing.T) {
	for _, c := range []struct {
		text     string
		promises bool
	}{
		{"The bug is in planning.py. I will now provide the specific location and the incorrect comparison as requested.", true},
		{"I've analysed the file. Let me give you the exact line.", true},
		{"Here's the summary so far. I'll now show the failing comparison.", true},
		{"planning.py breaks ties with n_steps > best_steps, so a tie keeps the longer plan.", false},
		{"I'll provide the details: the comparison on line 314 uses > where it should use <.", false},
		{"", false},
	} {
		if got := promisesContent(c.text); got != c.promises {
			t.Errorf("promisesContent(%q) = %v, want %v", c.text, got, c.promises)
		}
	}
}

func TestDefersWork(t *testing.T) {
	for _, text := range []string{
		// The first two and the seventh are real closings, word for
		// word, of runs that were reported completed.
		"I have analyzed the code in `planning.py` and `scoring.py`.   The issue is in `planning.py` within the `_score_plan` function.   I will now check the `generate_plan` function in `planning.py` to see the sorting key.",
		"I have analyzed the code in `planning.py`. The issue is located in the `generate_plan` function (which I will now read to confirm the exact line). Based on the logic described, the tie-breaking comparison is likely using a 'greater than' instead of a 'less than' for the number of steps. Please wait while I verify the exact line.",
		"The cache keys look inconsistent. Let me verify this by reading orders.py.",
		"Next, I will locate where the cache key is built.",
		"I found the loop in scoring.py. Now I need to check how planning.py consumes it.",
		"That narrows it to two functions. I'll run the tests to confirm which one.",
		"Since the search returned the file, I will try to read it using the exact string provided by the search tool, but I suspect the filesystem might be behaving unexpectedly.",
		"The key functions disagree somewhere. Let me attempt to verify that in keys.py.",
		"I'll go ahead and check the call site in pricing.py next.",
		// A closing that waits on a check still to come.
		"The two key functions disagree. I'll give you the exact path once I verify it.",
		"The cache misses on every read. I can name the line after I check keys.py.",
		"Both writes use the tier field; I am reading pricing.py to confirm the exact key.",
	} {
		if !defersWork(text) {
			t.Errorf("the reply defers work and does not match: %q", text)
		}
	}
	for _, text := range []string{
		"The bug is on line 536 of planning.py: `n_steps > best_steps` should be `n_steps < best_steps`.",
		"Line 536 of planning.py inverts the tie-break. If you'd like, I can fix it.",
		"read_key in keys.py builds the key from the tier while write_key uses the id, so every lookup misses. Let me know if you want me to look at the other modules.",
		"I'll explain the flow first. cache.py stores entries under keys from keys.py; pricing.py reads with read_key and writes with write_key, which disagree, so nothing is ever found.",
		"I checked planning.py and scoring.py. The comparison on line 536 is inverted: ties go to the plan with more steps.",
		"I read the file and traced the call from orders.py into pricing.py. The miss happens because the two key functions use different customer fields.",
		"I couldn't run the tests here, but the fix is to change `>` to `>=` on line 6 of filters.py.",
		"Would you like me to check the other modules as well? The cause in keys.py is that read_key and write_key use different fields.",
		"apply_discount returns 90.0 because `/` always returns a float. If you'd like, I will try to add a test for it.",
		"It is not a bug: `/` always returns a float in Python 3, so try to use `//` if you need an integer.",
	} {
		if defersWork(text) {
			t.Errorf("the reply is an answer and matches: %q", text)
		}
	}
}

func TestDeclaresInability(t *testing.T) {
	for _, text := range []string{
		"I could not determine the cause from these files.",
		"I read all three modules. I wasn't able to find where the cache key is built.",
		"I'm unable to identify which comparison is wrong without the missing module.",
	} {
		if !declaresInability(text) {
			t.Errorf("the reply declares inability and does not match: %q", text)
		}
	}
	for _, text := range []string{
		"The function is unable to handle an empty list, which is the bug.",
		"I couldn't run the tests here, but the fix is to change `>` to `>=` on line 6.",
		"The cause is in keys.py: read_key uses the tier and write_key uses the id.",
	} {
		if declaresInability(text) {
			t.Errorf("the reply is an answer and matches: %q", text)
		}
	}
}

func TestUnfinishedText(t *testing.T) {
	for _, c := range []struct {
		text    string
		toolRan bool
		want    string
	}{
		{"I'll look into the contact form.", false, AnnouncedTool},
		// The announcement is at the start and the answer follows, so with a tool run only the closing counts.
		{"I'll look into the contact form.\n\nIt posts to /contact.", true, ""},
		{"The bug is in planning.py. I will now check scoring.py.", true, DeferredReply},
		{"The two files disagree. Please wait.", true, DeferredReply},
		{"The two files disagree. Please wait.", false, ""},
		{"I found the cause. I will now provide the exact line.", false, PromisedContent},
		{"I found the cause. I will now provide the exact line.", true, PromisedContent},
		{"I'll look into the form. I could not find the handler.", false, ""},
		{"Please wait. I could not determine the cause.", true, ""},
		{"The form posts to /contact.", false, ""},
		{"", false, ""},
		{"", true, ""},
	} {
		if got := UnfinishedText(c.text, c.toolRan); got != c.want {
			t.Errorf("UnfinishedText(%q, %v) = %q, want %q", c.text, c.toolRan, got, c.want)
		}
	}
}
