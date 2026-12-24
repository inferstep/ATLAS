package endpoint

import (
	"bytes"
	"encoding/json"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"regexp"
	"slices"
	"strings"
	"sync/atomic"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/logsafe"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

// The engine of these tests counts each byte of a request as one token.

const packetStart = "ATLAS made this message from the earlier part of this session."

var bigResult = strings.Repeat("old line\n", 2000) // 18,000 bytes, more than the size from which masking acts.

// sixSteps gives six steps. Only the first one is older than the kept part. It is a command with the given result.
func sixSteps(result string) [][]any {
	return [][]any{
		toolStep("call_1", "shell", "command", "make old", result),
		toolStep("call_2", "read", "path", "b.go", "Read file b.go, lines 1-1\n1: b"),
		toolStep("call_3", "read", "path", "c.go", "Read file c.go, lines 1-1\n1: c"),
		toolStep("call_4", "read", "path", "d.go", "Read file d.go, lines 1-1\n1: d"),
		toolStep("call_5", "read", "path", "e.go", "Read file e.go, lines 1-1\n1: e"),
		toolStep("call_6", "read", "path", "f.go", "Read file f.go, lines 1-1\n1: f"),
	}
}

// startEngineWithReplies counts tokens by byte and answers each chat request with the next reply.
func startEngineWithReplies(t *testing.T, replies ...string) (*httptest.Server, <-chan []byte) {
	t.Helper()
	chats := make(chan []byte, len(replies))
	var calls atomic.Int32
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/health" {
			return
		}
		if r.URL.Path != chatPath {
			countTokensByByte(w, r)
			return
		}
		body, _ := io.ReadAll(r.Body)
		call := int(calls.Add(1))
		if call > len(replies) {
			t.Errorf("the engine got chat call %d and has %d replies", call, len(replies))
			http.Error(w, "no reply", http.StatusBadRequest)
			return
		}
		chats <- body
		w.Header().Set("Content-Type", "application/json")
		if strings.HasPrefix(replies[call-1], "data: ") {
			w.Header().Set("Content-Type", "text/event-stream")
		}
		_, _ = io.WriteString(w, replies[call-1])
	}))
	t.Cleanup(engine.Close)
	return engine, chats
}

// messagesOf gives the messages of an engine request, each as its JSON text, and the text of the message with the packet.
func messagesOf(t *testing.T, body []byte) (messages []string, packet string) {
	t.Helper()
	var request struct{ Messages []json.RawMessage }
	if err := json.Unmarshal(body, &request); err != nil {
		t.Fatal(err)
	}
	for _, raw := range request.Messages {
		messages = append(messages, string(raw))
		var message struct {
			Role    string
			Content json.RawMessage
		}
		if err := json.Unmarshal(raw, &message); err != nil {
			t.Fatal(err)
		}
		if text := textOf(message.Content); message.Role == "user" && strings.HasPrefix(text, packetStart) {
			packet = text
		}
	}
	return messages, packet
}

func TestCompiledPromptReplacesTheMessagesBeforeTheNewestSteps(t *testing.T) {
	request := agentRequest(sixSteps(bigResult)...)
	engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.DiscardHandler),
		Masking: true, ContextTokens: 32768, CompiledPrompt: true,
	})

	postChatFrom(t, server, "Bearer client", recordedUserAgent, marshal(t, request))

	sent := <-chats
	messages, packet := messagesOf(t, sent)
	if !strings.Contains(packet, "# The current request of the user\n\nThe user wrote:\n```\nhello\n```\n") ||
		!strings.Contains(packet, "make old") {
		t.Errorf("the packet does not have the request and the command:\n%s", packet)
	}
	if len(sent) > compiledPromptTokens {
		t.Errorf("the request has %d tokens", len(sent))
	}
	// The packet is between the system message and the five newest steps. Each other part stays as the client sent it.
	old := request["messages"].([]any)
	want := request
	want["messages"] = append([]any{old[0], map[string]any{"role": "user", "content": packet}}, old[4:]...)
	if !jsonEqual(t, sent, marshal(t, want)) {
		t.Errorf("engine received\n%s", strings.Join(messages, "\n"))
	}
}

