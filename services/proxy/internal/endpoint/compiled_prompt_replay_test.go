package endpoint

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"log/slog"
	"maps"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"sync"
	"testing"
	"unicode/utf8"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/ledger"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

// zeroCounts are the counts of the stop rule in docs/reports/4.0/compiled-prompt.md. Each one must be 0.
var zeroCounts = []string{
	"panics", "user messages missing or changed", "changed system texts or tools", "tool results without their call",
	"copies that can be old", "packets above the limit", "two bodies for the same input", "changed bodies with no packet",
	"kept parts that are not the newest five steps", "requests with another number of model calls",
}

var packetLine = regexp.MustCompile(`stage=compiled_prompt duration_ms=\d+ outcome=(\w+) sent=\d+ copies=\d+ copies_left_out=(\d+)`)

// promptReplay has the results of all runs. The runs are parallel.
type promptReplay struct {
	mu        sync.Mutex
	counts    map[string]int
	tokensOff []int             // Tokens of the body with the switch off, for each request with a packet.
	tokensOn  []int             // Tokens of the body of the same request with the switch on.
	newOff    []int             // For each pair of requests, the characters after the first change with the switch off.
	newOn     []int             // The same with the switch on.
	bodies    map[string]string // For each run, the SHA-256 of all model calls that compare checks.
	findings  io.Writer
	engineURL string

	sessionScope bool // Compare the positions of SessionScope, with CompiledPrompt on in both.
	cards        []readerCard
}

// TestCompiledPromptReplay is the replay of docs/reports/4.0/compiled-prompt.md on private records.
func TestCompiledPromptReplay(t *testing.T) {
	replay := replayRuns(t, &promptReplay{}, sendPromptRun)
	replay.report(t, zeroCounts)

	if len(replay.newOn) == 0 {
		t.Fatal("no two requests in sequence have a packet")
	}
	slices.Sort(replay.newOff)
	slices.Sort(replay.newOn)
	off, on := replay.newOff[len(replay.newOff)/2], replay.newOn[len(replay.newOn)/2]
	t.Logf("median characters from the first changed message on, in %d pairs: switch off %d, switch on %d", len(replay.newOn), off, on)
	if on >= off {
		t.Error("the gate fails: the switch does not make the changed part smaller")
	}
}

// replayRuns gives the records of each run to the function send, with the place of the run in the records.
// ATLAS_COMPILED_PROMPT_REPLAY_RUNS names the folders of the runs, and each folder has a runs.jsonl.
// The replay writes the place of each fault to the private file ATLAS_COMPILED_PROMPT_REPLAY_FINDINGS and prints only counts.
func replayRuns(t *testing.T, replay *promptReplay, send func(t *testing.T, replay *promptReplay, order int, records [][]byte)) *promptReplay {
	folders := os.Getenv("ATLAS_COMPILED_PROMPT_REPLAY_RUNS")
	if folders == "" {
		t.Skip("ATLAS_COMPILED_PROMPT_REPLAY_RUNS names no folder")
	}
	findings, err := os.OpenFile(os.Getenv("ATLAS_COMPILED_PROMPT_REPLAY_FINDINGS"), os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		if err := findings.Close(); err != nil {
			t.Errorf("the findings file is not complete: %v", err)
		}
	})
	replay.counts, replay.bodies, replay.findings = map[string]int{}, map[string]string{}, findings
	replay.engineURL = os.Getenv("ATLAS_COMPILED_PROMPT_REPLAY_ENGINE")

	t.Run("runs", func(t *testing.T) {
		order := 0
		for _, folder := range filepath.SplitList(folders) {
			for i, line := range readLines(t, filepath.Join(folder, "runs.jsonl")) {
				var run struct {
					RequestsFile string `json:"requests_file"`
				}
				if err := json.Unmarshal(line, &run); err != nil || run.RequestsFile == "" {
					t.Fatalf("row %d names no requests file: %v", i, err)
				}
				order++
				place := order // The parallel runs start after this loop.
				t.Run(fmt.Sprintf("%s-%d", filepath.Base(folder), i), func(t *testing.T) {
					t.Parallel()
					send(t, replay, place, readLines(t, filepath.Join(folder, run.RequestsFile)))
				})
			}
		}
	})
	return replay
}

