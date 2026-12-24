package endpoint

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"reflect"
	"slices"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/session"
)

// These tests use the request shapes of docs/reports/4.0/client-compaction.md with invented text.

type chatRow struct {
	Role    string `json:"role"`
	Content string `json:"content"`
}

var (
	systemRow       = chatRow{"system", "You help with a small Go project."}
	workRow         = chatRow{"user", "Add a flag that prints the version."}
	workReply       = chatRow{"assistant", "The flag -version prints the version now."}
	correctionRow   = chatRow{"user", "Call the flag --version, with two dashes."}
	correctionReply = chatRow{"assistant", "The flag is --version now."}
	summaryPrompt   = chatRow{"user", profiles.Compaction.SummaryPrompts[0] + " above into the template."}
)

const inventedSummary = "The user wants a --version flag with two dashes. The flag exists."

func checkpointRow(summary string) chatRow {
	rules := profiles.Compaction
	return chatRow{"user", rules.Checkpoint + "\n" + rules.SummaryStart + "\n" + summary + "\n" + rules.SummaryEnd +
		"\n</conversation-checkpoint>"}
}

func chatRequest(t *testing.T, withTools bool, rows ...chatRow) []byte {
	t.Helper()
	request := map[string]any{"model": "test-model", "stream": true, "messages": rows}
	if withTools {
		request["tools"] = []any{map[string]any{"type": "function", "function": map[string]string{"name": "read"}}}
	}
	body, err := json.Marshal(request)
	if err != nil {
		t.Fatal(err)
	}
	return body
}

// triggerRequests are the requests of a compaction that the client starts at its trigger: a work request,
// a correction, the summary request and the request after the summary. Its checkpoint holds summary.
func triggerRequests(t *testing.T, summary string) [][]byte {
	t.Helper()
	return [][]byte{
		chatRequest(t, true, systemRow, workRow),
		chatRequest(t, true, systemRow, workRow, workReply, correctionRow),
		chatRequest(t, true, systemRow, workRow, workReply, correctionRow, correctionReply, summaryPrompt),
		chatRequest(t, true, systemRow, checkpointRow(summary)),
	}
}

type engineReply struct {
	status      int
	contentType string
	body        string
}

// streamedReply is an engine stream with one text chunk, the finish reason and the end marker.
func streamedReply(t *testing.T, text string) engineReply {
	t.Helper()
	chunk, err := json.Marshal(map[string]any{"choices": []any{
		map[string]any{"index": 0, "delta": map[string]string{"role": "assistant", "content": text}},
	}})
	if err != nil {
		t.Fatal(err)
	}
	body := "data: " + string(chunk) + "\n\n" +
		`data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}` + "\n\n" +
		"data: [DONE]\n\n"
	return engineReply{status: http.StatusOK, contentType: "text/event-stream", body: body}
}

// triggerReplies answer the four trigger requests. The third reply is the summary.
func triggerReplies(t *testing.T) []engineReply {
	t.Helper()
	return []engineReply{
		streamedReply(t, workReply.Content), streamedReply(t, correctionReply.Content),
		streamedReply(t, inventedSummary), streamedReply(t, "Ready."),
	}
}

// fakeEngine answers the chat calls with its replies in order and keeps the bodies that it received.
type fakeEngine struct {
	mu       sync.Mutex
	replies  []engineReply
	received [][]byte
}

func (e *fakeEngine) RoundTrip(r *http.Request) (*http.Response, error) {
	if r.Method == http.MethodGet && r.URL.Path == "/health" {
		return &http.Response{StatusCode: http.StatusOK, Body: io.NopCloser(strings.NewReader("{}"))}, nil
	}
	body, err := io.ReadAll(r.Body)
	if err != nil {
		return nil, err
	}
	e.mu.Lock()
	defer e.mu.Unlock()
	e.received = append(e.received, body)
	if len(e.replies) == 0 {
		return nil, errors.New("the test gave the engine no reply for this call")
	}
	reply := e.replies[0]
	e.replies = e.replies[1:]
	return &http.Response{StatusCode: reply.status, Header: http.Header{"Content-Type": {reply.contentType}},
		Body: io.NopCloser(strings.NewReader(reply.body))}, nil
}

