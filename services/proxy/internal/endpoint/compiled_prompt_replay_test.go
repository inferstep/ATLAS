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
	tokensOff []int             // Tokens of the masked body, for each request with a packet.
	tokensOn  []int             // Tokens of the body with the packet.
	bodies    map[string]string // For each run, the SHA-256 of all model calls with the switch SessionRank off.
	findings  io.Writer
	engineURL string
}

// TestCompiledPromptReplay is the replay of docs/reports/4.0/compiled-prompt.md on private records.
// ATLAS_COMPILED_PROMPT_REPLAY_RUNS names the folders of the runs, and each folder has a runs.jsonl.
// The test writes the place of each fault to the private file ATLAS_COMPILED_PROMPT_REPLAY_FINDINGS and prints only counts.
func TestCompiledPromptReplay(t *testing.T) {
	replay := openReplay(t)
	replay.eachRun(t, func(t *testing.T, records [][]byte) {
		run := newPromptRun(t, replay, false)
		run.send(t, records, run.compare)
	})
	replay.report(t)
}

func openReplay(t *testing.T) *promptReplay {
	if os.Getenv("ATLAS_COMPILED_PROMPT_REPLAY_RUNS") == "" {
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
	return &promptReplay{counts: map[string]int{}, bodies: map[string]string{}, findings: findings,
		engineURL: os.Getenv("ATLAS_COMPILED_PROMPT_REPLAY_ENGINE")}
}

// eachRun gives the records of each run to send. The runs are parallel, and eachRun waits for all of them.
func (r *promptReplay) eachRun(t *testing.T, send func(t *testing.T, records [][]byte)) {
	t.Run("runs", func(t *testing.T) {
		for _, folder := range filepath.SplitList(os.Getenv("ATLAS_COMPILED_PROMPT_REPLAY_RUNS")) {
			for i, line := range readLines(t, filepath.Join(folder, "runs.jsonl")) {
				var run struct {
					RequestsFile string `json:"requests_file"`
				}
				if err := json.Unmarshal(line, &run); err != nil || run.RequestsFile == "" {
					t.Fatalf("row %d names no requests file: %v", i, err)
				}
				t.Run(fmt.Sprintf("%s-%d", filepath.Base(folder), i), func(t *testing.T) {
					t.Parallel()
					send(t, readLines(t, filepath.Join(folder, run.RequestsFile)))
				})
			}
		}
	})
}

// report prints only counts.
func (r *promptReplay) report(t *testing.T) {
	for _, name := range slices.Sorted(maps.Keys(r.counts)) {
		t.Logf("%s: %d", name, r.counts[name])
	}
	for _, name := range zeroCounts {
		t.Logf("must be 0: %s: %d", name, r.counts[name])
		if r.counts[name] != 0 {
			t.Errorf("%s: %d, want 0", name, r.counts[name])
		}
	}
	if len(r.tokensOn) == 0 {
		t.Fatal("the replay sent no packet")
	}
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
	off, on, again position
	number         int    // The number of the client request in the run.
	reply          string // The recorded reply of the current request.
	sent           [][]byte
	counted        map[string][]byte // The answers of the engine to the counting calls of the current request.
	hadPacket      bool
}

type position struct {
	handler ChatCompletions
	server  *http.ServeMux
	dataDir string
	log     *bytes.Buffer
}

// newPromptRun compares the two positions of CompiledPrompt. With sessionRank, it compares the two positions of SessionRank,
// and CompiledPrompt is on in both.
func newPromptRun(t *testing.T, replay *promptReplay, sessionRank bool) *promptRun {
	run := &promptRun{promptReplay: replay, name: t.Name()}
	// The values of productHandler in cmd/atlas-endpoint, with the slot size of the records.
	newPosition := func(compiledPrompt, sessionRank bool) position {
		p := position{server: http.NewServeMux(), dataDir: t.TempDir(), log: &bytes.Buffer{}}
		p.handler = ChatCompletions{
			ClientKey: func() string { return "client" }, EngineURL: replay.engineURL, Transport: transportFunc(run.engine),
			Logger:     slog.New(slog.NewTextHandler(p.log, nil)),
			Sessions:   session.NewStore(session.Options{DataDir: p.dataDir, Compaction: profiles.Compaction}),
			FormChecks: true, Masking: true, ReturnCutReasoning: true, ContextTokens: 32768, OutputTokens: 4096,
			CompactionPrompts: profiles.Compaction.SummaryPrompts, TitleSystemPrompt: profiles.TitlePrompt,
			EngineSlots: 2, AgentSlot: true, SessionSlots: true, CompiledPrompt: compiledPrompt,
			SessionRank: sessionRank,
		}
		p.handler.Register(p.server)
		return p
	}
	run.off, run.on, run.again = newPosition(sessionRank, false), newPosition(true, sessionRank), newPosition(true, sessionRank)
	return run
}

// engine keeps a model call and gives the recorded reply. The real engine only counts tokens, one time for each text.
func (r *promptRun) engine(req *http.Request) (*http.Response, error) {
	var body []byte
	if req.Body != nil {
		body, _ = io.ReadAll(req.Body)
	}
	switch req.URL.Path {
	case chatPath:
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

// send sends the client requests of the run in their order. The records with the kind engine_call are requests of the endpoint itself.
func (r *promptRun) send(t *testing.T, records [][]byte, compare func(*testing.T, storedRequest)) {
	for _, line := range records {
		var record storedRequest
		if err := json.Unmarshal(line, &record); err != nil {
			t.Fatalf("a record cannot be read: %v", err)
		}
		if record.Kind != "engine_call" && len(record.Body) > 0 && string(record.Body) != "null" {
			compare(t, record)
		}
	}
}

// compare checks each model call of one client request with the switch CompiledPrompt off and on.
func (r *promptRun) compare(t *testing.T, request storedRequest) {
	off, on, ok := r.exchangeAll(t, request)
	r.mu.Lock()
	r.bodies[r.name] = fmt.Sprintf("%x", sha256.Sum256(encodeJSON([]any{r.bodies[r.name], off, on})))
	r.mu.Unlock()
	if !ok {
		return
	}
	r.countOutcome()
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
	r.sent = nil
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

// checkBody checks one model call. The call 0 is the client request, and each later call is a private repair.
func (r *promptRun) checkBody(t *testing.T, clientBody, off, on []byte, call int) {
	_, clientMessages := readBody(t, clientBody)
	masked, maskedMessages := readBody(t, off)
	sent, messages := readBody(t, on)
	place := slices.IndexFunc(messages, func(m openai.Message) bool {
		return m.Role == "user" && strings.HasPrefix(textOf(m.Content), packetStart)
	})
	if place < 0 {
		if !bytes.Equal(off, on) {
			r.fault("changed bodies with no packet")
		}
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
	r.checkKept(clientMessages[len(older):], kept)
	r.checkUserMessages(t, older, packet)
	for _, file := range ledger.Read(clientMessages, profiles.Tools, profiles.Compaction).Files {
		if !strings.Contains(packet, fmt.Sprintf("\nText of the file %q:\n", file.Path)) {
			continue
		}
		r.add("file copies sent", 1)
		if file.CanBeOld {
			r.fault("copies that can be old")
		}
	}
	r.countTokens(t, off, on, packet, call)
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

// checkKept expects the newest five steps, each message with the text and the calls that the client sent.
func (r *promptRun) checkKept(client, kept []openai.Message) {
	steps := 0
	for i, message := range kept {
		if len(message.ToolCalls) > 0 {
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

// checkUserMessages finds the user messages with a plain rule of its own: the carried messages in the file of the session
// store, and each older user row that does not start with a text of the client. The packet must have only these, in this order.
func (r *promptRun) checkUserMessages(t *testing.T, older []openai.Message, packet string) {
	var want []string
	client := append([]string{profiles.Compaction.Checkpoint}, profiles.Compaction.ClientRows...)
	client = append(client, profiles.Compaction.SummaryPrompts...)
	for _, message := range older {
		text := textOf(message.Content)
		if message.Role != "user" {
			continue
		}
		if strings.HasPrefix(strings.TrimSpace(text), profiles.Compaction.Checkpoint) {
			want = append(r.carriedTexts(t), want...)
		}
		if !slices.ContainsFunc(client, func(start string) bool { return strings.HasPrefix(strings.TrimSpace(text), start) }) {
			want = append(want, text)
		}
	}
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