// report prints only counts.
func (r *promptReplay) report(t *testing.T, mustBeZero []string) {
	for _, name := range slices.Sorted(maps.Keys(r.counts)) {
		t.Logf("%s: %d", name, r.counts[name])
	}
	for _, name := range mustBeZero {
		t.Logf("must be 0: %s: %d", name, r.counts[name])
		if r.counts[name] != 0 {
			t.Errorf("%s: %d, want 0", name, r.counts[name])
		}
	}
	if len(r.tokensOn) == 0 {
		t.Fatal("the replay sent no packet")
	}
	added := make([]int, len(r.tokensOn))
	for i := range added {
		added[i] = r.tokensOn[i] - r.tokensOff[i]
	}
	slices.Sort(added)
	t.Logf("tokens that the switch adds to a request with a packet: median %d, maximum %d", added[len(added)/2], added[len(added)-1])
	slices.Sort(r.tokensOff)
	slices.Sort(r.tokensOn)
	t.Logf("median tokens of the requests with a packet: switch off %d, switch on %d",
		r.tokensOff[len(r.tokensOff)/2], r.tokensOn[len(r.tokensOn)/2])
	t.Logf("SHA-256 of all model calls: %x", sha256.Sum256(encodeJSON(r.bodies)))
}

func (r *promptReplay) add(name string, number int) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.counts[name] += number
}

// promptRun is one run. It has an endpoint with its own session store for each position of the switch.
type promptRun struct {
	*promptReplay
	name           string
	order          int // The place of the run in the records.
	off, on, again position
	number         int    // The number of the client request in the run.
	reply          string // The recorded reply of the current request.
	sent           [][]byte
	counted        map[string][]byte // The answers of the engine to the counting calls of the current request.
	hadPacket      bool
	hadCard        bool
	seenCards      map[string]bool
	planAnswer     string // The answer of the model to a plan call.
	planCalls      int    // The plan calls of the current request.
	// The bodies of the request before this one. They are empty when it had no packet.
	previousOff, previousOn []byte
}

type position struct {
	handler ChatCompletions
	server  *http.ServeMux
	dataDir string
	log     *bytes.Buffer
}

// switches are the switches that the positions of a replay change.
type switches struct{ compiledPrompt, sessionScope, planElement, sessionRank, sessionRecall bool }

func newPromptRun(t *testing.T, replay *promptReplay, order int) *promptRun {
	run := &promptRun{promptReplay: replay, name: t.Name(), order: order, seenCards: map[string]bool{}}
	off, on := switches{}, switches{compiledPrompt: true}
	if replay.sessionScope {
		off, on = switches{compiledPrompt: true}, switches{compiledPrompt: true, sessionScope: true}
	}
	run.off, run.on, run.again = run.newPosition(t, off), run.newPosition(t, on), run.newPosition(t, on)
	return run
}

// newPosition has the values of productHandler in cmd/atlas-endpoint, with the slot size of the records.
func (r *promptRun) newPosition(t *testing.T, set switches) position {
	p := position{server: http.NewServeMux(), dataDir: t.TempDir(), log: &bytes.Buffer{}}
	p.handler = ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: r.engineURL, Transport: transportFunc(r.engine),
		Logger:     slog.New(slog.NewTextHandler(p.log, nil)),
		Sessions:   session.NewStore(session.Options{DataDir: p.dataDir, Compaction: profiles.Compaction}),
		FormChecks: true, Masking: true, ReturnCutReasoning: true, ContextTokens: 32768, OutputTokens: 4096,
		CompactionPrompts: profiles.Compaction.SummaryPrompts, TitleSystemPrompt: profiles.TitlePrompt,
		EngineSlots: 2, AgentSlot: true, SessionSlots: true,
		CompiledPrompt: set.compiledPrompt, SessionScope: set.sessionScope, PlanElement: set.planElement, SessionRank: set.sessionRank,
		SessionRecall: set.sessionRecall,
	}
	p.handler.Register(p.server)
	return p
}