func TestTheSameRequestGivesTheSameBytes(t *testing.T) {
	request := marshal(t, agentRequest(sixSteps(bigResult)...))
	engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.DiscardHandler),
		Masking: true, ContextTokens: 32768, CompiledPrompt: true,
	})
	postChatFrom(t, server, "Bearer client", recordedUserAgent, request)
	first := <-chats

	for range 20 {
		postChatFrom(t, server, "Bearer client", recordedUserAgent, request)
		if sent := <-chats; !bytes.Equal(sent, first) {
			t.Fatalf("engine received\n%s\nand before\n%s", sent, first)
		}
	}
	if _, packet := messagesOf(t, first); packet == "" {
		t.Error("the request has no packet")
	}
}

// jsonEqual compares two JSON values. The order of the fields has no effect.
func jsonEqual(t *testing.T, a, b []byte) bool {
	t.Helper()
	var first, second map[string]json.RawMessage
	if json.Unmarshal(a, &first) != nil || json.Unmarshal(b, &second) != nil {
		t.Fatal("not a JSON object")
	}
	var firstMessages, secondMessages []map[string]json.RawMessage
	if json.Unmarshal(first["messages"], &firstMessages) != nil || json.Unmarshal(second["messages"], &secondMessages) != nil {
		t.Fatal("no messages")
	}
	first["messages"], second["messages"] = encodeJSON(firstMessages), encodeJSON(secondMessages)
	return bytes.Equal(encodeJSON(first), encodeJSON(second))
}

func TestCompiledPromptSwitchOffKeepsTheMaskedBytes(t *testing.T) {
	request := marshal(t, agentRequest(sixSteps(bigResult)...))
	// Masking replaces the results before the newest three.
	steps := sixSteps("[result removed: shell of make old, 2000 lines]")
	steps[1] = toolStep("call_2", "read", "path", "b.go", "[result removed: read of b.go, 2 lines]")
	steps[2] = toolStep("call_3", "read", "path", "c.go", "[result removed: read of c.go, 2 lines]")
	want := marshal(t, agentRequest(steps...))
	engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.DiscardHandler),
		Masking: true, ContextTokens: 32768,
	})

	postChatFrom(t, server, "Bearer client", recordedUserAgent, request)

	if sent := <-chats; !bytes.Equal(sent, want) {
		t.Errorf("engine received\n%s\nwant\n%s", sent, want)
	}
}

// Each of these requests gets the same bytes with the switch on as with the switch off.
func TestRequestsWithNoPacket(t *testing.T) {
	long := agentRequest(sixSteps(bigResult)...)
	noTools := agentRequest(sixSteps(bigResult)...)
	delete(noTools, "tools")
	title := agentRequest(sixSteps(bigResult)...)
	delete(title, "tools") // A title request has no tools.
	title["messages"].([]any)[0] = map[string]any{"role": "system", "content": profiles.TitlePrompt}
	compaction := agentRequest(append(sixSteps(bigResult), []any{
		map[string]any{"role": "user", "content": profiles.Compaction.SummaryPrompts[0] + " so far."}})...)
	image := agentRequest(sixSteps(bigResult)...)
	image["messages"].([]any)[1] = map[string]any{"role": "user", "content": []any{
		map[string]any{"type": "text", "text": "hello"},
		map[string]any{"type": "image_url", "image_url": map[string]any{"url": "data:image/png;base64,AAAA"}}}}
	keptPartTooLarge := sixSteps("short")
	keptPartTooLarge[5] = toolStep("call_6", "read", "path", "f.go", bigResult)

	for _, tc := range []struct {
		name      string
		userAgent string
		request   map[string]any
		outcome   string // The outcome in the log line of the packet. Empty: the endpoint does not try a packet.
	}{
		{"client with no profile", "other-client/1.0", long, ""},
		{"no tools", recordedUserAgent, noTools, ""},
		{"title request", recordedUserAgent, title, ""},
		{"compaction request", recordedUserAgent, compaction, ""},
		{"below 16,384 tokens", recordedUserAgent, agentRequest(sixSteps("short")...), ""},
		{"no step before the kept part", recordedUserAgent, agentRequest(append(sixSteps("")[1:5],
			toolStep("call_6", "read", "path", "f.go", bigResult))...), ""},
		{"image in an older user message", recordedUserAgent, image, "not_text"},
		{"kept part too large", recordedUserAgent, agentRequest(keptPartTooLarge...), "too_large"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
			var log bytes.Buffer
			handler := ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewTextHandler(&log, nil)),
				Masking: true, ContextTokens: 32768, TitleSystemPrompt: profiles.TitlePrompt, CompactionPrompts: profiles.Compaction.SummaryPrompts,
			}
			switchOff := newChatServer(t, handler)
			handler.CompiledPrompt = true
			switchOn := newChatServer(t, handler)

			postChatFrom(t, switchOff, "Bearer client", tc.userAgent, marshal(t, tc.request))
			postChatFrom(t, switchOn, "Bearer client", tc.userAgent, marshal(t, tc.request))

			if off, on := <-chats, <-chats; !bytes.Equal(off, on) {
				t.Errorf("with the switch on, the engine received\n%s\nwant\n%s", on, off)
			}
			if tried := strings.Contains(log.String(), "stage=compiled_prompt"); tried != (tc.outcome != "") {
				t.Errorf("packet tried: %t. The log:\n%s", tried, log.String())
			}
			if !strings.Contains(log.String(), "outcome="+tc.outcome) {
				t.Errorf("the log does not have the outcome %q:\n%s", tc.outcome, log.String())
			}
		})
	}
}

