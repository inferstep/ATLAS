package endpoint

import (
	"bytes"
	"crypto/sha256"
	"fmt"
	"maps"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/compiler"
	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/ledger"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/relevance"
)

// recallZeroCounts are the counts of the stop rule in docs/reports/4.0/session-recall.md. Each one must be 0.
var recallZeroCounts = []string{
	"panics", "two bodies for the same input", "requests with another number of model calls", "changed bodies with no missing name",
	"regions that cannot enter", "requests above a limit", "packets that lose another part",
}

var recallLine = regexp.MustCompile(`rank_us=(\d+) names_missing=(\d+) regions_recalled=(\d+)\n`)

// recallReplay has the times of all runs, in microseconds.
type recallReplay struct {
	*promptReplay
	rankTimes []int
}

// recallRun is one run. The switches CompiledPrompt and SessionRank are on in its three positions, and only SessionRecall changes.
type recallRun struct {
	*promptRun
	replay  *recallReplay
	control position // SessionRank is off.
}

// TestSessionRecallReplay is the replay of docs/reports/4.0/session-recall.md. It has the settings of TestCompiledPromptReplay.
func TestSessionRecallReplay(t *testing.T) {
	replay := &recallReplay{promptReplay: &promptReplay{}}
	off, on := switches{compiledPrompt: true, sessionRank: true}, switches{compiledPrompt: true, sessionRank: true, sessionRecall: true}
	replayRuns(t, replay.promptReplay, func(t *testing.T, prompts *promptReplay, _ int, records [][]byte) {
		run := &recallRun{promptRun: &promptRun{promptReplay: prompts, name: t.Name()}, replay: replay}
		run.off, run.on, run.again = run.newPosition(t, off), run.newPosition(t, on), run.newPosition(t, on)
		run.control = run.newPosition(t, switches{compiledPrompt: true})
		for _, request := range storedRequests(t, records) {
			run.compare(t, request)
		}
	})

	for _, name := range slices.Sorted(maps.Keys(replay.counts)) {
		t.Logf("%s: %d", name, replay.counts[name])
	}
	for _, name := range recallZeroCounts {
		if replay.counts[name] != 0 {
			t.Errorf("%s: %d, want 0", name, replay.counts[name])
		}
	}
	if len(replay.rankTimes) == 0 {
		t.Fatal("the replay sent no packet")
	}
	slices.Sort(replay.rankTimes)
	t.Logf("time of the rank and the search in microseconds: median %d, largest %d",
		replay.rankTimes[len(replay.rankTimes)/2], replay.rankTimes[len(replay.rankTimes)-1])
	t.Logf("SHA-256 of all model calls with SessionRecall off: %x", sha256.Sum256(encodeJSON(replay.bodies)))
}

func (r *recallRun) compare(t *testing.T, request storedRequest) {
	off, on, ok := r.exchangeAll(t, request)
	r.mu.Lock()
	r.bodies[r.name] = fmt.Sprintf("%x", sha256.Sum256(encodeJSON([]any{r.bodies[r.name], off})))
	r.mu.Unlock()
	if !ok {
		return
	}
	r.readLog(t)
	_, client := readBody(t, request.Body)
	for call := range on {
		if !bytes.Equal(off[call], on[call]) {
			r.add("changed requests", 1)
			r.checkChange(t, client, off[call], on[call])
		}
	}
	if packet, kept := packetOf(t, off[0]); packet != "" {
		r.countNames(t, "rank on", client[:len(client)-len(kept)], off[0])
		control := r.exchange(r.control, request.Headers, request.Body)
		r.countNames(t, "rank off", client[:len(client)-len(kept)], control[0])
	}
}

// readLog takes the numbers of the log line of a packet.
func (r *recallRun) readLog(t *testing.T) {
	line := recallLine.FindStringSubmatch(r.on.log.String())
	if line == nil || !strings.Contains(r.on.log.String(), "outcome=sent") {
		return
	}
	var numbers [3]int
	for i, text := range line[1:] {
		number, err := strconv.Atoi(text)
		if err != nil {
			t.Fatal(err)
		}
		numbers[i] = number
	}
	r.add("packets", 1)
	r.add("missing names in the log", numbers[1])
	r.add("recalled regions", numbers[2])
	r.mu.Lock()
	defer r.mu.Unlock()
	r.replay.rankTimes = append(r.replay.rankTimes, numbers[0])
}

