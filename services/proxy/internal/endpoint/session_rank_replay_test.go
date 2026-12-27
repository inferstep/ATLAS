package endpoint

import (
	"bytes"
	"encoding/json"
	"fmt"
	"maps"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/relevance"
)

// rankZeroCounts are the counts of the stop rule in docs/reports/4.0/session-index.md. Each one must be 0.
var rankZeroCounts = []string{
	"panics", "two bodies for the same input", "requests with another number of model calls",
	"regions that are not an exact part of a call", "regions of a kept message", "regions with a newer complete copy",
	"regions of a file with its text in the packet", "requests above a limit", "packets that lose another part",
	"changed bodies with no region",
}

var (
	rankLine    = regexp.MustCompile(`duration_ms=(\d+) outcome=sent .* regions=(\d+) regions_left_out=(\d+) rank_us=(\d+)`)
	regionStart = regexp.MustCompile("^\nTask (\\d+), request (\\d+), the call (\"(?:[^\"\\\\]|\\\\.)*\") with (\"(?:[^\"\\\\]|\\\\.)*\").*:\n(`+)\n")
	shownFile   = regexp.MustCompile(`(?m)^Text of the file (".*"):$`)
)

// rankReplay has the numbers of the page that have no rule.
type rankReplay struct {
	*promptReplay
	added, rankTimes, stepTimes []int
}

// rankRun is one run. The switch CompiledPrompt is on in each position, and only SessionRank changes.
type rankRun struct {
	*promptRun
	replay          *rankReplay
	task, messages  int // The task and the number of messages of the last request with a packet.
	previousRegions []string
}

// packetRegion is a region as the text of the packet shows it.
type packetRegion struct {
	task, request int
	name, subject string
	text          string
}

// TestSessionRankReplay is the replay of docs/reports/4.0/session-index.md. It has the settings of TestCompiledPromptReplay.
func TestSessionRankReplay(t *testing.T) {
	replay := &rankReplay{promptReplay: &promptReplay{}}
	off, on := switches{compiledPrompt: true}, switches{compiledPrompt: true, sessionRank: true}
	replayRuns(t, replay.promptReplay, func(t *testing.T, prompts *promptReplay, _ int, records [][]byte) {
		run := &rankRun{promptRun: &promptRun{promptReplay: prompts, name: t.Name()}, replay: replay}
		run.off, run.on, run.again = run.newPosition(t, off), run.newPosition(t, on), run.newPosition(t, on)
		for _, request := range storedRequests(t, records) {
			run.compare(t, request)
		}
	})

	for _, name := range slices.Sorted(maps.Keys(replay.counts)) {
		t.Logf("%s: %d", name, replay.counts[name])
	}
	for _, name := range rankZeroCounts {
		if replay.counts[name] != 0 {
			t.Errorf("%s: %d, want 0", name, replay.counts[name])
		}
	}
	if prompts := replay.counts["packets with a region"]; prompts < 40 {
		t.Fatalf("%d packets have a region, want 40 or more", prompts)
	}
	for name, numbers := range map[string][]int{
		"added tokens": replay.added, "time of the rank in microseconds": replay.rankTimes,
		"time of the complete step in milliseconds": replay.stepTimes,
	} {
		slices.Sort(numbers)
		t.Logf("%s: median %d, largest %d", name, numbers[len(numbers)/2], numbers[len(numbers)-1])
	}
}

func (r *rankRun) compare(t *testing.T, request storedRequest) {
	off, on, ok := r.exchangeAll(t, request)
	if !ok {
		return
	}
	r.readLog(t)
	_, messages := readBody(t, request.Body)
	for call := range on {
		r.checkRegions(t, messages, off[call], on[call], call)
	}
}

// readLog takes the numbers of the log line of a packet.
func (r *rankRun) readLog(t *testing.T) {
	line := rankLine.FindStringSubmatch(r.on.log.String())
	if line == nil {
		return
	}
	var numbers []int
	for _, text := range line[1:] {
		number, err := strconv.Atoi(text)
		if err != nil {
			t.Fatal(err)
		}
		numbers = append(numbers, number)
	}
	r.add("packets", 1)
	r.add("regions sent", numbers[1])
	r.add("regions left out", numbers[2])
	r.mu.Lock()
	defer r.mu.Unlock()
	r.replay.stepTimes = append(r.replay.stepTimes, numbers[0])
	r.replay.rankTimes = append(r.replay.rankTimes, numbers[3])
}