// engine keeps a model call and gives the recorded reply. The real engine only counts tokens, one time for each text.
func (r *promptRun) engine(req *http.Request) (*http.Response, error) {
	var body []byte
	if req.Body != nil {
		body, _ = io.ReadAll(req.Body)
	}
	switch req.URL.Path {
	case chatPath:
		if bytes.Contains(body, []byte("Write a short plan for the work that is left")) {
			r.planCalls++
			return wireResponse(http.StatusOK, fmt.Sprintf(`{"choices":[{"message":{"role":"assistant","content":%q},"finish_reason":"stop"}]}`, r.planAnswer)), nil
		}
		r.sent = append(r.sent, body)
		response := wireResponse(http.StatusOK, r.reply)
		response.Header.Set("Content-Type", "text/event-stream")
		return response, nil
	case "/apply-template", "/tokenize":
		key := req.URL.Path + string(body)
		if _, ok := r.counted[key]; !ok {
			response, err := http.Post(r.engineURL+req.URL.Path, "application/json", bytes.NewReader(body))
			if err != nil {
				return nil, err
			}
			defer response.Body.Close()
			answer, err := io.ReadAll(response.Body)
			if err != nil || response.StatusCode != http.StatusOK {
				return nil, fmt.Errorf("the engine gave no count: status %d, %w", response.StatusCode, err)
			}
			r.counted[key] = answer
		}
		return wireResponse(http.StatusOK, string(r.counted[key])), nil
	}
	return wireResponse(http.StatusOK, "{}"), nil
}

// storedRequest is one request of the records.
type storedRequest struct {
	Kind    string
	Headers map[string]string
	Body    json.RawMessage
	Reply   string
}

// storedRequests gives the client requests of the run in their order. The records with the kind engine_call are requests of the endpoint itself.
func storedRequests(t *testing.T, records [][]byte) []storedRequest {
	var requests []storedRequest
	for _, line := range records {
		var record storedRequest
		if err := json.Unmarshal(line, &record); err != nil {
			t.Fatalf("a record cannot be read: %v", err)
		}
		if record.Kind != "engine_call" && len(record.Body) > 0 && string(record.Body) != "null" {
			requests = append(requests, record)
		}
	}
	return requests
}

// sendPromptRun compares each client request of one run.
func sendPromptRun(t *testing.T, replay *promptReplay, order int, records [][]byte) {
	run := newPromptRun(t, replay, order)
	for _, request := range storedRequests(t, records) {
		run.compare(t, request)
	}
}

// compare checks each model call of one client request with the switch off and on.
func (r *promptRun) compare(t *testing.T, request storedRequest) {
	off, on, ok := r.exchangeAll(t, request)
	r.mu.Lock()
	r.bodies[r.name] = fmt.Sprintf("%x", sha256.Sum256(encodeJSON([]any{r.bodies[r.name], off, on})))
	r.mu.Unlock()
	if !ok {
		r.previousOff, r.previousOn = nil, nil
		return
	}
	r.countOutcome()
	r.countNewText(t, off[0], on[0])
	for call := range on {
		r.checkBody(t, request.Body, off[call], on[call], call)
	}
}

// exchangeAll sends one client request with the switch off, on, and on again. It gives the model calls with the switch off and on.
// The two lists have the same length when ok is true.
func (r *promptRun) exchangeAll(t *testing.T, request storedRequest) (off, on [][]byte, ok bool) {
	r.number++
	r.add("requests read", 1)
	r.reply, r.counted = request.Reply, map[string][]byte{}
	off = r.exchange(r.off, request.Headers, request.Body)
	on = r.exchange(r.on, request.Headers, request.Body)
	again := r.exchange(r.again, request.Headers, request.Body)

	logs := r.off.log.String() + r.on.log.String() + r.again.log.String()
	if strings.Contains(logs, "outcome=count_failed") || strings.Contains(logs, "outcome=engine_unavailable") {
		t.Fatalf("request %d: the engine gave no count", r.number)
	}
	if !slices.EqualFunc(on, again, bytes.Equal) {
		r.fault("two bodies for the same input")
	}
	if len(off) != len(on) || len(on) == 0 {
		r.fault("requests with another number of model calls")
		return off, on, false
	}
	return off, on, true
}