// checkChange checks a request that the switch changed.
func (r *recallRun) checkChange(t *testing.T, client []openai.Message, off, on []byte) {
	packetOff, keptOff := packetOf(t, off)
	packet, kept := packetOf(t, on)
	sameEnd := len(kept) == len(keptOff)
	if !sameEnd {
		r.add("packets with another end than without the part", 1)
	}
	regionsOff, sectionOff := regionsOf(t, packetOff)
	regions, section := regionsOf(t, packet)
	if want := bytes.Replace(off, encodeJSON(packetOff), encodeJSON(packet), 1); sameEnd && (!bytes.Equal(on, want) ||
		strings.Replace(packet, section, "", 1) != strings.Replace(packetOff, sectionOff, "", 1)) {
		r.fault("packets that lose another part")
	}
	if total := r.tokensOf(t, on); total > 16384 || total > r.on.handler.ContextTokens-r.on.handler.OutputTokens || r.packetTokens(t, packet) > 8096 {
		r.fault("requests above a limit")
	}

	from := packetMessages(client, kept)
	calls := relevance.Calls(from, profiles.Tools, profiles.Compaction)
	for _, region := range regions {
		if faultOf(region, from, calls, packet, len(client)-len(kept)) != "" {
			r.fault("regions that cannot enter")
		}
	}
	if sameEnd && !hasRecalledRegion(t, client, from, off, regions, regionsOff) {
		r.fault("changed bodies with no missing name")
	}
}

// hasRecalledRegion tells if a new region is there for a name that the request with the switch off does not show.
// The recall reads only the messages that the packet is made from, and not the later messages of the client.
func hasRecalledRegion(t *testing.T, client, from []openai.Message, off []byte, regions, regionsOff []packetRegion) bool {
	output, known := outputAndKnownText(t, off, len(client)-len(from))
	files := linkedFiles(compiler.Packet{Ledger: ledger.Read(from, profiles.Tools, profiles.Compaction)})
	return slices.ContainsFunc(regions, func(region packetRegion) bool {
		forName := slices.ContainsFunc(relevance.Names(output), func(name string) bool {
			return relevance.HasName(region.text, name) && !relevance.HasName(known, name)
		})
		forFile := slices.ContainsFunc(files, func(file string) bool { return samePath(file, region.subject) })
		return !slices.Contains(regionsOff, region) && (forName || forFile)
	})
}

// outputAndKnownText reads the newest model output and all other text from a request to the engine, without its last later messages.
func outputAndKnownText(t *testing.T, body []byte, later int) (output, known string) {
	_, messages := readBody(t, body)
	messages = messages[:len(messages)-later]
	calls := relevance.Calls(messages, profiles.Tools, profiles.Compaction)
	newest := len(messages) - 1
	for newest > 0 && messages[newest].Role != "assistant" {
		newest--
	}
	for i, message := range messages {
		if i == newest {
			output += textOf(message.Content) + "\n"
		} else {
			known += textOf(message.Content) + "\n"
		}
	}
	for _, call := range calls {
		if call.Message > newest {
			output += call.Written + "\n"
		} else {
			known += call.Written + "\n"
		}
	}
	return output, known
}

// countNames counts the names of the newest model output that an old message has, and the ones that the request does not show.
func (r *recallRun) countNames(t *testing.T, position string, old []openai.Message, body []byte) {
	output, known := outputAndKnownText(t, body, 0)
	var oldText strings.Builder
	for _, call := range relevance.Calls(old, profiles.Tools, profiles.Compaction) {
		oldText.WriteString(call.Text + "\n")
	}
	for _, name := range relevance.Names(output) {
		r.add("names in the newest outputs, "+position, 1)
		if relevance.HasName(oldText.String(), name) && !relevance.HasName(known, name) {
			r.add("missing names, "+position, 1)
		}
	}
}
