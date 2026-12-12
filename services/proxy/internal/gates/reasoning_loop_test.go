package gates

import (
	"encoding/json"
	"io"
	"os"
	"strings"
	"testing"
	"unicode/utf8"
)

// A made loop: one opening sentence, then one sentence 60 times.
var madeReasoningLoop = "I must find the wrong value. " + strings.Repeat("The value is wrong, so I check the next value again. ", 60)

// firstReasoningFire gives the text to the gate one word at a time.
// It returns the number of the first word that fires, or zero when the text finishes.
func firstReasoningFire(gate *LoopGate, text string) int {
	for i, word := range strings.SplitAfter(text, " ") {
		if gate.CheckReasoning(word) != nil {
			return i + 1
		}
	}
	return 0
}

func TestReasoningLoopFiresOnlyWithItsSwitch(t *testing.T) {
	words := len(strings.Fields(madeReasoningLoop))

	on := firstReasoningFire(&LoopGate{Reasoning: true}, madeReasoningLoop)
	off := firstReasoningFire(&LoopGate{Reasoning: false}, madeReasoningLoop)
	onlyLoopChecks := firstReasoningFire(&LoopGate{Enabled: true}, madeReasoningLoop)

	if on == 0 || on >= words {
		t.Fatalf("with the switch on, the check fired at word %d of %d", on, words)
	}
	if off != 0 || onlyLoopChecks != 0 {
		t.Fatalf("with the switch off, the check fired at word %d, and at word %d with LoopChecks on", off, onlyLoopChecks)
	}
}

func TestReasoningLoopFailure(t *testing.T) {
	gate := LoopGate{Reasoning: true}

	failure := gate.CheckReasoning(madeReasoningLoop)

	if failure == nil || failure.Check != "loop" || failure.Reason != "reasoning text repeats" {
		t.Fatalf("got the failure %+v", failure)
	}
}

func TestReasoningCheckPassesHealthyText(t *testing.T) {
	healthy, err := os.ReadFile("testdata/loops/README.md")
	if err != nil || utf8.RuneCount(healthy) < 4000 {
		t.Fatalf("the healthy text has %d characters: %v", utf8.RuneCount(healthy), err)
	}

	fire := firstReasoningFire(&LoopGate{Reasoning: true}, string(healthy))

	if fire != 0 {
		t.Fatalf("the check fired on healthy text at word %d", fire)
	}
}

func TestReasoningCheckSkipsShortText(t *testing.T) {
	short := strings.Repeat("again ", 33) // 198 characters
	long := strings.Repeat("again ", 34)  // 204 characters

	shortFire := firstReasoningFire(&LoopGate{Reasoning: true}, short)
	longFire := firstReasoningFire(&LoopGate{Reasoning: true}, long)

	if shortFire != 0 || longFire != 34 {
		t.Fatalf("the check fired at word %d of the short text and at word %d of the long text", shortFire, longFire)
	}
}

// The values of count_repeats in scripts/research/loop_text_check.py for the same texts.
func TestCountRepeatsCountsAsThePythonCheck(t *testing.T) {
	if n := countRepeats("a b c d a b c d"); n != 1 {
		t.Fatalf("got %d repeats, want 1", n)
	}
	if n := countRepeats("a b c d\x1ca b c d e"); n != 1 {
		t.Fatalf("got %d repeats with a Python separator, want 1", n)
	}
}

func BenchmarkReasoningFragment(b *testing.B) {
	healthy, err := os.ReadFile("testdata/loops/README.md")
	if err != nil {
		b.Fatal(err)
	}
	words := strings.SplitAfter(string(healthy), " ")
	gate := LoopGate{Reasoning: true}
	for i := 0; b.Loop(); i++ {
		gate.CheckReasoning(words[i%len(words)])
	}
}

// One reply of the private rows file that scripts/research/reasoning_loop_port.py writes.
type portRow struct {
	Split      string
	Kind       string // healthy, visible, read or silent
	Generated  int
	Waste      int
	Parts      []string
	PythonFire int `json:"python_fire"` // The number of the part where the Python check fires. Zero: no fire.
}

// portCounts holds the counts of one split by name, as summarize in scripts/research/reasoning_loop_fit.py.
type portCounts map[string]int

// add counts one reply. A fire at or before the loop start is early and saves nothing.
// A found loop saves the generated tokens after the fire.
func (counts portCounts) add(row portRow, fire int) {
	if fire != row.PythonFire {
		counts["fire differs from Python"]++
	}
	fired := 0
	if fire > 0 {
		fired = 1
	}
	switch row.Kind {
	case "healthy":
		counts["healthy replies"]++
		counts["healthy fires"] += fired
	case "silent":
		counts["silent loops"]++
		counts["silent fires"] += fired
	default:
		result := "missed"
		if fire > row.Generated-row.Waste {
			result = "found"
			counts["saved"] += row.Generated - fire
		} else if fire > 0 {
			result = "early"
		}
		counts[row.Kind+" loops"]++
		counts[row.Kind+" "+result]++
		counts["waste"] += row.Waste
	}
}

// The port check of docs/reports/4.0/reasoning-loop-check-port.md. It prints counts only.
func TestReasoningLoopPort(t *testing.T) {
	path := os.Getenv("ATLAS_REASONING_LOOP_ROWS")
	if path == "" {
		t.Skip("ATLAS_REASONING_LOOP_ROWS names no rows file")
	}
	file, err := os.Open(path)
	if err != nil {
		t.Fatal(err)
	}
	defer file.Close()
	splits := map[string]portCounts{"fit": {}, "test": {}}
	rows := json.NewDecoder(file)
	for {
		var row portRow
		if err := rows.Decode(&row); err == io.EOF {
			break
		} else if err != nil || splits[row.Split] == nil {
			t.Fatalf("unreadable row: %v", err)
		}
		gate := LoopGate{Reasoning: true}
		fire := 0
		for i, part := range row.Parts {
			if gate.CheckReasoning(part) != nil {
				fire = i + 1
				break
			}
		}
		splits[row.Split].add(row, fire)
	}
	for _, split := range []string{"fit", "test"} {
		logPortCounts(t, split, splits[split])
	}
	test := splits["test"]
	t.Logf("line 1, fires on 1.0 %% or less of the healthy replies: %t", 100*test["healthy fires"] <= test["healthy replies"])
	t.Logf("line 2, the found loops save 50 %% or more of the waste: %t", 100*test["saved"] >= 50*test["waste"])
}

func logPortCounts(t *testing.T, split string, c portCounts) {
	t.Logf("%s split: healthy fires %d of %d (%.2f %%)", split, c["healthy fires"], c["healthy replies"],
		100*float64(c["healthy fires"])/float64(c["healthy replies"]))
	for _, kind := range []string{"visible", "read"} {
		t.Logf("%s split: %s loops %d, early %d, found %d, missed %d", split, kind,
			c[kind+" loops"], c[kind+" early"], c[kind+" found"], c[kind+" missed"])
	}
	t.Logf("%s split: waste %d, saved %d (%.2f %%)", split, c["waste"], c["saved"], 100*float64(c["saved"])/float64(c["waste"]))
	t.Logf("%s split: silent fires %d of %d (side count)", split, c["silent fires"], c["silent loops"])
	t.Logf("%s split: rows where the Go first fire is not the Python first fire: %d", split, c["fire differs from Python"])
}