// exchange sends one client request to one endpoint and gives the bodies of its model calls.
func (r *promptRun) exchange(p position, headers map[string]string, body []byte) [][]byte {
	defer func() {
		if recover() != nil {
			r.fault("panics")
		}
	}()
	p.log.Reset()
	r.sent, r.planCalls = nil, 0
	request := httptest.NewRequest(http.MethodPost, chatPath, bytes.NewReader(body))
	for name, value := range headers {
		request.Header.Set(name, value)
	}
	request.Header.Set("Authorization", "Bearer client")
	p.server.ServeHTTP(httptest.NewRecorder(), request)
	return r.sent
}

func (r *promptRun) fault(name string) {
	r.add(name, 1)
	r.mu.Lock()
	defer r.mu.Unlock()
	fmt.Fprintf(r.findings, "%s request %d: %s\n", r.name, r.number, name)
}

// countOutcome counts the log line of the packet for the client request. A private repair call has its own line, and it does not count.
func (r *promptRun) countOutcome() {
	line := packetLine.FindStringSubmatch(r.on.log.String())
	if line == nil {
		return
	}
	r.add("requests that qualify", 1)
	r.add("outcome "+line[1], 1)
	leftOut, _ := strconv.Atoi(line[2])
	r.add("file copies left out", leftOut)
	if line[1] == "sent" && !r.hadPacket {
		r.hadPacket = true
		r.add("runs with a packet", 1)
	}
}

// countNewText compares the client request with the request before it, when both have a packet.
func (r *promptRun) countNewText(t *testing.T, off, on []byte) {
	if !bytes.Contains(on, []byte(packetStart)) {
		r.previousOff, r.previousOn = nil, nil
		return
	}
	if r.previousOn != nil {
		newOff, newOn := newText(t, r.previousOff, off), newText(t, r.previousOn, on)
		r.mu.Lock()
		r.newOff, r.newOn = append(r.newOff, newOff), append(r.newOn, newOn)
		r.mu.Unlock()
	}
	r.previousOff, r.previousOn = off, on
}

// newText gives the characters of the messages from the first one that differs from the body before.
func newText(t *testing.T, before, body []byte) int {
	old, _ := messagesOf(t, before)
	messages, _ := messagesOf(t, body)
	same := 0
	for same < min(len(old), len(messages)) && old[same] == messages[same] {
		same++
	}
	return utf8.RuneCountInString(strings.Join(messages[same:], ""))
}

// heldEnd gives the end of the packet's messages with a plain rule: the newest user message, and then each complete group of five steps.
func heldEnd(client []openai.Message) int {
	end := 0
	for i, message := range client {
		if message.Role == "user" {
			end = i + 1
		}
	}
	var ends []int // The end of each complete step after that message.
	for i := end; i < len(client); i++ {
		results := 0
		for i+results+1 < len(client) && client[i+results+1].Role == "tool" {
			results++
		}
		if calls := len(client[i].ToolCalls); calls > 0 && results >= calls {
			ends = append(ends, i+calls+1)
		}
	}
	if groups := len(ends) / 5; groups > 0 {
		return ends[groups*5-1]
	}
	return end
}

// packetMessages gives the messages that a packet is made from. The packet is held when more than five steps follow it.
func packetMessages(client, kept []openai.Message) []openai.Message {
	if countSteps(kept) > 5 {
		return client[:heldEnd(client)]
	}
	return client
}