func (e *fakeEngine) bodies() [][]byte {
	e.mu.Lock()
	defer e.mu.Unlock()
	return slices.Clone(e.received)
}

// compactionServer serves h with the defaults of Register, also the session header of the client profile. A nil h.Sessions gets the store of Register.
func compactionServer(t *testing.T, h ChatCompletions) *httptest.Server {
	t.Helper()
	h.ClientKey = func() string { return "client" }
	h.EngineURL = "http://engine.invalid"
	mux := http.NewServeMux()
	h.Register(mux)
	server := httptest.NewServer(mux)
	// A busy computer can need more than 5 seconds.
	server.Client().Timeout = time.Minute
	t.Cleanup(server.Close)
	return server
}

func sessionPost(t *testing.T, server *httptest.Server, body []byte) *http.Request {
	t.Helper()
	req, err := http.NewRequest(http.MethodPost, server.URL+chatPath, bytes.NewReader(body))
	if err != nil {
		t.Fatal(err)
	}
	req.Header.Set("Authorization", "Bearer client")
	req.Header.Set("x-opencode-session-id", "ses_invented")
	return req
}

// sendChat sends body in one client session and returns the status and the bytes of the reply.
func sendChat(t *testing.T, server *httptest.Server, body []byte) (int, string) {
	t.Helper()
	resp, err := server.Client().Do(sessionPost(t, server, body))
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	reply, err := io.ReadAll(resp.Body)
	if err != nil {
		t.Fatal(err)
	}
	return resp.StatusCode, string(reply)
}

// savedEvents reads the events of one kind from the session files under dataDir.
func savedEvents(t *testing.T, dataDir string, kind session.EventKind) []session.Event {
	t.Helper()
	paths, err := filepath.Glob(filepath.Join(dataDir, "sessions", "*", "events"))
	if err != nil {
		t.Fatal(err)
	}
	var found []session.Event
	for _, path := range paths {
		file, err := os.Open(path)
		if err != nil {
			t.Fatal(err)
		}
		lines := bufio.NewScanner(file)
		for lines.Scan() {
			var event session.Event
			if err := json.Unmarshal(lines.Bytes(), &event); err != nil {
				t.Fatal(err)
			}
			if event.Kind == kind {
				found = append(found, event)
			}
		}
		_ = file.Close()
	}
	return found
}

func eventTexts(events []session.Event) []string {
	var texts []string
	for _, event := range events {
		texts = append(texts, event.Text)
	}
	return texts
}

var carriedTriggerFacts = []session.PathFact{
	{Kind: session.PinnedRequest, Text: workRow.Content, Source: session.FromBeforeCompaction},
	{Kind: session.Correction, Text: correctionRow.Content, Source: session.FromBeforeCompaction},
}

func TestCompactionCarriesTheFactsOfTheSummarizedPath(t *testing.T) {
	home := t.TempDir()
	t.Setenv("HOME", home) // The store that Register makes keeps its files under the home folder.
	engine := &fakeEngine{replies: triggerReplies(t)}
	server := compactionServer(t, ChatCompletions{Transport: engine})
	requests := triggerRequests(t, inventedSummary)

	for _, body := range requests {
		if status, reply := sendChat(t, server, body); status != http.StatusOK {
			t.Fatalf("status %d, reply %q", status, reply)
		}
	}

	dataDir := filepath.Join(home, ".local", "share", "atlas")
	compacted := savedEvents(t, dataDir, session.Compacted)
	if len(compacted) != 1 || !reflect.DeepEqual(compacted[0].Carried, carriedTriggerFacts) {
		t.Fatalf("compacted events = %+v, want one that carries %+v", compacted, carriedTriggerFacts)
	}
	// The summary request and the checkpoint give no fact.
	pinned, corrections := savedEvents(t, dataDir, session.PinnedRequest), savedEvents(t, dataDir, session.Correction)
	if len(pinned) != 1 || len(corrections) != 1 {
		t.Fatalf("pinned requests = %+v, corrections = %+v", pinned, corrections)
	}
	if !reflect.DeepEqual(engine.bodies(), requests) {
		t.Fatal("the engine did not receive the bytes that the client sent")
	}
}