// Masking counts one time and the packet counts after it. A fault of the second count must not undo the masking.
func TestFailedCountOfThePacketKeepsTheMaskedRequest(t *testing.T) {
	for _, tc := range []struct {
		status  int
		outcome string
	}{
		{http.StatusInternalServerError, "count_failed"},
		{http.StatusServiceUnavailable, "engine_unavailable"},
	} {
		t.Run(tc.outcome, func(t *testing.T) {
			var counts atomic.Int32
			var received []byte
			engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				switch {
				case r.URL.Path == chatPath:
					received, _ = io.ReadAll(r.Body)
					_, _ = io.WriteString(w, `{"choices":[]}`)
				case r.URL.Path == "/apply-template" && counts.Add(1) > 1:
					w.WriteHeader(tc.status)
				default:
					countTokensByByte(w, r)
				}
			}))
			t.Cleanup(engine.Close)
			var log bytes.Buffer
			server := newChatServer(t, ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewTextHandler(&log, nil)),
				Masking: true, ContextTokens: 32768, CompiledPrompt: true,
			})

			resp, _ := postChatFrom(t, server, "Bearer client", recordedUserAgent, marshal(t, agentRequest(sixSteps(bigResult)...)))

			if resp.StatusCode != http.StatusOK || !bytes.Contains(received, []byte("[result removed: ")) ||
				bytes.Contains(received, []byte(packetStart)) {
				t.Errorf("status %d, the engine received\n%s\nwant the masked request", resp.StatusCode, received)
			}
			if !strings.Contains(log.String(), "stage=compiled_prompt") || !strings.Contains(log.String(), "outcome="+tc.outcome) {
				t.Errorf("the log does not have the outcome %q:\n%s", tc.outcome, log.String())
			}
		})
	}
}

// Of two file copies, only the one with the newest action fits. The packet leaves the other one out complete.
func TestThePacketLeavesOutTheOldestFileCopies(t *testing.T) {
	older := "1: " + strings.Repeat("a", 9000)
	newer := "1: " + strings.Repeat("b", 9000)
	steps := append([][]any{
		toolStep("call_a", "read", "path", "a.txt", "Read file a.txt, lines 1-1\n"+older),
		toolStep("call_b", "read", "path", "b.txt", "Read file b.txt, lines 1-1\n"+newer),
	}, sixSteps("short")[1:]...)
	engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.DiscardHandler),
		Masking: true, ContextTokens: 32768, CompiledPrompt: true,
	})

	postChatFrom(t, server, "Bearer client", recordedUserAgent, marshal(t, agentRequest(steps...)))

	_, packet := messagesOf(t, <-chats)
	if strings.Count(packet, "a.txt") != 1 || strings.Contains(packet, "aaaa") {
		t.Errorf("the packet must have the row of a.txt and no part of its text:\n%s", packet)
	}
	if !strings.Contains(packet, strings.Repeat("b", 9000)) {
		t.Errorf("the packet does not have the complete text of b.txt:\n%s", packet)
	}
}