// checkBody checks one model call. The call 0 is the client request, and each later call is a private repair.
func (r *promptRun) checkBody(t *testing.T, clientBody, off, on []byte, call int) {
	_, clientMessages := readBody(t, clientBody)
	masked, maskedMessages := readBody(t, off)
	sent, messages := readBody(t, on)
	place := slices.IndexFunc(messages, func(m openai.Message) bool {
		return m.Role == "user" && strings.HasPrefix(textOf(m.Content), packetStart)
	})
	if place < 0 {
		r.checkNoPacket(off, on)
		return
	}
	if call > 0 {
		r.add("repair calls with a packet", 1)
	}

	system := slices.DeleteFunc(slices.Clone(maskedMessages), func(m openai.Message) bool { return m.Role != "system" && m.Role != "developer" })
	if !bytes.Equal(encodeJSON(sent), encodeJSON(masked)) || !bytes.Equal(encodeJSON(system), encodeJSON(messages[:place])) {
		r.fault("changed system texts or tools")
	}
	if !resultsHaveCalls(messages) {
		r.fault("tool results without their call")
	}
	packet, kept := textOf(messages[place].Content), messages[place+1:]
	if call > 0 {
		kept = kept[:len(kept)-1] // The added message of the repair.
	}
	older := clientMessages[:len(clientMessages)-len(kept)]
	from := packetMessages(clientMessages, kept)
	r.checkKept(clientMessages[len(older):], kept, len(clientMessages)-len(from))
	if call == 0 {
		r.countHeld(clientMessages, from, packet)
	}
	carried, typed := r.userTexts(t, older)
	r.checkUserMessages(append(slices.Clone(carried), typed...), packet)
	if r.sessionScope {
		sameEnd := len(messages) == len(maskedMessages)
		if !sameEnd {
			r.add("packets with another end than without the part", 1)
		}
		r.checkScope(from, len(older), carried, packet, bytes.Equal(off, on) || !sameEnd, call)
	}
	r.checkCopies(from, packet)
	r.countTokens(t, off, on, packet, call)
}

// countHeld counts how the client request got its packet.
func (r *promptRun) countHeld(client, from []openai.Message, packet string) {
	if len(from) == len(client) {
		// An earlier end that gives a packet was above the limit.
		if keptFrom(client[:heldEnd(client)], 5) > 0 && heldEnd(client) < len(client) {
			r.add("packets from all messages because of the limit", 1)
		}
		return
	}
	r.add("held packets", 1)
	changed := false
	for _, call := range clientCalls(client[len(from):]) {
		if call.tool != "write" && call.tool != "edit" {
			continue
		}
		for _, shown := range shownFile.FindAllStringSubmatch(packet, -1) {
			name, err := strconv.Unquote(shown[1])
			changed = changed || err == nil && samePath(name, call.path)
		}
	}
	if changed {
		r.add("held packets with a copy of a file that a later message changes", 1)
	}
}

func (r *promptRun) checkNoPacket(off, on []byte) {
	if !bytes.Equal(off, on) {
		r.fault("changed bodies with no packet")
	}
	if bytes.Contains(off, []byte(packetStart)) {
		r.fault("packets that only the off position sends")
	}
}

func (r *promptRun) checkCopies(client []openai.Message, packet string) {
	for _, file := range ledger.Read(client, profiles.Tools, profiles.Compaction).Files {
		if !strings.Contains(packet, fmt.Sprintf("\nText of the file %q:\n", file.Path)) {
			continue
		}
		r.add("file copies sent", 1)
		if file.CanBeOld {
			r.fault("copies that can be old")
		}
	}
}

// readBody gives the messages of a request and its other fields.
func readBody(t *testing.T, body []byte) (fields map[string]json.RawMessage, messages []openai.Message) {
	if err := json.Unmarshal(body, &fields); err != nil {
		t.Fatalf("a body cannot be read: %v", err)
	}
	if err := json.Unmarshal(fields["messages"], &messages); err != nil {
		t.Fatalf("the messages cannot be read: %v", err)
	}
	delete(fields, "messages")
	return fields, messages
}

func resultsHaveCalls(messages []openai.Message) bool {
	called := map[string]bool{}
	for _, message := range messages {
		for _, call := range message.ToolCalls {
			called[call.ID] = true
		}
		if message.Role == "tool" && !called[message.ToolCallID] {
			return false
		}
	}
	return true
}