func TestCompactionAfterTheRetryPromptCarriesTheFacts(t *testing.T) {
	dataDir := t.TempDir()
	notASummary := "I could not fill in the template."
	retryPrompt := chatRow{"user", profiles.Compaction.SummaryPrompts[2] + ". Fill it in now."}
	engine := &fakeEngine{replies: []engineReply{
		streamedReply(t, workReply.Content), streamedReply(t, correctionReply.Content),
		streamedReply(t, notASummary), streamedReply(t, inventedSummary), streamedReply(t, "Ready."),
	}}
	store := session.NewStore(session.Options{DataDir: dataDir, Compaction: profiles.Compaction})
	server := compactionServer(t, ChatCompletions{Sessions: store, Transport: engine})
	beforeSummary := []chatRow{systemRow, workRow, workReply, correctionRow, correctionReply, summaryPrompt}
	requests := [][]byte{
		chatRequest(t, true, systemRow, workRow),
		chatRequest(t, true, systemRow, workRow, workReply, correctionRow),
		chatRequest(t, true, beforeSummary...),
		chatRequest(t, true, append(beforeSummary, chatRow{"assistant", notASummary}, retryPrompt)...),
		chatRequest(t, true, systemRow, checkpointRow(inventedSummary)),
	}

	for _, body := range requests {
		if status, reply := sendChat(t, server, body); status != http.StatusOK {
			t.Fatalf("status %d, reply %q", status, reply)
		}
	}

	compacted := savedEvents(t, dataDir, session.Compacted)
	if len(compacted) != 1 || !reflect.DeepEqual(compacted[0].Carried, carriedTriggerFacts) {
		t.Fatalf("compacted events = %+v, want one that carries %+v", compacted, carriedTriggerFacts)
	}
	if !reflect.DeepEqual(engine.bodies(), requests) {
		t.Fatal("the engine did not receive the bytes that the client sent")
	}
}

func TestRecoverySummaryWithoutToolsRecordsACompaction(t *testing.T) {
	dataDir := t.TempDir()
	contextError := `{"error":{"code":400,"message":"request (3020 tokens) exceeds the available context size (1024 tokens), ` +
		`try increasing it","type":"exceed_context_size_error","n_prompt_tokens":3020,"n_ctx":1024}}`
	engine := &fakeEngine{replies: []engineReply{
		{status: http.StatusBadRequest, contentType: "application/json; charset=utf-8", body: contextError},
		streamedReply(t, inventedSummary), streamedReply(t, "Ready."),
	}}
	store := session.NewStore(session.Options{DataDir: dataDir, Compaction: profiles.Compaction})
	server := compactionServer(t, ChatCompletions{Sessions: store, Transport: engine})
	conversation := chatRow{"user", "[User]: " + workRow.Content + "\n\n[Assistant]: " + workReply.Content + "\n\n[User]: " + correctionRow.Content}
	requests := [][]byte{
		chatRequest(t, true, systemRow, workRow, workReply, correctionRow),
		chatRequest(t, false, systemRow, conversation, summaryPrompt),
		chatRequest(t, true, systemRow, checkpointRow(inventedSummary)),
	}

	status, reply := sendChat(t, server, requests[0])
	if status != http.StatusBadRequest || reply != contextError {
		t.Fatalf("status %d, reply %q, want the context error of the engine", status, reply)
	}
	for _, body := range requests[1:] {
		if status, reply := sendChat(t, server, body); status != http.StatusOK {
			t.Fatalf("status %d, reply %q", status, reply)
		}
	}

	// The path of the summary request holds no fact. Its conversation row holds the texts of the saved user messages.
	compacted := savedEvents(t, dataDir, session.Compacted)
	if len(compacted) != 1 || !reflect.DeepEqual(compacted[0].Carried, carriedTriggerFacts) {
		t.Fatalf("compacted events = %+v, want one that carries %+v", compacted, carriedTriggerFacts)
	}
	if !reflect.DeepEqual(engine.bodies(), requests) {
		t.Fatal("the engine did not receive the bytes that the client sent")
	}
}

