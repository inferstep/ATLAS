package gates

import (
	"compress/zlib"
	"strings"
	"unicode"
)

// The setting of the reasoning loop check. docs/reports/4.0/reasoning-loop-check-fit.md fitted it
// and tested it once on a held-out split.
const (
	reasoningTailChars   = 1000 // The check reads this many of the last characters (Unicode code points).
	reasoningRatioLimit  = 4.75 // UTF-8 bytes of the tail divided by the bytes of its zlib compression.
	reasoningRepeatLimit = 56   // Groups of reasoningGroupWords words that are also earlier in the tail.
)

const (
	reasoningMinChars   = 200 // The signals of a shorter text mean nothing.
	reasoningGroupWords = 4
)

// reasoningText is the reasoning of one candidate. Its definition is that of signals and
// count_repeats in scripts/research/loop_text_check.py.
type reasoningText struct {
	tail   []rune
	packer *zlib.Writer
}

// feed adds one fragment and reports whether the tail repeats.
func (t *reasoningText) feed(fragment string) bool {
	t.tail = append(t.tail, []rune(fragment)...)
	if len(t.tail) < reasoningMinChars {
		return false
	}
	if len(t.tail) > reasoningTailChars {
		t.tail = t.tail[:copy(t.tail, t.tail[len(t.tail)-reasoningTailChars:])]
	}
	tail := string(t.tail)
	return float64(len(tail)) >= reasoningRatioLimit*float64(t.packedLen(tail)) || countRepeats(tail) >= reasoningRepeatLimit
}

// byteCount counts the bytes that the compressor writes.
type byteCount int

func (n *byteCount) Write(p []byte) (int, error) {
	*n += byteCount(len(p))
	return len(p), nil
}

// packedLen returns the length of the zlib compression of the text. One compressor serves the candidate.
func (t *reasoningText) packedLen(text string) int {
	var n byteCount
	if t.packer == nil {
		t.packer = zlib.NewWriter(&n)
	} else {
		t.packer.Reset(&n)
	}
	// byteCount.Write gives no error, so the compressor gives none.
	_, _ = t.packer.Write([]byte(text))
	_ = t.packer.Close()
	return int(n)
}

// countRepeats counts the word groups of the text that are also earlier in the text.
func countRepeats(text string) int {
	words := strings.FieldsFunc(text, isPythonSpace)
	seen := make(map[[reasoningGroupWords]string]bool)
	repeats := 0
	for i := 0; i+reasoningGroupWords <= len(words); i++ {
		group := [reasoningGroupWords]string(words[i : i+reasoningGroupWords])
		if seen[group] {
			repeats++
		}
		seen[group] = true
	}
	return repeats
}

// Python's str.split also splits at the four separator control characters U+001C to U+001F.
func isPythonSpace(r rune) bool {
	return unicode.IsSpace(r) || ('\x1c' <= r && r <= '\x1f')
}