// checkKept expects the newest five steps of the packet's messages and the later messages, each one as the client sent it.
func (r *promptRun) checkKept(client, kept []openai.Message, later int) {
	steps := 0
	for i, message := range kept {
		if len(message.ToolCalls) > 0 && i < len(kept)-later {
			steps++
		}
		same := message.Role == client[i].Role && textOf(message.Content) == textOf(client[i].Content) &&
			bytes.Equal(encodeJSON(message.ToolCalls), encodeJSON(client[i].ToolCalls))
		if !same && message.Role == "user" {
			r.fault("user messages missing or changed")
		} else if !same {
			r.fault("kept parts that are not the newest five steps")
		}
	}
	if steps != 5 || len(kept[0].ToolCalls) == 0 {
		r.fault("kept parts that are not the newest five steps")
	}
}

// userTexts finds the user messages with a plain rule of its own: the carried messages in the file of the session
// store, and each typed row.
func (r *promptRun) userTexts(t *testing.T, older []openai.Message) (carried, typed []string) {
	for _, message := range older {
		if message.Role == "user" && strings.HasPrefix(strings.TrimSpace(textOf(message.Content)), profiles.Compaction.Checkpoint) {
			carried = r.carriedTexts(t)
		}
		if typedRow(message) {
			typed = append(typed, textOf(message.Content))
		}
	}
	return carried, typed
}

// typedRow tells if a message is a user row that does not start with a text of the client.
func typedRow(message openai.Message) bool {
	client := append([]string{profiles.Compaction.Checkpoint}, profiles.Compaction.ClientRows...)
	client = append(client, profiles.Compaction.SummaryPrompts...)
	text := strings.TrimSpace(textOf(message.Content))
	return message.Role == "user" && !slices.ContainsFunc(client, func(start string) bool { return strings.HasPrefix(text, start) })
}

// checkUserMessages expects only these user messages in the packet, in this order.
func (r *promptRun) checkUserMessages(want []string, packet string) {
	rest := packet
	for _, text := range want {
		_, after, found := strings.Cut(rest, "\n"+text+"\n")
		if !found {
			r.fault("user messages missing or changed")
			return
		}
		rest = after
	}
	if strings.Count(packet, "\nThe user wrote:\n") != len(want) {
		r.fault("user messages missing or changed")
	}
}

// carriedTexts reads the newest compaction in the files of the session store.
func (r *promptRun) carriedTexts(t *testing.T) []string {
	var texts []string
	compactions := savedEvents(t, r.on.dataDir, session.Compacted)
	if len(compactions) == 0 {
		return nil
	}
	r.add("packets after a compaction", 1)
	newest := slices.MaxFunc(compactions, func(a, b session.Event) int { return a.At.Compare(b.At) })
	for _, fact := range newest.Carried {
		if fact.Kind != session.LedgerFact && !slices.Contains(texts, fact.Text) {
			texts = append(texts, fact.Text)
		}
	}
	return texts
}

// countTokens asks the engine again for the size of the body, and not the answers of the endpoint.
func (r *promptRun) countTokens(t *testing.T, off, on []byte, packet string, call int) {
	r.counted = map[string][]byte{}
	tokensOn := r.tokensOf(t, on)
	if tokensOn > 16384 || tokensOn > r.on.handler.ContextTokens-r.on.handler.OutputTokens {
		r.fault("packets above the limit")
	}
	if call > 0 {
		return
	}
	if r.packetTokens(t, packet) > 8096 {
		r.add("packets with more than 8,096 tokens", 1)
	}
	tokensOff := r.tokensOf(t, off)
	r.mu.Lock()
	defer r.mu.Unlock()
	r.tokensOff, r.tokensOn = append(r.tokensOff, tokensOff), append(r.tokensOn, tokensOn)
}

func (r *promptRun) tokensOf(t *testing.T, body []byte) int {
	tokens, err := r.on.handler.countTokens(context.Background(), body)
	if err != nil {
		t.Fatalf("request %d: %v", r.number, err)
	}
	return tokens
}

func (r *promptRun) packetTokens(t *testing.T, packet string) int {
	return r.tokensOf(t, marshal(t, map[string]any{"messages": []chatRow{{"user", packet}}}))
}