func TestStorageOffKeepsTheBytesOfACompaction(t *testing.T) {
	onDir, offDir := t.TempDir(), t.TempDir()
	onEngine, offEngine := &fakeEngine{replies: triggerReplies(t)}, &fakeEngine{replies: triggerReplies(t)}
	onStore := session.NewStore(session.Options{DataDir: onDir, Compaction: profiles.Compaction})
	offStore := session.NewStore(session.Options{DataDir: offDir, Compaction: profiles.Compaction, Disabled: true})
	on := compactionServer(t, ChatCompletions{Sessions: onStore, Transport: onEngine})
	off := compactionServer(t, ChatCompletions{Sessions: offStore, Transport: offEngine})
	requests := triggerRequests(t, inventedSummary)

	for _, body := range requests {
		onStatus, onReply := sendChat(t, on, body)
		offStatus, offReply := sendChat(t, off, body)
		if offStatus != onStatus || offReply != onReply {
			t.Fatalf("storage off: %d %q, storage on: %d %q", offStatus, offReply, onStatus, onReply)
		}
	}

	if !reflect.DeepEqual(offEngine.bodies(), requests) || !reflect.DeepEqual(onEngine.bodies(), requests) {
		t.Fatal("the engine did not receive the bytes that the client sent")
	}
	if files, err := os.ReadDir(offDir); err != nil || len(files) != 0 {
		t.Fatalf("storage off wrote %v (%v)", files, err)
	}
	if offStore.Status() != session.StoreOff {
		t.Fatalf("status = %q, want %q", offStore.Status(), session.StoreOff)
	}
	if len(savedEvents(t, onDir, session.Compacted)) != 1 {
		t.Fatal("the same requests with storage on gave no compaction")
	}
}

func TestFailedSummaryRecordCarriesNothing(t *testing.T) {
	dataDir := t.TempDir()
	engine := &fakeEngine{replies: triggerReplies(t)}
	var messages string // The message log of the session. The first request makes it.
	var failRecord atomic.Bool
	transport := transportFunc(func(r *http.Request) (*http.Response, error) {
		if failRecord.Load() {
			// The store refuses a log that other users can read, so the reply record after this call fails.
			if err := os.Chmod(messages, 0o640); err != nil {
				t.Error(err)
			}
		}
		return engine.RoundTrip(r)
	})
	store := session.NewStore(session.Options{DataDir: dataDir, Compaction: profiles.Compaction})
	server := compactionServer(t, ChatCompletions{Sessions: store, Transport: transport})
	requests := triggerRequests(t, inventedSummary)
	sendChat(t, server, requests[0])
	sendChat(t, server, requests[1])
	logs, err := filepath.Glob(filepath.Join(dataDir, "sessions", "*", "messages"))
	if err != nil || len(logs) != 1 {
		t.Fatalf("message logs = %v (%v)", logs, err)
	}
	messages = logs[0]

	failRecord.Store(true)
	status, reply := sendChat(t, server, requests[2])
	failRecord.Store(false)
	if store.Status() != session.StoreOff {
		t.Fatal("the summary reply record did not fail")
	}
	if err := os.Chmod(messages, 0o600); err != nil {
		t.Fatal(err)
	}
	sendChat(t, server, requests[3])

	if status != http.StatusOK || reply != streamedReply(t, inventedSummary).body {
		t.Fatalf("status %d, reply %q, want the whole summary stream", status, reply)
	}
	if compacted := savedEvents(t, dataDir, session.Compacted); len(compacted) != 0 {
		t.Fatalf("compacted events = %+v, want none", compacted)
	}
	if !reflect.DeepEqual(engine.bodies(), requests) {
		t.Fatal("the engine did not receive the bytes that the client sent")
	}
}

func TestZeroCompactionRulesSwitchTheCarryOff(t *testing.T) {
	onDir, offDir := t.TempDir(), t.TempDir()
	onEngine, offEngine := &fakeEngine{replies: triggerReplies(t)}, &fakeEngine{replies: triggerReplies(t)}
	onStore := session.NewStore(session.Options{DataDir: onDir, Compaction: profiles.Compaction})
	offStore := session.NewStore(session.Options{DataDir: offDir})
	on := compactionServer(t, ChatCompletions{Sessions: onStore, Transport: onEngine})
	off := compactionServer(t, ChatCompletions{Sessions: offStore, Transport: offEngine})
	requests := triggerRequests(t, inventedSummary)

	for _, body := range requests {
		onStatus, onReply := sendChat(t, on, body)
		offStatus, offReply := sendChat(t, off, body)
		if offStatus != onStatus || offReply != onReply {
			t.Fatalf("switch off: %d %q, switch on: %d %q", offStatus, offReply, onStatus, onReply)
		}
	}

	if !reflect.DeepEqual(offEngine.bodies(), requests) || !reflect.DeepEqual(onEngine.bodies(), requests) {
		t.Fatal("the engine did not receive the bytes that the client sent")
	}
	if compacted := savedEvents(t, offDir, session.Compacted); len(compacted) != 0 {
		t.Fatalf("compacted events with zero rules = %+v, want none", compacted)
	}
	if len(savedEvents(t, onDir, session.Compacted)) != 1 {
		t.Fatal("the same requests with the rules gave no compaction")
	}
}

