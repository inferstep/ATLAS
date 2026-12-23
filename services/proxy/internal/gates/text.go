package gates

import (
	"regexp"
	"slices"
	"strings"
)

// The checks of UnfinishedText.
const (
	PromisedContent = "promised_content"
	AnnouncedTool   = "announced_tool"
	DeferredReply   = "deferred_reply"
)

// UnfinishedText gives the name of the check that a final reply fails, or "" when the reply is an answer.
// text is the visible text of a reply with no tool call. toolRan tells if a tool ran since the last message of the user.
// A reply that says that the work could not be done is an answer.
// The rules come from the ATLAS 3.x agent loop (docs/reports/4.0/text-gates.md). They read English only.
func UnfinishedText(text string, toolRan bool) string {
	switch {
	case declaresInability(text):
		return ""
	case promisesContent(text):
		return PromisedContent
	case !toolRan && announcesTool(text):
		return AnnouncedTool
	case toolRan && defersWork(text):
		return DeferredReply
	}
	return ""
}

// promisesContent tells if the text ends with a promise of content that does not follow:
// "I will now provide the specific location."
// Digits, operators and backticks after the promise are a sign that the content follows in the same reply.
func promisesContent(text string) bool {
	lower := strings.ToLower(text)
	for _, phrase := range []string{
		"i will now provide", "i'll now provide", "i will now give",
		"i'll now give", "i will provide the", "i'll provide the",
		"let me provide the", "let me give you the", "i will now show",
		"i'll now show", "here is what i will", "i will now list",
	} {
		if at := strings.LastIndex(lower, phrase); at >= 0 {
			return !strings.ContainsAny(lower[at+len(phrase):], "0123456789`=<>+*/(){}[]")
		}
	}
	return false
}

// announcesTool tells if the closing of the text says in the first person that the model will look at something:
// "Let me look at the form."
// The verb must follow the subject closely, so "this function reads the file" does not match.
func announcesTool(text string) bool {
	end := closing(text)
	for _, subject := range []string{"i need to ", "i'll ", "i will ", "let me ", "i am going to ",
		"i'm going to ", "i should ", "first, i ", "next, i "} {
		at := strings.Index(end, subject)
		if at < 0 {
			continue
		}
		window := end[at:min(at+80, len(end))]
		for _, verb := range []string{"read", "look at", "look into", "look through", "look over",
			"open", "inspect", "examine", "outline", "check", "search", "list",
			"start by", "investigate", "dig into", "trace through", "review the", "take a look"} {
			if strings.Contains(window, verb) {
				return true
			}
		}
	}
	return false
}

// defersWork tells if the closing of the text names work that is not done: "I will now check the function."
func defersWork(text string) bool {
	end := closing(text)
	for _, waiting := range []string{
		"please wait", "one moment", "hold on", "stand by", "bear with me",
		"once i verify", "once i confirm", "once i check",
		"after i verify", "after i confirm", "after i check",
		"to confirm the exact", "to verify the exact",
	} {
		if strings.Contains(end, waiting) {
			return true
		}
	}
	for _, subject := range []string{"i will ", "i'll ", "let me ", "i need to ", "i'm going to ",
		"i am going to ", "next, i ", "now i ", "i am now ", "i'm now ", "which i will "} {
		afterSubject := strings.Split(end, subject)[1:]
		if slices.ContainsFunc(afterSubject, startsWithWork) {
			return true
		}
	}
	return false
}

// startsWithWork tells if the words after a subject name work: "check the function", "now try to read it".
func startsWithWork(words string) bool {
	words = leadIn.ReplaceAllString(words, "")
	for _, verb := range []string{"read", "look at", "look into", "open", "inspect", "examine", "outline",
		"check", "search", "investigate", "dig into", "trace", "review the", "take a look",
		"verify", "confirm", "run ", "test", "locate", "find ", "determine", "analyze",
		"analyse", "compare", "debug", "reproduce"} {
		if strings.HasPrefix(words, verb) {
			return true
		}
	}
	return false
}

// declaresInability tells if the closing of the text says that the model could not do what the user asked:
// "I could not determine the cause." A limit beside an answer does not match: "I couldn't run the tests, but the fix is ..."
func declaresInability(text string) bool {
	end := closing(text)
	for _, subject := range []string{"i could not ", "i couldn't ", "i was unable to ", "i am unable to ",
		"i'm unable to ", "i cannot ", "i can't ", "i was not able to ", "i wasn't able to ",
		"i am not able to ", "i'm not able to "} {
		if _, words, found := strings.Cut(end, subject); found && outcome.MatchString(words) {
			return true
		}
	}
	return false
}

var (
	sentence = regexp.MustCompile(`[^.!?\n]+(?:[.!?]+|$)`)
	offer    = regexp.MustCompile(`(?i)\blet me know\b|\bif you(?:'d| would)? (?:like|want|prefer)\b|\bwould you like\b|\bwant me to\b|\bshall i\b|\bhappy to\b|\bi can also\b`)
	leadIn   = regexp.MustCompile(`^(?:(?:now|first|next|then|try to|attempt to|try and|go ahead and) )+`)
	outcome  = regexp.MustCompile(`^(?:fully |reliably )?(?:determine|find|identify|locate|complete|finish|answer|figure out|work out|pin down|resolve|tell)`)
)

// closing gives the end of the text in lower case: its last paragraph, at most 320 bytes, without the offers to the user.
// "If you'd like, I can fix it" gives the next step to the user, so it leaves no work of the model undone.
func closing(text string) string {
	text = strings.TrimSpace(text)
	text = strings.TrimSpace(text[strings.LastIndex(text, "\n\n")+1:])
	text = text[max(0, len(text)-320):]
	var kept []string
	for _, s := range sentence.FindAllString(text, -1) {
		if !offer.MatchString(s) {
			kept = append(kept, s)
		}
	}
	return strings.ToLower(strings.Join(kept, " "))
}