// checkRegions checks one model call. The call 0 is the client request, and each later call is a private repair.
func (r *rankRun) checkRegions(t *testing.T, client []openai.Message, off, on []byte, call int) {
	packetOff, keptOff := packetOf(t, off)
	packet, kept := packetOf(t, on)
	regions, section := regionsOf(t, packet)
	if len(kept) != len(keptOff) {
		r.add("packets with another end than without the part", 1)
	} else if len(regions) == 0 {
		if !bytes.Equal(off, on) {
			r.fault("changed bodies with no region")
		}
	} else if want := bytes.Replace(off, encodeJSON(packetOff), encodeJSON(packet), 1); !bytes.Equal(on, want) ||
		strings.Replace(packet, section, "", 1) != packetOff {
		r.fault("packets that lose another part")
	}
	if packet == "" || call > 0 {
		return
	}

	from := packetMessages(client, kept)
	r.countHeld(client, from, packet)
	calls := relevance.Calls(from, profiles.Tools, profiles.Compaction)
	for _, region := range regions {
		if fault := faultOf(region, from, calls, packet, len(client)-len(kept)); fault != "" {
			r.fault(fault)
		}
	}
	r.countLeaving(calls, len(client), regions)
	if len(regions) == 0 {
		return
	}
	r.add("packets with a region", 1)
	total, alone := r.tokensOf(t, on), r.packetTokens(t, packet)
	if total > 16384 || total > r.on.handler.ContextTokens-r.on.handler.OutputTokens || alone > 8096 {
		r.fault("requests above a limit")
	}
	r.mu.Lock()
	defer r.mu.Unlock()
	r.replay.added = append(r.replay.added, total-r.tokensOf(t, off))
}

// packetOf gives the packet of a body and the messages after it. The packet is empty when the body has none.
func packetOf(t *testing.T, body []byte) (packet string, kept []openai.Message) {
	_, messages := readBody(t, body)
	for i, message := range messages {
		if text := textOf(message.Content); message.Role == "user" && strings.HasPrefix(text, packetStart) {
			return text, messages[i+1:]
		}
	}
	return "", nil
}

// regionsOf reads the regions from the text of a packet, and it gives the complete section.
func regionsOf(t *testing.T, packet string) (regions []packetRegion, section string) {
	start := strings.Index(packet, "\n"+regionsTitle+"\n")
	if start < 0 {
		return nil, ""
	}
	const introEnd = "Read it again before you change it.\n"
	rest := packet[start:]
	rest = rest[strings.Index(rest, introEnd)+len(introEnd):]
	for {
		label := regionStart.FindStringSubmatch(rest)
		if label == nil {
			return regions, packet[start : len(packet)-len(rest)]
		}
		// The fence is longer than each fence in the text, so the first one is the end.
		text, after, found := strings.Cut(rest[len(label[0]):], "\n"+label[5]+"\n")
		if !found {
			t.Fatal("a region has no end")
		}
		region := packetRegion{text: text}
		_, err := fmt.Sscan(strings.Join(label[1:3], " "), &region.task, &region.request)
		name, nameErr := strconv.Unquote(label[3])
		subject, subjectErr := strconv.Unquote(label[4])
		if err != nil || nameErr != nil || subjectErr != nil {
			t.Fatal("the label of a region cannot be read")
		}
		region.name, region.subject = name, subject
		regions, rest = append(regions, region), after
	}
}

// faultOf checks where a region comes from, with plain rules of its own. It gives an empty text for a region that can enter.
// With no typed user message, each label has the task 0 and the request 0, so equal calls have the same label. The region is a fault only when no call with its label and its text can give it.
func faultOf(region packetRegion, client []openai.Message, calls []relevance.Call, packet string, keptFrom int) string {
	fault := "regions that are not an exact part of a call"
	if strings.Count(region.text, "\n") >= 20 {
		return fault
	}
	for i, call := range calls {
		if !region.isPartOf(call) || !hasTheRecordedTexts(client, call) {
			continue
		}
		if fault = faultOfCall(client, calls, i, packet, keptFrom); fault == "" {
			return ""
		}
	}
	return fault
}