func TestCheckpointWithAnotherSummaryCarriesNothing(t *testing.T) {
	dataDir := t.TempDir()
	engine := &fakeEngine{replies: triggerReplies(t)}
	store := session.NewStore(session.Options{DataDir: dataDir, Compaction: profiles.Compaction})
	server := compactionServer(t, ChatCompletions{Sessions: store, Transport: engine})
	requests := triggerRequests(t, "A summary that the engine did not write.")

	for _, body := range requests {
		if status, reply := sendChat(t, server, body); status != http.StatusOK {
			t.Fatalf("status %d, reply %q", status, reply)
		}
	}

	if compacted := savedEvents(t, dataDir, session.Compacted); len(compacted) != 0 {
		t.Fatalf("compacted events = %+v, want none", compacted)
	}
	if !reflect.DeepEqual(engine.bodies(), requests) {
		t.Fatal("the engine did not receive the bytes that the client sent")
	}
}

func TestSummaryStreamWithAnErrorEventCarriesNothing(t *testing.T) {
	dataDir := t.TempDir()
	// The engine reports an error after the finish reason. The reply text is whole, but the stream failed.
	failedSummary := streamedReply(t, inventedSummary)
	failedSummary.body = strings.Replace(failedSummary.body, "data: [DONE]",
		`data: {"error":{"code":500,"message":"invented failure"}}`+"\n\ndata: [DONE]", 1)
	engine := &fakeEngine{replies: []engineReply{
		streamedReply(t, workReply.Content), streamedReply(t, correctionReply.Content), failedSummary, streamedReply(t, "Ready."),
	}}
	store := session.NewStore(session.Options{DataDir: dataDir, Compaction: profiles.Compaction})
	server := compactionServer(t, ChatCompletions{Sessions: store, Transport: engine})
	requests := triggerRequests(t, inventedSummary)

	for _, body := range requests {
		sendChat(t, server, body)
	}

	if compacted := savedEvents(t, dataDir, session.Compacted); len(compacted) != 0 {
		t.Fatalf("compacted events = %+v, want none", compacted)
	}
	if !reflect.DeepEqual(engine.bodies(), requests) {
		t.Fatal("the engine did not receive the bytes that the client sent")
	}
}

// clientThatLeft takes the headers of a reply and fails each write of its body.
type clientThatLeft struct{ header http.Header }

func (c *clientThatLeft) Header() http.Header       { return c.header }
func (c *clientThatLeft) WriteHeader(int)           {}
func (c *clientThatLeft) Flush()                    {}
func (c *clientThatLeft) Write([]byte) (int, error) { return 0, errors.New("the client left") }

func TestSummaryThatTheClientDidNotGetCarriesNothing(t *testing.T) {
	dataDir := t.TempDir()
	engine := &fakeEngine{replies: triggerReplies(t)}
	store := session.NewStore(session.Options{DataDir: dataDir, Compaction: profiles.Compaction})
	server := compactionServer(t, ChatCompletions{Sessions: store, Transport: engine})
	requests := triggerRequests(t, inventedSummary)

	sendChat(t, server, requests[0])
	sendChat(t, server, requests[1])
	// The engine sends the whole summary, but the client leaves before it gets the stream.
	server.Config.Handler.ServeHTTP(&clientThatLeft{header: http.Header{}}, sessionPost(t, server, requests[2]))
	sendChat(t, server, requests[3])

	if compacted := savedEvents(t, dataDir, session.Compacted); len(compacted) != 0 {
		t.Fatalf("compacted events = %+v, want none", compacted)
	}
	if !reflect.DeepEqual(engine.bodies(), requests) {
		t.Fatal("the engine did not receive the bytes that the client sent")
	}
}

