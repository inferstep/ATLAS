package ledger

import (
	"path/filepath"
	"regexp"
	"slices"
	"strings"
)

// fileExtensions are the endings that make a word of the user a file name.
// Without this list, the module name shop.report and the version 3.5x are file names too.
var fileExtensions = strings.Fields(`.bash .c .cc .cfg .conf .cpp .cs .css .csv .go .h .hpp .htm .html .ini .ipynb .java .js
	.json .jsonl .jsx .kt .lock .md .mjs .php .proto .ps1 .py .pyi .rb .rs .rst .scala .scss .sh .sql .svelte .swift .toml
	.ts .tsv .tsx .txt .vue .xml .yaml .yml`)

var (
	// pathWord finds a word that can be a path, with the character before it and the character after it.
	pathWord = regexp.MustCompile(`(^|[^\pL\pN_./~@+-])([\pL\pN_./~@+-]+)`)

	// sentenceEnd does not match the dot in a file name.
	sentenceEnd = regexp.MustCompile(`[.!?](?:\s+|$)|\n\s*\n|\n\s*(?:[-*]|\d+\.)\s`)
	// testRequest finds an instruction to run or to write a test. At most four words are between the verb and the test.
	testRequest = regexp.MustCompile("(?i)\\b(?:run|rerun|re-run|execute|add|write|ensure|make sure|verify|check)\\s+" +
		"(?:[\\w'-]+\\s+){0,4}[`\"']?(?:pytest|unittest|(?:python3? -m |go |npm |npm run |cargo )?tests?|" +
		"python3? -m (?:pytest|unittest))\\b")
	// markerWord finds a word that a rule for the complete session often has.
	markerWord = regexp.MustCompile(`(?i)\b(?:always|never|from now on|do not|don['’]t|each time|every time)\b`)
	negation   = regexp.MustCompile(`(?i)\b(?:not|never|without|cannot)\b|n't\b`)
)

// namedFiles gives each file name in a text of the user one time, in the order of the text.
// shortcut: a file with another ending, such as Makefile, gives nothing, and a product such as Node.js is a file.
// Change the rule when a recorded request shows that this matters.
func namedFiles(text string) []string {
	var files []string
	for _, match := range pathWord.FindAllStringSubmatchIndex(text, -1) {
		word := strings.TrimRight(text[match[4]:match[5]], ".")
		before, after := text[match[2]:match[3]], text[match[4]+len(word):]
		switch {
		case strings.HasPrefix(word, "//"): // The part of a web address after "https:".
		case strings.ContainsAny(before, "*}>]") || strings.HasPrefix(after, "*"): // A part of a pattern: data/*.csv.
		case strings.HasPrefix(after, "("): // A call: response.json().
		case filepath.Base(word) == filepath.Ext(word): // An ending alone: .csv.
		case slices.Contains(fileExtensions, filepath.Ext(word)) && !slices.Contains(files, filepath.Clean(word)):
			files = append(files, filepath.Clean(word))
		}
	}
	return files
}

// asksForTest tells if a sentence of the user asks to run or to write a test.
func asksForTest(text string) bool {
	for _, sentence := range sentenceEnd.Split(text, -1) {
		request := testRequest.FindStringIndex(sentence)
		if request != nil && !negation.MatchString(sentence[:request[1]]) {
			return true
		}
	}
	return false
}

// MarkedSentences gives each sentence of a user text that has a marker word, word for word.
func MarkedSentences(text string) []string {
	var marked []string
	for _, sentence := range sentenceEnd.Split(text, -1) {
		if markerWord.MatchString(sentence) {
			marked = append(marked, strings.TrimSpace(sentence))
		}
	}
	return marked
}