func faultOfCall(client []openai.Message, calls []relevance.Call, i int, packet string, keptFrom int) string {
	call := calls[i]
	if call.Message >= keptFrom {
		return "regions of a kept message"
	}
	for _, later := range calls[i+1:] {
		if samePath(later.Path, call.Path) && isCompleteCopy(client, later) {
			return "regions with a newer complete copy"
		}
	}
	for _, shown := range shownFile.FindAllStringSubmatch(packet, -1) {
		if path, err := strconv.Unquote(shown[1]); err == nil && samePath(path, call.Path) {
			return "regions of a file with its text in the packet"
		}
	}
	return ""
}

func TestFaultOfTwoEqualReads(t *testing.T) {
	read := func(id string) []any {
		return toolStep(id, "read", "path", "a.py", "Read file a.py, lines 1-1\n1: hello")
	}
	_, client := readBody(t, marshal(t, agentRequest(read("first"), read("second"))))
	client = slices.DeleteFunc(client, func(message openai.Message) bool { return message.Role == "user" })
	calls := relevance.Calls(client, profiles.Tools, profiles.Compaction)
	region := packetRegion{task: calls[0].Task, request: calls[0].Request, name: "read", subject: "a.py", text: calls[0].Text}

	if fault := faultOf(region, client, calls, "", len(client)); fault != "" {
		t.Errorf("the second read can give the region, and the fault is %q", fault)
	}
	// Now only the first read is older than the kept part, and the second read is its newer copy.
	if fault := faultOf(region, client, calls, "", calls[1].Message); fault == "" {
		t.Error("no call can give the region, and there is no fault")
	}
}

func (p packetRegion) isPartOf(call relevance.Call) bool {
	return call.Task == p.task && call.Request == p.request && call.Name == p.name && (call.Path == "" || call.Path == p.subject) &&
		strings.Contains("\n"+call.Text+"\n", "\n"+p.text+"\n")
}

// recordedArguments gives what the client recorded for a call.
func recordedArguments(client []openai.Message, call relevance.Call) map[string]any {
	var arguments map[string]any
	for _, message := range client[:call.Message] {
		for _, asked := range message.ToolCalls {
			if asked.ID == client[call.Message].ToolCallID {
				_ = json.Unmarshal([]byte(asked.Function.Arguments), &arguments) // Broken arguments have no fields to check.
			}
		}
	}
	return arguments
}

// hasTheRecordedTexts tells if the text of a call holds each text argument of the client and ends with its result.
func hasTheRecordedTexts(client []openai.Message, call relevance.Call) bool {
	for _, value := range recordedArguments(client, call) {
		if text, ok := value.(string); ok && !strings.Contains(call.Text, text) {
			return false
		}
	}
	return strings.HasSuffix(call.Text, "\n"+textOf(client[call.Message].Content))
}

func samePath(a, b string) bool {
	a, b = strings.TrimPrefix(a, "./"), strings.TrimPrefix(b, "./")
	return a != "" && b != "" && (a == b || strings.HasSuffix(a, "/"+b) || strings.HasSuffix(b, "/"+a))
}

// isCompleteCopy tells if a call shows a complete file: a write that succeeded, or a read with no limits and no cut line.
func isCompleteCopy(client []openai.Message, call relevance.Call) bool {
	result := textOf(client[call.Message].Content)
	if call.Name == "write" {
		return strings.HasPrefix(result, "Wrote file successfully") || strings.HasPrefix(result, "Created file successfully")
	}
	arguments := recordedArguments(client, call)
	return call.Name == "read" && arguments["offset"] == nil && arguments["limit"] == nil &&
		strings.HasPrefix(result, fmt.Sprintf("Read file %s, lines 1-%d\n", call.Path, strings.Count(result, "\n"))) &&
		strings.Count(result, "\n") < 2000 && !strings.Contains(result, "(line truncated to 2000 chars)") && !strings.Contains(result, "\r")
}

// countLeaving counts the regions of the last packet that the next packet of the same task does not have.
func (r *rankRun) countLeaving(calls []relevance.Call, messages int, regions []packetRegion) {
	var keys []string
	for _, region := range regions {
		keys = append(keys, fmt.Sprintf("%d %d %s", region.task, region.request, region.text))
	}
	task := calls[len(calls)-1].Task
	if task == r.task && messages > r.messages { // A compaction makes the session shorter and gives new numbers.
		for _, key := range r.previousRegions {
			if !slices.Contains(keys, key) {
				r.add("regions that leave during a task", 1)
			}
		}
	}
	r.task, r.messages, r.previousRegions = task, messages, keys
}