func TestQueuedSummaryRequestRecordsItsReply(t *testing.T) {
	dataDir := t.TempDir()
	engine := &fakeEngine{replies: []engineReply{
		streamedReply(t, workReply.Content), streamedReply(t, inventedSummary), streamedReply(t, "Ready."),
	}}
	firstArrived, releaseFirst, healthAsked := make(chan struct{}), make(chan struct{}), make(chan struct{})
	transport := transportFunc(func(r *http.Request) (*http.Response, error) {
		if r.URL.Path == "/health" {
			close(healthAsked)
			return engine.RoundTrip(r)
		}
		if len(engine.bodies()) == 0 {
			// The first request holds the session until the summary request waits for it.
			close(firstArrived)
			<-releaseFirst
		}
		return engine.RoundTrip(r)
	})
	store := session.NewStore(session.Options{DataDir: dataDir, Compaction: profiles.Compaction})
	server := compactionServer(t, ChatCompletions{Sessions: store, Transport: transport})
	requests := [][]byte{
		chatRequest(t, true, systemRow, workRow),
		chatRequest(t, true, systemRow, workRow, workReply, summaryPrompt),
		chatRequest(t, true, systemRow, checkpointRow(inventedSummary)),
	}

	first := sessionPost(t, server, requests[0])
	firstDone := make(chan error, 1)
	go func() {
		resp, err := server.Client().Do(first)
		if err == nil {
			_, err = io.Copy(io.Discard, resp.Body)
			_ = resp.Body.Close()
		}
		firstDone <- err
	}()
	<-firstArrived
	go func() {
		<-healthAsked
		close(releaseFirst)
	}()
	status, reply := sendChat(t, server, requests[1])
	if err := <-firstDone; err != nil {
		t.Fatal(err)
	}
	sendChat(t, server, requests[2])

	if status != http.StatusOK || !strings.HasSuffix(reply, "data: [DONE]\n\n") {
		t.Fatalf("status %d, reply %q", status, reply)
	}
	want := []session.PathFact{{Kind: session.PinnedRequest, Text: workRow.Content, Source: session.FromBeforeCompaction}}
	compacted := savedEvents(t, dataDir, session.Compacted)
	if len(compacted) != 1 || !reflect.DeepEqual(compacted[0].Carried, want) {
		t.Fatalf("compacted events = %+v, want one that carries %+v", compacted, want)
	}
	if !reflect.DeepEqual(engine.bodies(), requests) {
		t.Fatal("the engine did not receive the bytes that the client sent")
	}
}

func TestUserFactsAreRecordedOncePerPath(t *testing.T) {
	secondCorrection := chatRow{"user", "Print the version on standard output."}
	for _, formChecks := range []bool{false, true} {
		dataDir := t.TempDir()
		engine := &fakeEngine{replies: []engineReply{
			streamedReply(t, workReply.Content), streamedReply(t, correctionReply.Content), streamedReply(t, "Done."),
		}}
		store := session.NewStore(session.Options{DataDir: dataDir, Compaction: profiles.Compaction})
		server := compactionServer(t, ChatCompletions{Sessions: store, Transport: engine, FormChecks: formChecks})

		sendChat(t, server, chatRequest(t, true, systemRow, workRow))
		sendChat(t, server, chatRequest(t, true, systemRow, workRow, workReply, correctionRow))
		sendChat(t, server, chatRequest(t, true, systemRow, workRow, workReply, correctionRow, correctionReply, secondCorrection))

		pinned := eventTexts(savedEvents(t, dataDir, session.PinnedRequest))
		corrections := eventTexts(savedEvents(t, dataDir, session.Correction))
		if !reflect.DeepEqual(pinned, []string{workRow.Content}) ||
			!reflect.DeepEqual(corrections, []string{correctionRow.Content, secondCorrection.Content}) {
			t.Fatalf("form checks %v: pinned requests = %q, corrections = %q", formChecks, pinned, corrections)
		}
	}
}