func TestCompiledPromptKeepsTheWorkStateInTheLastMessage(t *testing.T) {
	steps := sixSteps(bigResult)
	steps[5] = toolStep("call_6", "edit", "path", "f.go", "Edit applied successfully.")
	engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.DiscardHandler),
		Masking: true, ContextTokens: 32768, CompiledPrompt: true, EvidenceChain: true,
	})

	postChatFrom(t, server, "Bearer client", recordedUserAgent, marshal(t, agentRequest(steps...)))

	messages, packet := messagesOf(t, <-chats)
	const block = "Work state of this turn"
	if packet == "" || strings.Count(strings.Join(messages, "\n"), block) != 1 || !strings.Contains(messages[len(messages)-1], block) {
		t.Errorf("want a packet and one work state block in the last message:\n%s", strings.Join(messages, "\n"))
	}
}

// afterCompaction gives the three requests of a session with a compaction. The last one has the summary and six steps.
func afterCompaction(t *testing.T, tools string) [][]byte {
	t.Helper()
	request := func(rows ...any) []byte {
		return marshal(t, map[string]any{"model": "test-model", "stream": true, "tools": json.RawMessage(tools), "messages": rows})
	}
	last := []any{systemRow, checkpointRow(inventedSummary)}
	for _, step := range sixSteps(bigResult) {
		last = append(last, step...)
	}
	return [][]byte{
		request(systemRow, workRow, workReply, correctionRow),
		request(systemRow, workRow, workReply, correctionRow, correctionReply, summaryPrompt),
		request(last...),
	}
}

func TestThePacketHasTheUserMessagesFromBeforeACompaction(t *testing.T) {
	for _, tc := range []struct {
		name       string
		formChecks bool
	}{{"checked path", true}, {"plain path", false}} {
		t.Run(tc.name, func(t *testing.T) {
			engine, chats := startEngineWithReplies(t, streamedReply(t, correctionReply.Content).body,
				streamedReply(t, inventedSummary).body, streamedReply(t, "Ready.").body)
			server := compactionServer(t, ChatCompletions{
				Logger: slog.New(slog.DiscardHandler), Masking: true, ContextTokens: 32768, CompiledPrompt: true, FormChecks: tc.formChecks,
				Sessions:  session.NewStore(session.Options{DataDir: t.TempDir(), Compaction: profiles.Compaction}),
				Transport: engineAt(t, engine),
			})

			for _, body := range afterCompaction(t, repairTools) {
				sendRecognized(t, server, body)
			}

			<-chats
			<-chats
			_, packet := messagesOf(t, <-chats)
			checkCarried(t, packet)
		})
	}
}

// checkCarried expects the typed messages from before the compaction and the summary, each one time, with their labels.
func checkCarried(t *testing.T, packet string) {
	t.Helper()
	for _, want := range []string{
		"The user wrote:\n```\n" + workRow.Content + "\n```\n",
		"# The current request of the user\n\nThe user wrote:\n```\n" + correctionRow.Content + "\n```\n",
		"The client, and not the user, wrote this summary:\n```\n" + checkpointRow(inventedSummary).Content + "\n```\n",
	} {
		if strings.Count(packet, want) != 1 {
			t.Errorf("the packet must have this text one time:\n%s\nthe packet:\n%s", want, packet)
		}
	}
}

func TestARepairCallKeepsThePacketAndItsAddedMessage(t *testing.T) {
	badReply := engineWire(t, repairMessage(cutArgs), "length", openai.Usage{CompletionTokens: 5}, true)
	engine, chats := startEngineWithReplies(t, streamedReply(t, correctionReply.Content).body, streamedReply(t, inventedSummary).body,
		badReply, engineWire(t, repairMessage(fixedArgs), "tool_calls", openai.Usage{CompletionTokens: 5}, true))
	server := compactionServer(t, ChatCompletions{
		Logger: slog.New(slog.DiscardHandler), Masking: true, ContextTokens: 32768, CompiledPrompt: true, FormChecks: true,
		Sessions:  session.NewStore(session.Options{DataDir: t.TempDir(), Compaction: profiles.Compaction}),
		Transport: engineAt(t, engine),
	})

	for _, body := range afterCompaction(t, repairTools) {
		sendRecognized(t, server, body)
	}

	<-chats
	<-chats
	first, _ := messagesOf(t, <-chats)
	repair, packet := messagesOf(t, <-chats)
	checkCarried(t, packet)
	if !slices.Equal(repair[:len(repair)-1], first) || !strings.Contains(repair[len(repair)-1], "Correct only the failed form.") {
		t.Errorf("the repair call must have the messages of the first call and then its added message:\n%s", strings.Join(repair, "\n"))
	}
}

