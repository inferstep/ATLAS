package gates

import (
	"bufio"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

type loopRecording struct {
	Source           string
	Channel          string
	Tokens           []string
	TokensBeforeLoop *int `json:"tokens_before_loop"`
	RecordedTokens   int  `json:"recorded_tokens"`
}

// Return the first rejected original token, or zero when the stream finishes.
func replayLoop(tokens []string, channel string, enabled bool) int {
	gate := LoopGate{Enabled: enabled}
	for i, token := range tokens {
		delta := openai.Delta{Content: &token}
		if channel == "arguments" {
			delta = openai.Delta{ToolCalls: []openai.ToolCallDelta{
				{Index: 0, Function: &openai.FunctionDelta{Arguments: token}},
			}}
		}
		if gate.CheckDelta(delta) != nil {
			return i + 1
		}
	}
	return 0
}

func TestRecordedLoops(t *testing.T) {
	file, err := os.Open("testdata/loops/streams.jsonl")
	if err != nil {
		t.Fatal(err)
	}
	defer file.Close()
	rows := bufio.NewScanner(file)
	count := 0
	for rows.Scan() {
		var r loopRecording
		if err := json.Unmarshal(rows.Bytes(), &r); err != nil {
			t.Fatal(err)
		}
		count++
		t.Run(r.Source, r.checkStream)
	}
	if err := rows.Err(); err != nil || count != 6 {
		t.Fatalf("read %d recordings: %v", count, err)
	}
}

func (r loopRecording) checkStream(t *testing.T) {
	if off := replayLoop(r.Tokens, r.Channel, false); off != 0 {
		t.Fatalf("switch off cut token %d", off)
	}
	cut := replayLoop(r.Tokens, r.Channel, true)
	t.Logf("first rejected token %d of %d recorded (zero means no cut)", cut, r.RecordedTokens)
	if r.TokensBeforeLoop == nil {
		if cut != 0 {
			t.Fatalf("healthy stream cut at token %d", cut)
		}
	} else if cut <= *r.TokensBeforeLoop || cut >= r.RecordedTokens {
		t.Fatalf("cut %d, want after %d and before %d", cut, *r.TokensBeforeLoop, r.RecordedTokens)
	}
	joined := strings.Join(r.Tokens, "")
	reply := openai.AssistantReply{Content: &joined}
	if r.Channel == "arguments" {
		reply = openai.AssistantReply{ToolCalls: []openai.ToolCall{{Function: openai.FunctionCall{Arguments: joined}}}}
	}
	gate := LoopGate{Enabled: true}
	if (gate.CheckReply(reply) != nil) != (cut != 0) {
		t.Fatal("complete reply and streamed fragments gave different decisions")
	}
	for _, fragments := range [][]string{{joined}, strings.Split(joined, "")} {
		if (replayLoop(fragments, r.Channel, true) != 0) != (cut != 0) {
			t.Fatal("rechunking changed the decision")
		}
	}
}

// Healthy code repeats symbols, line shapes and test cases. Each control must finish as answer text
// and as the content argument of a tool call.
func TestHealthyRepetition(t *testing.T) {
	names, err := filepath.Glob("testdata/loops/healthy/*.txt")
	if err != nil || len(names) != 6 {
		t.Fatalf("found %d healthy controls: %v", len(names), err)
	}
	for _, name := range names {
		text, err := os.ReadFile(name)
		if err != nil {
			t.Fatal(err)
		}
		arguments, err := json.Marshal(map[string]string{"path": "example", "content": string(text)})
		if err != nil {
			t.Fatal(err)
		}
		if cut := replayLoop(strings.Split(string(text), ""), "answer", true); cut != 0 {
			t.Errorf("%s as answer text: cut at character %d", name, cut)
		}
		if cut := replayLoop(strings.Split(string(arguments), ""), "arguments", true); cut != 0 {
			t.Errorf("%s as tool arguments: cut at character %d", name, cut)
		}
	}
}

// A counting loop changes each number by the same step. Number data with one width is not cut.
func TestCounterStep(t *testing.T) {
	var counting, constant, data strings.Builder
	for i := range 200 {
		fmt.Fprintf(&counting, "id %d\n", 1000+3*i)
		fmt.Fprintf(&constant, "x=7,y=%d\n", 10+i)
		fmt.Fprintf(&data, "%d\n", 100+i*37%900)
	}
	for text, want := range map[string]bool{counting.String(): true, constant.String(): true, data.String(): false} {
		if repeatsCounter([]byte(text)) != want {
			t.Errorf("repeatsCounter(%q...) = %v", text[:12], !want)
		}
	}
}

// A loop can repeat a block of branches. Each copy here is 681 bytes, longer than the 64-byte unit of the repeat rule.
func TestLongRepeatedUnit(t *testing.T) {
	var unit strings.Builder
	for _, color := range []string{"red", "orange", "yellow", "green", "blue", "indigo", "violet", "black", "white", "gray", "brown", "pink"} {
		fmt.Fprintf(&unit, "\tcase %q:\n\t\treturn colorCode(%q, len(%q))\n", color, strings.ToUpper(color), color)
	}
	text := strings.Repeat(unit.String(), 4)
	arguments, err := json.Marshal(map[string]string{"path": "colors.go", "content": text})
	if err != nil {
		t.Fatal(err)
	}
	onset := unit.Len()
	for channel, stream := range map[string]string{"answer": text, "arguments": string(arguments)} {
		tokens := strings.Split(stream, "")
		r := loopRecording{Source: channel, Channel: channel, Tokens: tokens, TokensBeforeLoop: &onset, RecordedTokens: len(tokens)}
		t.Run(channel, r.checkStream)
	}
}

// A loop can repeat a block of several lines. Three copies of a block of at least 128 bytes stop the text
// before the copies fill the 2,048 bytes of the long-unit rule.
func TestRepeatedBlock(t *testing.T) {
	var unit strings.Builder
	for _, planet := range []string{"mercury", "venus", "earth", "mars", "jupiter", "saturn"} {
		fmt.Fprintf(&unit, "\tcase %q:\n\t\treturn orbitDays(%q, len(%q))\n", planet, strings.ToUpper(planet), planet)
	}
	block := unit.String() // 354 bytes
	equalLines := "first line\r\n" + strings.Repeat(strings.Repeat(":", 78)+"\r\n", 20) + "last line\r\n"
	onset := len(block)
	cases := []struct {
		name  string
		text  string
		onset *int // nil: the text must finish
	}{
		{"four copies of a block", strings.Repeat(block, 4), &onset},
		{"equal lines", equalLines, nil},
		{"two copies and other text", strings.Repeat(block, 2) + "\tdefault:\n\t\treturn 0\n\t}\n}\n", nil},
	}
	for _, c := range cases {
		arguments, err := json.Marshal(map[string]string{"path": "orbits.go", "content": c.text})
		if err != nil {
			t.Fatal(err)
		}
		for channel, stream := range map[string]string{"answer": c.text, "arguments": string(arguments)} {
			tokens := strings.Split(stream, "")
			r := loopRecording{Source: channel, Channel: channel, Tokens: tokens, TokensBeforeLoop: c.onset, RecordedTokens: len(tokens)}
			t.Run(c.name+" as "+channel, r.checkStream)
		}
	}
}

func TestLoopChannels(t *testing.T) {
	gate := LoopGate{Enabled: true}
	part := strings.Repeat("abcd", 32)
	delta := openai.Delta{Content: &part, ReasoningContent: strings.Repeat(part, 16),
		ToolCalls: []openai.ToolCallDelta{
			{Index: 1, Function: &openai.FunctionDelta{Arguments: part}},
			{Index: 0, Function: &openai.FunctionDelta{Arguments: part}},
		},
	}
	if err := gate.CheckDelta(delta); err != nil {
		t.Fatal(err)
	}
	if err := gate.CheckDelta(openai.Delta{ToolCalls: delta.ToolCalls[:1]}); err == nil || err.Reason != "arguments repeat in tool call 2" || err.Call != 2 {
		t.Fatalf("wrong repair reason: %v", err)
	}
}

// The archive driver verifies digests and labels, then supplies the same tokens to both arms.
func TestPrivateLoopReplay(t *testing.T) {
	dir := os.Getenv("ATLAS_LOOP_REPLAY")
	if dir == "" {
		t.Skip("private recordings were not requested")
	}
	input, err := os.Open(dir + "/streams.jsonl")
	if err != nil {
		t.Fatal(err)
	}
	defer input.Close()
	output, err := os.Create(dir + "/cuts.tsv")
	if err != nil {
		t.Fatal(err)
	}
	rows := bufio.NewScanner(input)
	rows.Buffer(make([]byte, 4096), 4<<20)
	for rows.Scan() {
		var r loopRecording
		if err := json.Unmarshal(rows.Bytes(), &r); err != nil {
			t.Fatal(err)
		}
		off := replayLoop(r.Tokens, r.Channel, false)
		on := replayLoop(r.Tokens, r.Channel, true)
		if _, err := fmt.Fprintf(output, "%s\t%d\t%d\n", r.Source, off, on); err != nil {
			t.Fatal(err)
		}
	}
	if err := output.Close(); err != nil {
		t.Fatal(err)
	}
	if err := rows.Err(); err != nil {
		t.Fatal(err)
	}
}