func TestSummaryPromptRowInALaterRequestGivesNoFact(t *testing.T) {
	dataDir := t.TempDir()
	engine := &fakeEngine{replies: []engineReply{streamedReply(t, "Ready.")}}
	store := session.NewStore(session.Options{DataDir: dataDir, Compaction: profiles.Compaction})
	server := compactionServer(t, ChatCompletions{Sessions: store, Transport: engine})
	// The client wrote this summary prompt, so it is not a correction by the user.
	body := chatRequest(t, true, systemRow, workRow, workReply, summaryPrompt, chatRow{"assistant", inventedSummary}, correctionRow)

	if status, reply := sendChat(t, server, body); status != http.StatusOK {
		t.Fatalf("status %d, reply %q", status, reply)
	}

	pinned := eventTexts(savedEvents(t, dataDir, session.PinnedRequest))
	corrections := eventTexts(savedEvents(t, dataDir, session.Correction))
	if !reflect.DeepEqual(pinned, []string{workRow.Content}) || !reflect.DeepEqual(corrections, []string{correctionRow.Content}) {
		t.Fatalf("pinned requests = %q, corrections = %q", pinned, corrections)
	}
}

func TestSummaryWithAnIncompleteToolCallCarriesNothing(t *testing.T) {
	dataDir := t.TempDir()
	const finish = `data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}` + "\n\n"
	// The only tool call has index 1, so no call has index 0 and the reply is incomplete.
	const toolCall = `data: {"choices":[{"index":0,"delta":{"tool_calls":[{"index":1,"id":"call_1","type":"function",` +
		`"function":{"name":"read","arguments":"{}"}}]}}]}` + "\n\n"
	incompleteSummary := streamedReply(t, inventedSummary)
	incompleteSummary.body = strings.Replace(incompleteSummary.body, finish, toolCall+finish, 1)
	engine := &fakeEngine{replies: []engineReply{
		streamedReply(t, workReply.Content), streamedReply(t, correctionReply.Content), incompleteSummary, streamedReply(t, "Ready."),
	}}
	store := session.NewStore(session.Options{DataDir: dataDir, Compaction: profiles.Compaction})
	server := compactionServer(t, ChatCompletions{Sessions: store, Transport: engine})
	requests := triggerRequests(t, inventedSummary)

	for _, body := range requests {
		if status, reply := sendChat(t, server, body); status != http.StatusOK {
			t.Fatalf("status %d, reply %q", status, reply)
		}
	}

	if compacted := savedEvents(t, dataDir, session.Compacted); len(compacted) != 0 {
		t.Fatalf("compacted events = %+v, want none", compacted)
	}
	if !reflect.DeepEqual(engine.bodies(), requests) {
		t.Fatal("the engine did not receive the bytes that the client sent")
	}
}

func TestRecoverySummaryStaysAtLevelZeroWithChecksOn(t *testing.T) {
	dataDir := t.TempDir()
	engine := &fakeEngine{replies: []engineReply{streamedReply(t, inventedSummary)}}
	store := session.NewStore(session.Options{DataDir: dataDir, Compaction: profiles.Compaction})
	server := compactionServer(t, ChatCompletions{Sessions: store, Transport: engine, FormChecks: true, LoopChecks: true})
	// The client sends the recovery summary without tools.
	conversation := chatRow{"user", "user: " + workRow.Content + "\nassistant: " + workReply.Content}
	body := chatRequest(t, false, systemRow, conversation, summaryPrompt)

	status, reply := sendChat(t, server, body)
	if status != http.StatusOK || reply != streamedReply(t, inventedSummary).body {
		t.Fatalf("status %d, reply %q, want the whole summary stream", status, reply)
	}
	if !reflect.DeepEqual(engine.bodies(), [][]byte{body}) {
		t.Fatal("the engine did not receive the bytes that the client sent")
	}
}

