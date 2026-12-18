package termtext

import (
	"strings"
	"unicode"
)

// controlMark stands in for a control character in text from the proxy.
const controlMark = '\uFFFD'

// VisibleControls returns text from the proxy as the terminal should show it:
// each control character other than a newline or a tab becomes controlMark,
// so the text cannot move the cursor, change the window or start a terminal
// sequence; so does each direction mark, so the text cannot change the order
// in which a terminal shows it. A carriage return before a newline is dropped
// with no mark, because a Windows line ending is ordinary text.
func VisibleControls(s string) string {
	s = strings.ReplaceAll(s, "\r\n", "\n")
	return strings.Map(func(r rune) rune {
		if isMarked(r) {
			return controlMark
		}
		return r
	}, s)
}

// isMarked reports a character that text from the proxy may not bring to the
// terminal: a control character other than a newline or a tab, or a
// direction mark.
func isMarked(r rune) bool {
	return r != '\n' && r != '\t' && (unicode.IsControl(r) || isDirectionMark(r))
}

// isDirectionMark reports the Unicode marks that change the order of text on
// a terminal that shows right-to-left text: U+202A to U+202E, U+2066 to
// U+2069, and the single marks U+200E, U+200F and U+061C. Other format
// characters, such as the joiner inside an emoji, stay.
func isDirectionMark(r rune) bool {
	return (r >= 0x202A && r <= 0x202E) || (r >= 0x2066 && r <= 0x2069) ||
		r == 0x200E || r == 0x200F || r == 0x061C
}
