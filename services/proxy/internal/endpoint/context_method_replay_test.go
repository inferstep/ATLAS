package endpoint

import (
	"encoding/json"
	"maps"
	"path"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"testing"
)

var contextMethodLine = regexp.MustCompile(`outcome=sent sent=\d+ copies=\d+ copies_left_out=\d+ held_steps=\d+ cards=(\d+) cards_left_out=\d+ ` +
	`rules=(\d+) scope_left_out=\w+ regions=(\d+) regions_left_out=\d+ rank_us=\d+ names_missing=\d+ regions_recalled=(\d+)\n`)

// contextMethodCounts tells in how many requests of one run each part of the context method acts.
type contextMethodCounts struct {
	Run      string `json:"run"` // The name of the folder and the number of the row in its runs.jsonl.
	Packets  int    `json:"packets"`
	Scopes   int    `json:"scopes"`  // Packets with a task card or a session rule.
	Regions  int    `json:"regions"` // Packets with an old region.
	Recalled int    `json:"recalled"`
}

// TestContextMethodReplay sends the stored requests through the endpoint with ATLAS_CONTEXT_METHOD=full.
// It has the settings of TestCompiledPromptReplay, and it writes one JSON line for each run to the findings file.
// docs/reports/4.0/integrated-round-context-method.md counts these lines before and after the round.
func TestContextMethodReplay(t *testing.T) {
	full := switches{compiledPrompt: true, sessionScope: true, sessionRank: true, sessionRecall: true}
	replay := replayRuns(t, &promptReplay{}, func(t *testing.T, replay *promptReplay, _ int, records [][]byte) {
		run := &promptRun{promptReplay: replay, name: t.Name()}
		endpoint := run.newPosition(t, full)
		counts := contextMethodCounts{Run: path.Base(t.Name())}
		for _, request := range storedRequests(t, records) {
			run.number++
			run.reply, run.counted = request.Reply, map[string][]byte{}
			bodies := run.exchange(endpoint, request.Headers, request.Body)
			log := endpoint.log.String()
			if strings.Contains(log, "outcome=count_failed") || strings.Contains(log, "outcome=engine_unavailable") {
				t.Fatalf("request %d: the engine gave no count", run.number)
			}
			counts.add(t, log)
			if packet, kept := packetOf(t, bodies[0]); packet != "" {
				_, client := readBody(t, request.Body)
				run.add("packets", 1)
				run.countHeld(client, packetMessages(client, kept), packet)
			}
		}
		replay.mu.Lock()
		defer replay.mu.Unlock()
		if err := json.NewEncoder(replay.findings).Encode(counts); err != nil {
			t.Fatal(err)
		}
	})
	for _, name := range slices.Sorted(maps.Keys(replay.counts)) {
		t.Logf("%s: %d", name, replay.counts[name])
	}
	if replay.counts["panics"] != 0 {
		t.Errorf("panics: %d, want 0", replay.counts["panics"])
	}
}

// add reads the first packet line in the log of one client request. A private repair call has its own line, and it does not count.
func (c *contextMethodCounts) add(t *testing.T, log string) {
	line := contextMethodLine.FindStringSubmatch(log)
	if line == nil {
		if strings.Contains(log, "stage=compiled_prompt") && strings.Contains(log, "outcome=sent sent=") {
			t.Fatal("the packet line has another form")
		}
		return
	}
	var numbers [4]int // Cards, rules, regions, recalled regions.
	for i, text := range line[1:] {
		number, err := strconv.Atoi(text)
		if err != nil {
			t.Fatal(err)
		}
		numbers[i] = number
	}
	c.Packets++
	if numbers[0]+numbers[1] > 0 {
		c.Scopes++
	}
	if numbers[2] > 0 {
		c.Regions++
	}
	if numbers[3] > 0 {
		c.Recalled++
	}
}