func TestLevelZeroRecordsNoReplyOfAnOrdinaryRequest(t *testing.T) {
	dataDir := t.TempDir()
	engine := &fakeEngine{replies: []engineReply{streamedReply(t, workReply.Content)}}
	store := session.NewStore(session.Options{DataDir: dataDir, Compaction: profiles.Compaction})
	server := compactionServer(t, ChatCompletions{Sessions: store, Transport: engine})

	if status, reply := sendChat(t, server, chatRequest(t, true, systemRow, workRow)); status != http.StatusOK {
		t.Fatalf("status %d, reply %q", status, reply)
	}

	logs, err := filepath.Glob(filepath.Join(dataDir, "sessions", "*", "messages"))
	if err != nil || len(logs) != 1 {
		t.Fatalf("message logs = %v (%v), want one", logs, err)
	}
	data, err := os.ReadFile(logs[0])
	if err != nil {
		t.Fatal(err)
	}
	// A reply row changes the store's retry rules, so an ordinary request must leave none.
	for _, line := range bytes.Split(bytes.TrimSpace(data), []byte("\n")) {
		var row struct{ Message struct{ Role string } }
		if err := json.Unmarshal(line, &row); err != nil {
			t.Fatal(err)
		}
		if row.Message.Role == "assistant" {
			t.Fatalf("messages file holds a reply row: %s", line)
		}
	}
}

func TestTypedMessageInTheCheckpointPartBecomesACorrection(t *testing.T) {
	dataDir := t.TempDir()
	typed := "Print the version on standard error."
	rules := profiles.Compaction
	checkpoint := chatRow{"user", rules.Checkpoint + "\n" + rules.SummaryStart + "\n" + inventedSummary + "\n" + rules.SummaryEnd + "\n" +
		rules.RecentStart + "\n" + rules.UserEntry + typed + "\n" + rules.RecentEnd + "\n</conversation-checkpoint>"}
	engine := &fakeEngine{replies: []engineReply{
		streamedReply(t, workReply.Content), streamedReply(t, inventedSummary), streamedReply(t, "Ready."),
	}}
	store := session.NewStore(session.Options{DataDir: dataDir, Compaction: rules})
	server := compactionServer(t, ChatCompletions{Sessions: store, Transport: engine})
	requests := [][]byte{
		chatRequest(t, true, systemRow, workRow),
		chatRequest(t, true, systemRow, workRow, workReply, summaryPrompt),
		chatRequest(t, true, systemRow, checkpoint),
	}

	for _, body := range requests {
		if status, reply := sendChat(t, server, body); status != http.StatusOK {
			t.Fatalf("status %d, reply %q", status, reply)
		}
	}

	if corrections := eventTexts(savedEvents(t, dataDir, session.Correction)); !reflect.DeepEqual(corrections, []string{typed}) {
		t.Fatalf("corrections = %q, want the typed message", corrections)
	}
	if !reflect.DeepEqual(engine.bodies(), requests) {
		t.Fatal("the engine did not receive the bytes that the client sent")
	}
}

func TestClientRowsGiveNoFact(t *testing.T) {
	outputLimitRow := chatRow{"user", profiles.Compaction.ClientRows[0] + " (stop reason: length). Break the work into smaller pieces."}
	requests := [][]byte{
		chatRequest(t, true, systemRow, workRow),
		chatRequest(t, true, systemRow, workRow, workReply, outputLimitRow),
		chatRequest(t, true, systemRow, workRow, workReply, outputLimitRow, correctionReply, correctionRow),
	}
	withoutClientRows := profiles.Compaction
	withoutClientRows.ClientRows = nil
	for _, position := range []struct {
		rules           session.CompactionRules
		wantCorrections []string
	}{
		{profiles.Compaction, []string{correctionRow.Content}},
		{withoutClientRows, []string{outputLimitRow.Content, correctionRow.Content}},
	} {
		dataDir := t.TempDir()
		engine := &fakeEngine{replies: []engineReply{
			streamedReply(t, workReply.Content), streamedReply(t, correctionReply.Content), streamedReply(t, "Done."),
		}}
		store := session.NewStore(session.Options{DataDir: dataDir, Compaction: position.rules})
		server := compactionServer(t, ChatCompletions{Sessions: store, Transport: engine})
		for _, body := range requests {
			sendChat(t, server, body)
		}

		corrections := eventTexts(savedEvents(t, dataDir, session.Correction))
		if !reflect.DeepEqual(corrections, position.wantCorrections) {
			t.Fatalf("client rows %q: corrections = %q, want %q", position.rules.ClientRows, corrections, position.wantCorrections)
		}
		if !reflect.DeepEqual(engine.bodies(), requests) {
			t.Fatal("the engine did not receive the bytes that the client sent")
		}
	}
}