func TestATextRepairKeepsThePacketAndItsAddedMessage(t *testing.T) {
	engine, chats := startEngineWithReplies(t, streamedReply(t, correctionReply.Content).body, streamedReply(t, inventedSummary).body,
		streamedReply(t, contentToCome).body, streamedReply(t, fullAnswer).body)
	server := compactionServer(t, ChatCompletions{
		Logger: slog.New(slog.DiscardHandler), Masking: true, ContextTokens: 32768, CompiledPrompt: true, FormChecks: true, TextGates: true,
		Sessions:  session.NewStore(session.Options{DataDir: t.TempDir(), Compaction: profiles.Compaction}),
		Transport: engineAt(t, engine),
	})

	// The text gate reads only the replies of a client whose tools match the profile.
	tools := `[{"type":"function","function":{"name":"read","parameters":{"type":"object","properties":{"path":{},"offset":{},"limit":{}}}}}]`
	for _, body := range afterCompaction(t, tools) {
		sendRecognized(t, server, body)
	}

	<-chats
	<-chats
	first, _ := messagesOf(t, <-chats)
	repair, packet := messagesOf(t, <-chats)
	checkCarried(t, packet)
	if !slices.Equal(repair[:len(repair)-1], first) || !strings.Contains(repair[len(repair)-1], contentToCome) {
		t.Errorf("the repair call must have the messages of the first call and then its added message:\n%s", strings.Join(repair, "\n"))
	}
}

// engineAt sends each engine call to the test engine. compactionServer sets an address that does not exist.
func engineAt(t *testing.T, engine *httptest.Server) http.RoundTripper {
	t.Helper()
	return transportFunc(func(r *http.Request) (*http.Response, error) {
		r = r.Clone(r.Context())
		r.URL.Host = strings.TrimPrefix(engine.URL, "http://")
		return http.DefaultTransport.RoundTrip(r)
	})
}

// sendRecognized sends body in one session of the client that the profile recognizes.
func sendRecognized(t *testing.T, server *httptest.Server, body []byte) {
	t.Helper()
	req := sessionPost(t, server, body)
	req.Header.Set("User-Agent", recordedUserAgent)
	resp, err := server.Client().Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	if reply, err := io.ReadAll(resp.Body); err != nil || resp.StatusCode != http.StatusOK {
		t.Fatalf("status %d, error %v, reply %s", resp.StatusCode, err, reply)
	}
}

func TestCompiledPromptLogHoldsOnlyNumbers(t *testing.T) {
	steps := sixSteps(bigResult)
	steps[0] = toolStep("call_1", "read", "path", "private-name.py", "Read file private-name.py, lines 1-1\n1: private-text")
	steps = append([][]any{toolStep("call_0", "shell", "command", "cat private-folder", bigResult)}, steps...)
	engine, _ := startEngine(t, http.StatusOK, `{"choices":[]}`)
	var log bytes.Buffer
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewTextHandler(logsafe.Writer{W: &log}, nil)),
		Masking: true, ContextTokens: 32768, CompiledPrompt: true,
	})

	postChatFrom(t, server, "Bearer client", recordedUserAgent, marshal(t, agentRequest(steps...)))

	want := regexp.MustCompile(`msg="chat request" request_id=\S+ stage=compiled_prompt duration_ms=\d+ outcome=sent sent=[1-9]\d+ copies=6 copies_left_out=0 cards=0 cards_left_out=0 rules=0 scope_left_out=false\n`)
	if !want.MatchString(log.String()) {
		t.Errorf("the log does not hold the line of the packet:\n%s", log.String())
	}
	if strings.Contains(log.String(), "private-") {
		t.Errorf("the log holds a private text:\n%s", log.String())
	}
}
