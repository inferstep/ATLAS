package endpoint

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"reflect"
	"slices"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/events"
	"github.com/itigges22/atlas-proxy/internal/logsafe"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

// countTokensByByte serves the counting routes of the engine. Each byte of the chat request is one token.
func countTokensByByte(w http.ResponseWriter, r *http.Request) {
	body, err := io.ReadAll(r.Body)
	if err != nil {
		http.Error(w, err.Error(), http.StatusBadRequest)
		return
	}
	if r.URL.Path == "/apply-template" {
		_ = json.NewEncoder(w).Encode(map[string]string{"prompt": string(body)})
		return
	}
	var tokenize struct {
		Content      string `json:"content"`
		AddSpecial   bool   `json:"add_special"`
		ParseSpecial bool   `json:"parse_special"`
	}
	if r.URL.Path != "/tokenize" || json.Unmarshal(body, &tokenize) != nil || !tokenize.AddSpecial || !tokenize.ParseSpecial {
		http.Error(w, "unexpected counting request", http.StatusBadRequest)
		return
	}
	_ = json.NewEncoder(w).Encode(map[string][]int{"tokens": make([]int, len(tokenize.Content))})
}

// startEngine counts tokens by byte. It sends each chat request body to the channel and answers it with the reply.
func startEngine(t *testing.T, status int, reply string) (*httptest.Server, <-chan []byte) {
	t.Helper()
	chats := make(chan []byte, 8)
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != chatPath {
			countTokensByByte(w, r)
			return
		}
		body, err := io.ReadAll(r.Body)
		if err != nil {
			t.Error(err)
		}
		chats <- body
		w.Header().Set("Content-Type", "application/json")
		if strings.HasPrefix(reply, "data: ") {
			w.Header().Set("Content-Type", "text/event-stream")
		}
		w.WriteHeader(status)
		_, _ = io.WriteString(w, reply)
	}))
	t.Cleanup(engine.Close)
	return engine, chats
}

// readStep is one assistant read call and its tool result.
func readStep(id, path, result string) []any {
	return []any{
		map[string]any{"role": "assistant", "content": nil, "tool_calls": []any{map[string]any{
			"id": id, "type": "function", "function": map[string]any{"name": "read", "arguments": `{"filePath":"` + path + `"}`},
		}}},
		map[string]any{"role": "tool", "tool_call_id": id, "content": result},
	}
}

// agentRequest has the system prompt and user request of the queue tests, the steps, and fields that only the engine knows.
func agentRequest(steps ...[]any) map[string]any {
	messages := []any{
		map[string]any{"role": "system", "content": "help"},
		map[string]any{"role": "user", "content": "hello", "client_field": "kept"},
	}
	for _, step := range steps {
		messages = append(messages, step...)
	}
	return map[string]any{
		"model": "test-model", "messages": messages, "max_tokens": 4096,
		"tools":             []any{map[string]any{"type": "function", "function": map[string]any{"name": "read"}}},
		"new_engine_option": json.RawMessage(`{"value":9007199254740993}`),
	}
}

func marshal(t *testing.T, value any) []byte {
	t.Helper()
	body, err := json.Marshal(value)
	if err != nil {
		t.Fatal(err)
	}
	return body
}

type maskRecord struct {
	Stage      string `json:"stage"`
	Outcome    string `json:"outcome"`
	Compaction bool   `json:"compaction"`
	Original   int    `json:"original"`
	Sent       int    `json:"sent"`
	Budget     int    `json:"budget"`
	Masked     int    `json:"masked_results"`
	Removed    int    `json:"removed_lines"`
	KeptSteps  int    `json:"kept_steps"`
}

func maskRecords(t *testing.T, log *bytes.Buffer) []maskRecord {
	t.Helper()
	var records []maskRecord
	for line := range bytes.Lines(log.Bytes()) {
		var record maskRecord
		if err := json.Unmarshal(line, &record); err != nil {
			t.Fatal(err)
		}
		if record.Stage == "mask" {
			records = append(records, record)
		}
	}
	return records
}

func TestMaskingSwitch(t *testing.T) {
	for _, masking := range []bool{false, true} {
		for _, stream := range []bool{false, true} {
			t.Run(fmt.Sprintf("masking=%v stream=%v", masking, stream), func(t *testing.T) { checkMaskingSwitch(t, masking, stream) })
		}
	}
}

func checkMaskingSwitch(t *testing.T, masking, stream bool) {
	request := func(oldest string) []byte {
		body := agentRequest(readStep("call_1", "big.go", oldest),
			readStep("call_2", "b.go", "b\n"), readStep("call_3", "c.go", "c\n"), readStep("call_4", "d.go", "d\n"))
		body["stream"] = stream
		return marshal(t, body)
	}
	reply := `{"choices":[{"message":{"role":"assistant","content":"done"}}],"engine_extension":1.00}`
	if stream {
		reply = "data: " + `{"choices":[{"delta":{"content":"done"}}],"engine_extension":1.00}` + "\n\n" + "data: [DONE]\n\n"
	}
	engine, chats := startEngine(t, http.StatusOK, reply)
	var log bytes.Buffer
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewJSONHandler(logsafe.Writer{W: &log}, nil)),
		Masking: masking, ContextTokens: 32768, OutputTokens: 4096,
	})
	original := request(strings.Repeat("old line\n", 2000))
	sub := events.Default.Subscribe()
	defer events.Default.Unsubscribe(sub)

	resp, got := postChat(t, server, "Bearer client", original)

	if resp.StatusCode != http.StatusOK || got != reply {
		t.Errorf("client received %s %q", resp.Status, got)
	}
	want, records := original, []maskRecord{}
	if masking {
		want = request("[result removed: read of big.go, 2000 lines]")
		records = []maskRecord{{Stage: "mask", Outcome: "masked", Original: len(original), Budget: 32768 - 4096, Masked: 1}}
	}
	if sent := <-chats; !bytes.Equal(sent, want) {
		t.Errorf("engine received\n%s\nwant\n%s", sent, want)
	}
	if got := maskRecords(t, &log); !slices.Equal(got, records) {
		t.Errorf("mask records = %+v, want %+v", got, records)
	}
	if n := len(stageEvents(drainEvents(t, sub), "mask", "masked")); n != 0 {
		t.Errorf("%d mask events for a normal masking run, want 0", n)
	}
}

func TestMaskingKeepsLastThreeResults(t *testing.T) {
	big := strings.Repeat("old line\n", 2000)
	twoCalls := []any{
		map[string]any{"role": "assistant", "content": nil, "tool_calls": []any{
			map[string]any{"id": "call_1", "type": "function", "function": map[string]any{"name": "read", "arguments": `{"filePath":"big.go"}`}},
			map[string]any{"id": "call_2", "type": "function", "function": map[string]any{"name": "bash", "arguments": `{"command":"ls"}`}},
		}},
		map[string]any{"role": "tool", "tool_call_id": "call_1", "content": big},
		map[string]any{"role": "tool", "tool_call_id": "call_2", "content": "a.go\nb.go\n"},
	}
	for _, tc := range []struct {
		name       string
		steps      [][]any
		maskedStep [][]any // The same steps after masking, or nil when the request stays the same.
	}{
		{
			name:  "three results",
			steps: [][]any{readStep("call_1", "big.go", big), readStep("call_2", "b.go", "b\n"), readStep("call_3", "c.go", "c\n")},
		},
		{
			name:  "four results, two from one turn",
			steps: [][]any{twoCalls, readStep("call_3", "c.go", "c\n"), readStep("call_4", "d.go", "d\n")},
			maskedStep: [][]any{
				{twoCalls[0], map[string]any{"role": "tool", "tool_call_id": "call_1", "content": "[result removed: read of big.go, 2000 lines]"}, twoCalls[2]},
				readStep("call_3", "c.go", "c\n"), readStep("call_4", "d.go", "d\n"),
			},
		},
		{
			name: "five results in a short history",
			steps: [][]any{readStep("call_1", "a.go", "a\n"), readStep("call_2", "b.go", "b\n"), readStep("call_3", "c.go", "c\n"),
				readStep("call_4", "d.go", "d\n"), readStep("call_5", "e.go", "e\n")},
		},
	} {
		t.Run(tc.name, func(t *testing.T) {
			engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
			server := newChatServer(t, ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL, Masking: true, ContextTokens: 32768,
			})
			original := marshal(t, agentRequest(tc.steps...))

			postChat(t, server, "Bearer client", original)

			want := original
			if tc.maskedStep != nil {
				want = marshal(t, agentRequest(tc.maskedStep...))
			}
			if sent := <-chats; !bytes.Equal(sent, want) {
				t.Errorf("engine received\n%s\nwant\n%s", sent, want)
			}
		})
	}
}

func TestRemovedLine(t *testing.T) {
	var messages []openai.Message
	err := json.Unmarshal([]byte(`[
		{"role":"assistant","tool_calls":[
			{"id":"a","function":{"name":"read","arguments":"{\"filePath\":\"src/app.py\"}"}},
			{"id":"b","function":{"name":"bash","arguments":"{\"command\":\"go test ./...\\r\\nrm -rf build\"}"}},
			{"id":"c","function":{"name":"grep","arguments":"{\"pattern\":\"first\\rsecond\\tthird\"}"}},
			{"id":"d","function":{"name":"","arguments":"not json"}},
			{"id":"e","function":{"name":"webfetch","arguments":"{\"url\":\"https://example.com/`+strings.Repeat("x", 120)+`\"}"}}
		]},
		{"role":"tool","tool_call_id":"a","content":"1\n2\n3"},
		{"role":"tool","tool_call_id":"b","content":"ok\r\nPASS\r\n"},
		{"role":"tool","tool_call_id":"c","content":"one\rtwo"},
		{"role":"tool","tool_call_id":"d","content":null},
		{"role":"tool","tool_call_id":"e","content":[{"type":"text","text":"page\n"},{"type":"text","text":"end"}]},
		{"role":"tool","tool_call_id":"missing","content":"x"},
		{"role":"tool","content":"x"},
		{"role":"assistant","tool_calls":[{"id":"a","function":{"name":"write","arguments":"{\"path\":\"other.py\"}"}}]},
		{"role":"tool","tool_call_id":"a","content":""}
	]`), &messages)
	if err != nil {
		t.Fatal(err)
	}
	want := map[int]string{
		1: "[result removed: read of src/app.py, 3 lines]",
		2: "[result removed: bash of go test ./... [...], 2 lines]",
		3: "[result removed: grep of first [...], 2 lines]",
		4: "[result removed: tool, 0 lines]",
		5: "[result removed: webfetch of https://example.com/" + strings.Repeat("x", 100) + " [...], 2 lines]",
		6: "[result removed: tool, 1 lines]",
		7: "[result removed: tool, 1 lines]",
		9: "[result removed: write of other.py, 0 lines]",
	}
	for i, line := range want {
		if got := removedLine(messages, i); got != line {
			t.Errorf("message %d: got %q, want %q", i, got, line)
		}
	}
}

func TestMaskingThreshold(t *testing.T) {
	request := func(oldest string) []byte {
		return marshal(t, agentRequest(readStep("call_1", "big.go", oldest), readStep("call_2", "b.go", "b\n"),
			readStep("call_3", "c.go", "c\n"), readStep("call_4", "d.go", "d\n")))
	}
	base := len(request(""))
	for _, size := range []int{maskFromTokens - 1, maskFromTokens} {
		t.Run(fmt.Sprint(size, " tokens"), func(t *testing.T) {
			engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
			var log bytes.Buffer
			server := newChatServer(t, ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewJSONHandler(&log, nil)),
				Masking: true, ContextTokens: 32768,
			})
			oldest := "a\n" + strings.Repeat("x", size-base-3) // The line break takes two bytes in JSON.
			original := request(oldest)
			if len(original) != size {
				t.Fatalf("request has %d tokens", len(original))
			}

			postChat(t, server, "Bearer client", original)

			want, outcome := original, "unchanged"
			if size >= maskFromTokens {
				want = request("[result removed: read of big.go, 2 lines]")
				outcome = "masked"
			}
			if sent := <-chats; !bytes.Equal(sent, want) {
				t.Errorf("engine received\n%s\nwant\n%s", sent, want)
			}
			if records := maskRecords(t, &log); len(records) != 1 || records[0].Outcome != outcome || records[0].Original != size {
				t.Errorf("mask records = %+v", records)
			}
		})
	}
}

func TestOverflowMasksOldResultsBelowThreshold(t *testing.T) {
	original := marshal(t, agentRequest(readStep("call_1", "old.go", strings.Repeat("old line\n", 300)),
		readStep("call_2", "b.go", "b\n"), readStep("call_3", "c.go", "c\n"), readStep("call_4", "d.go", "d\n")))
	masked := marshal(t, agentRequest(readStep("call_1", "old.go", "[result removed: read of old.go, 300 lines]"),
		readStep("call_2", "b.go", "b\n"), readStep("call_3", "c.go", "c\n"), readStep("call_4", "d.go", "d\n")))
	budget := len(original) - 1
	engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
	var log bytes.Buffer
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewJSONHandler(&log, nil)),
		Masking: true, ContextTokens: 4096 + budget, // The request asks for 4096 output tokens.
	})

	postChat(t, server, "Bearer client", original)

	if sent := <-chats; !bytes.Equal(sent, masked) {
		t.Errorf("engine received\n%s", sent)
	}
	want := maskRecord{Stage: "mask", Outcome: "overflow_masked", Original: len(original), Sent: len(masked), Budget: budget, Masked: 1}
	if records := maskRecords(t, &log); len(records) != 1 || records[0] != want {
		t.Errorf("mask records = %+v, want %+v", records, want)
	}
}

func TestOverflowCutsRecentResult(t *testing.T) {
	var lines []string
	for i := range 400 {
		lines = append(lines, fmt.Sprintf("line %d\n", i+1))
	}
	request := func(result string) []byte {
		body := agentRequest(readStep("call_1", "recent.go", result))
		delete(body, "max_tokens") // The configured output allowance applies.
		return marshal(t, body)
	}
	cut := func(removed int) []byte {
		head := (len(lines) - removed + 1) / 2
		tail := len(lines) - removed - head
		return request(strings.Join(lines[:head], "") + fmt.Sprintf("[%d lines removed by ATLAS]\n", removed) +
			strings.Join(lines[len(lines)-tail:], ""))
	}
	original := request(strings.Join(lines, ""))
	budget := len(cut(1)) - 1000
	engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
	var log bytes.Buffer
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewJSONHandler(&log, nil)),
		Masking: true, ContextTokens: 1000 + budget, OutputTokens: 1000,
	})

	postChat(t, server, "Bearer client", original)

	records := maskRecords(t, &log)
	if len(records) != 1 || records[0].Outcome != "overflow_cut" || records[0].Original != len(original) || records[0].Budget != budget {
		t.Fatalf("mask records = %+v", records)
	}
	removed, sent := records[0].Removed, <-chats
	if !bytes.Equal(sent, cut(removed)) || records[0].Sent != len(sent) || len(sent) > budget || len(cut(removed-1)) <= budget {
		t.Errorf("removed %d lines; engine received %d tokens for a budget of %d:\n%s", removed, len(sent), budget, sent)
	}
}

func TestTunedMaskingKeepsFiveSteps(t *testing.T) {
	big := strings.Repeat("old line\n", 2000)
	// Six steps. The second one is the oldest of the five newest steps, and it has two results.
	request := func(result1, result2, result3, result4 string) []byte {
		twoCalls := []any{
			map[string]any{"role": "assistant", "content": nil, "tool_calls": []any{
				map[string]any{"id": "call_2", "type": "function", "function": map[string]any{"name": "read", "arguments": `{"filePath":"b.go"}`}},
				map[string]any{"id": "call_3", "type": "function", "function": map[string]any{"name": "read", "arguments": `{"filePath":"c.go"}`}},
			}},
			map[string]any{"role": "tool", "tool_call_id": "call_2", "content": result2},
			map[string]any{"role": "tool", "tool_call_id": "call_3", "content": result3},
		}
		return marshal(t, agentRequest(readStep("call_1", "big.go", result1), twoCalls, readStep("call_4", "d.go", result4),
			readStep("call_5", "e.go", "e\n"), readStep("call_6", "f.go", "f\n"), readStep("call_7", "g.go", "g\n")))
	}
	original := request(big, "b\n", "c\n", "d\n")
	threeResultsKept := request("[result removed: read of big.go, 2000 lines]", "[result removed: read of b.go, 1 lines]",
		"[result removed: read of c.go, 1 lines]", "[result removed: read of d.go, 1 lines]")
	fiveStepsKept := request("[result removed: read of big.go, 2000 lines]", "b\n", "c\n", "d\n")
	for _, tc := range []struct {
		name           string
		masking, tuned bool
		userAgent      string
		want           []byte
	}{
		{"switch off", true, false, recordedUserAgent, threeResultsKept},
		{"switch on", true, true, recordedUserAgent, fiveStepsKept},
		{"switch on, client with no profile", true, true, "other-client/1.0", threeResultsKept},
		{"switch on, masking off", false, true, recordedUserAgent, original},
	} {
		t.Run(tc.name, func(t *testing.T) {
			engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
			server := newChatServer(t, ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL,
				Masking: tc.masking, MaskingTuned: tc.tuned, ContextTokens: 32768,
			})

			postChatFrom(t, server, "Bearer client", tc.userAgent, original)

			if sent := <-chats; !bytes.Equal(sent, tc.want) {
				t.Errorf("engine received\n%s\nwant\n%s", sent, tc.want)
			}
		})
	}
}

func TestTunedMaskingThreshold(t *testing.T) {
	request := func(result1, result2, result3 string) []byte {
		return marshal(t, agentRequest(readStep("call_1", "big.go", result1), readStep("call_2", "b.go", result2), readStep("call_3", "c.go", result3),
			readStep("call_4", "d.go", "d\n"), readStep("call_5", "e.go", "e\n"), readStep("call_6", "f.go", "f\n")))
	}
	base := len(request("", "b\n", "c\n"))
	belowThreshold := request(strings.Repeat("x", maskFromTokens-1-base), "b\n", "c\n")
	atThreshold := request(strings.Repeat("x", maskFromTokens-base), "b\n", "c\n")
	threeResultsKept := request("[result removed: read of big.go, 1 lines]", "[result removed: read of b.go, 1 lines]", "[result removed: read of c.go, 1 lines]")
	fiveStepsKept := request("[result removed: read of big.go, 1 lines]", "b\n", "c\n")
	for _, tc := range []struct {
		name           string
		tuned          bool
		original, want []byte
		keptSteps      int
	}{
		{"switch off, 16383 tokens", false, belowThreshold, belowThreshold, 0},
		{"switch on, 16383 tokens", true, belowThreshold, belowThreshold, 0},
		{"switch off, 16384 tokens", false, atThreshold, threeResultsKept, 0},
		{"switch on, 16384 tokens", true, atThreshold, fiveStepsKept, profiles.Client.MaskKeptSteps},
	} {
		t.Run(tc.name, func(t *testing.T) {
			engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
			var log bytes.Buffer
			server := newChatServer(t, ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewJSONHandler(&log, nil)),
				Masking: true, MaskingTuned: tc.tuned, ContextTokens: 32768,
			})

			postChatFrom(t, server, "Bearer client", recordedUserAgent, tc.original)

			if sent := <-chats; !bytes.Equal(sent, tc.want) {
				t.Errorf("engine received\n%s\nwant\n%s", sent, tc.want)
			}
			if records := maskRecords(t, &log); len(records) != 1 || records[0].KeptSteps != tc.keptSteps {
				t.Errorf("mask records = %+v, want %d kept steps", records, tc.keptSteps)
			}
		})
	}
}

// The five steps stay only when they fit. If they do not, the request is the same as with the switch off, so it fits too.
func TestTunedMaskingOverflow(t *testing.T) {
	request := func(result1, result2, result3, result6 string) []byte {
		return marshal(t, agentRequest(readStep("call_1", "a.go", result1), readStep("call_2", "b.go", result2), readStep("call_3", "c.go", result3),
			readStep("call_4", "d.go", "d\n"), readStep("call_5", "e.go", "e\n"), readStep("call_6", "f.go", result6)))
	}
	hundredLines, newest := strings.Repeat("old line\n", 100), strings.Repeat("new line\n", 200)
	original := request(hundredLines, hundredLines, "c\n", newest)
	fiveStepsKept := request("[result removed: read of a.go, 100 lines]", hundredLines, "c\n", newest)
	removed1, removed2, removed3 := "[result removed: read of a.go, 100 lines]", "[result removed: read of b.go, 100 lines]", "[result removed: read of c.go, 1 lines]"
	threeResultsKept := request(removed1, removed2, removed3, newest)
	// With a budget of this size, 4 is the smallest number of removed lines that fits.
	newestCut := request(removed1, removed2, removed3,
		strings.Repeat("new line\n", 98)+"[4 lines removed by ATLAS]\n"+strings.Repeat("new line\n", 98))
	for _, tc := range []struct {
		name    string
		tuned   bool
		budget  int
		want    []byte
		outcome string
		masked  int
		// The number of steps that the tuned rule kept, or 0 when the rule of the 3 newest results applied.
		keptSteps int
	}{
		{"switch off, five steps fit", false, len(fiveStepsKept), threeResultsKept, "overflow_masked", 3, 0},
		{"switch on, five steps fit", true, len(fiveStepsKept), fiveStepsKept, "overflow_masked", 1, profiles.Client.MaskKeptSteps},
		{"switch off, three results fit", false, len(fiveStepsKept) - 1, threeResultsKept, "overflow_masked", 3, 0},
		{"switch on, three results fit", true, len(fiveStepsKept) - 1, threeResultsKept, "overflow_masked", 3, 0},
		{"switch off, only a cut fits", false, len(newestCut), newestCut, "overflow_cut", 3, 0},
		{"switch on, only a cut fits", true, len(newestCut), newestCut, "overflow_cut", 3, 0},
	} {
		t.Run(tc.name, func(t *testing.T) {
			engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
			var log bytes.Buffer
			server := newChatServer(t, ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewJSONHandler(&log, nil)),
				Masking: true, MaskingTuned: tc.tuned, ContextTokens: 4096 + tc.budget, // The request asks for 4096 output tokens.
			})

			postChatFrom(t, server, "Bearer client", recordedUserAgent, original)

			sent := <-chats
			if !bytes.Equal(sent, tc.want) || len(sent) > tc.budget {
				t.Errorf("engine received %d tokens for a budget of %d\n%s\nwant\n%s", len(sent), tc.budget, sent, tc.want)
			}
			records := maskRecords(t, &log)
			if len(records) != 1 || records[0].Outcome != tc.outcome || records[0].Masked != tc.masked || records[0].Sent != len(sent) || records[0].KeptSteps != tc.keptSteps {
				t.Errorf("mask records = %+v, want outcome %s with %d masked results, %d tokens and %d kept steps", records, tc.outcome, tc.masked, len(sent), tc.keptSteps)
			}
		})
	}
}

func TestOverflowKeepsContextError(t *testing.T) {
	const contextError = `{"error":{"type":"exceed_context_size_error","message":"too long","n_ctx":32},"engine_extension":1.00}`
	for _, masking := range []bool{false, true} {
		t.Run(fmt.Sprintf("masking=%v", masking), func(t *testing.T) {
			original := marshal(t, agentRequest(readStep("call_1", "one-line.min.js", strings.Repeat("x", 5000))))
			engine, chats := startEngine(t, http.StatusBadRequest, contextError)
			var log bytes.Buffer
			server := newChatServer(t, ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewJSONHandler(&log, nil)),
				Masking: masking, ContextTokens: 4096 + 1000,
			})

			resp, got := postChat(t, server, "Bearer client", original)

			if resp.StatusCode != http.StatusBadRequest || got != contextError {
				t.Errorf("client received %s %q", resp.Status, got)
			}
			if sent := <-chats; !bytes.Equal(sent, original) || len(chats) != 0 {
				t.Errorf("engine received\n%s\nand %d more requests", sent, len(chats))
			}
			if records := maskRecords(t, &log); masking && (len(records) != 1 || records[0].Outcome != "overflow_unfitted") {
				t.Errorf("mask records = %+v", records)
			}
		})
	}
}

// Row "Engine is down when the request arrives": the client gets status 502. A token count that fails because the
// engine is down is no fault of masking, so with masking on, /events gets the same stages as with masking off.
func TestEngineDownWithMasking(t *testing.T) {
	refused := transportFunc(func(*http.Request) (*http.Response, error) { return nil, errors.New("connection refused") })
	loading := transportFunc(func(*http.Request) (*http.Response, error) {
		return wireResponse(http.StatusServiceUnavailable, `{"error":{"message":"Loading model"}}`), nil
	})
	for _, tc := range []struct {
		name            string
		engine          transportFunc
		checked, stream bool
	}{
		{"refused", refused, false, false},
		{"refused stream", refused, false, true},
		{"refused checked", refused, true, false},
		{"refused checked stream", refused, true, true},
		{"loading", loading, false, false},
		{"loading stream", loading, false, true},
		{"loading checked", loading, true, false},
		{"loading checked stream", loading, true, true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			request := agentRequest(readStep("call_1", "big.go", strings.Repeat("private request text\n", 300)))
			request["tools"] = json.RawMessage(readTools)
			request["stream"] = tc.stream
			stages := map[bool][]string{}
			for _, masking := range []bool{false, true} {
				mux := http.NewServeMux()
				ChatCompletions{
					ClientKey: func() string { return "client" }, EngineURL: "http://engine.invalid", Transport: tc.engine,
					FormChecks: tc.checked, Masking: masking, ContextTokens: 4096 + 1000,
					Sessions: session.NewStore(session.Options{Disabled: true}),
					Logger:   slog.New(slog.NewJSONHandler(io.Discard, nil)),
				}.Register(mux)
				req := httptest.NewRequest(http.MethodPost, chatPath, bytes.NewReader(marshal(t, request)))
				req.Header.Set("Authorization", "Bearer client")
				w := httptest.NewRecorder()
				sub := events.Default.Subscribe()

				mux.ServeHTTP(w, req)

				stages[masking] = eventSummaries(drainEvents(t, sub))
				events.Default.Unsubscribe(sub)
				if w.Code != http.StatusBadGateway {
					t.Errorf("masking=%t: client got %d, want %d", masking, w.Code, http.StatusBadGateway)
				}
			}
			if !reflect.DeepEqual(stages[true], stages[false]) {
				t.Errorf("stages with masking %q, want the stages without masking %q", stages[true], stages[false])
			}
		})
	}
}

func storedMessages(t *testing.T, path string) []openai.Message {
	t.Helper()
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	var messages []openai.Message
	for line := range bytes.Lines(data) {
		var row struct{ Message openai.Message }
		if err := json.Unmarshal(line, &row); err != nil {
			t.Fatal(err)
		}
		messages = append(messages, row.Message)
	}
	return messages
}

func TestMaskingKeepsSessionHistory(t *testing.T) {
	steps := [][]any{readStep("call_1", "big.go", strings.Repeat("old line\n", 2000)), readStep("call_2", "b.go", "b\n"),
		readStep("call_3", "c.go", "c\n"), readStep("call_4", "d.go", "d\n"), readStep("call_5", "e.go", "e\n"), readStep("call_6", "f.go", "f\n")}
	first := marshal(t, agentRequest(steps...))
	later := marshal(t, agentRequest(append(steps, readStep("call_7", "g.go", "g\n"))...))
	var original openai.Request
	if err := json.Unmarshal(later, &original); err != nil {
		t.Fatal(err)
	}
	for _, tuned := range []bool{false, true} {
		t.Run(fmt.Sprintf("tuned=%v", tuned), func(t *testing.T) {
			engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
			dir := t.TempDir()
			server := newChatServer(t, ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL, Masking: true, MaskingTuned: tuned, ContextTokens: 32768,
				Sessions: session.NewStore(session.Options{DataDir: dir}),
			})
			stored := filepath.Join(dir, "sessions", session.Identify("", http.Header{}, original.Messages).String(), "messages")

			for i, tc := range []struct {
				body []byte
				rows int
			}{{first, 14}, {first, 14}, {later, 16}} { // The second request is a retry.
				postChatFrom(t, server, "Bearer client", recordedUserAgent, tc.body)
				if sent := <-chats; !bytes.Contains(sent, []byte("[result removed: read of big.go, 2000 lines]")) {
					t.Fatalf("request %d was not masked", i)
				}
				if got := storedMessages(t, stored); !reflect.DeepEqual(got, original.Messages[:tc.rows]) {
					t.Errorf("request %d: session holds %+v, want the first %d original messages", i, got, tc.rows)
				}
			}
		})
	}
}

func TestMaskingLeavesOtherRequests(t *testing.T) {
	oldResults := agentRequest(readStep("call_1", "big.go", strings.Repeat("old line\n", 2000)),
		readStep("call_2", "b.go", "b\n"), readStep("call_3", "c.go", "c\n"), readStep("call_4", "d.go", "d\n"))
	delete(oldResults, "tools")
	chat := marshal(t, oldResults)
	oldResults["messages"].([]any)[0] = map[string]any{"role": "system", "content": profiles.TitlePrompt}
	title := marshal(t, oldResults)
	summary := marshal(t, map[string]any{"model": "test-model", "messages": []any{
		map[string]any{"role": "system", "content": "help"},
		map[string]any{"role": "user", "content": "The conversation as text"},
		map[string]any{"role": "user", "content": profiles.Compaction.SummaryPrompts[0] + " so far."},
	}})
	for _, tc := range []struct {
		name       string
		body       []byte
		records    int
		compaction bool
	}{
		{"chat without tools", chat, 0, false},
		{"title call", title, 0, false},
		// The tools decode, so the request is checked, and the engine gets it unchanged.
		{"unknown request", []byte(`{"messages":"not a list","tools":[{}]}`), 1, false},
		{"summary request without tools", summary, 1, true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
			var log bytes.Buffer
			server := newChatServer(t, ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewJSONHandler(&log, nil)),
				Masking: true, ContextTokens: 32768, TitleSystemPrompt: profiles.TitlePrompt, CompactionPrompts: profiles.Compaction.SummaryPrompts,
			})

			postChat(t, server, "Bearer client", tc.body)

			sent := <-chats
			if tc.name != "title call" && !bytes.Equal(sent, tc.body) {
				t.Errorf("engine received\n%s", sent)
			}
			if bytes.Contains(sent, []byte("[result removed")) {
				t.Errorf("engine received a masked request\n%s", sent)
			}
			records := maskRecords(t, &log)
			if len(records) != tc.records || tc.records == 1 && (records[0].Outcome != "unchanged" || records[0].Compaction != tc.compaction) {
				t.Errorf("mask records = %+v", records)
			}
		})
	}
}

func TestMaskingCompactionCall(t *testing.T) {
	request := func(result1, result2, result3 string) []byte {
		body := agentRequest(readStep("call_1", "big.go", result1), readStep("call_2", "b.go", result2), readStep("call_3", "c.go", result3),
			readStep("call_4", "d.go", "d\n"), readStep("call_5", "e.go", "e\n"), readStep("call_6", "f.go", "f\n"))
		delete(body, "tools")
		body["messages"] = append(body["messages"].([]any), map[string]any{"role": "user", "content": profiles.Compaction.SummaryPrompts[1] + "."})
		return marshal(t, body)
	}
	const removed = "[result removed: read of big.go, 2000 lines]"
	for _, tc := range []struct {
		name  string
		tuned bool
		want  []byte
	}{
		{"three results", false, request(removed, "[result removed: read of b.go, 1 lines]", "[result removed: read of c.go, 1 lines]")},
		{"five steps", true, request(removed, "b\n", "c\n")},
	} {
		t.Run(tc.name, func(t *testing.T) {
			engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
			var log bytes.Buffer
			server := newChatServer(t, ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewJSONHandler(&log, nil)),
				Masking: true, MaskingTuned: tc.tuned, ContextTokens: 32768, CompactionPrompts: profiles.Compaction.SummaryPrompts,
			})

			postChatFrom(t, server, "Bearer client", recordedUserAgent, request(strings.Repeat("old line\n", 2000), "b\n", "c\n"))

			if sent := <-chats; !bytes.Equal(sent, tc.want) {
				t.Errorf("engine received\n%s\nwant\n%s", sent, tc.want)
			}
			if records := maskRecords(t, &log); len(records) != 1 || records[0].Outcome != "masked" || !records[0].Compaction {
				t.Errorf("mask records = %+v", records)
			}
		})
	}
}

// slotEngine answers GET /props with propsStatus and the slot size, and counts tokens by byte.
// It sends each chat request body to the channel and answers it with an empty reply.
func slotEngine(t *testing.T, propsStatus, slotTokens int) (*httptest.Server, <-chan []byte) {
	t.Helper()
	chats := make(chan []byte, 8)
	engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/props":
			w.WriteHeader(propsStatus)
			_, _ = fmt.Fprintf(w, `{"default_generation_settings":{"n_ctx":%d},"total_slots":2}`, slotTokens)
		case chatPath:
			body, _ := io.ReadAll(r.Body)
			chats <- body
			_, _ = io.WriteString(w, `{"choices":[]}`)
		default:
			countTokensByByte(w, r)
		}
	}))
	t.Cleanup(engine.Close)
	return engine, chats
}

// With no ContextTokens, the budget of masking comes from the slot size of the running engine.
func TestMaskingReadsTheSlotSizeFromTheEngine(t *testing.T) {
	// The request asks for 4096 output tokens. Its old result has 2,700 tokens of the byte counter.
	request := marshal(t, agentRequest(readStep("call_1", "old.go", strings.Repeat("old line\n", 300)),
		readStep("call_2", "b.go", "b\n"), readStep("call_3", "c.go", "c\n"), readStep("call_4", "d.go", "d\n")))
	for _, tc := range []struct {
		slotTokens  int
		wantOutcome string
	}{
		{32768, "unchanged"},
		{4096 + 2000, "overflow_masked"},
	} {
		t.Run(tc.wantOutcome, func(t *testing.T) {
			engine, _ := slotEngine(t, http.StatusOK, tc.slotTokens)
			var log bytes.Buffer
			server := newChatServer(t, ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewJSONHandler(&log, nil)),
				Masking: true,
			})

			postChat(t, server, "Bearer client", request)

			records := maskRecords(t, &log)
			if len(records) != 1 || records[0].Outcome != tc.wantOutcome || records[0].Budget != tc.slotTokens-4096 {
				t.Errorf("mask records = %+v, want outcome %s and budget %d", records, tc.wantOutcome, tc.slotTokens-4096)
			}
		})
	}
}

// The engine answers the read of the slot size with status 503: the engine is unavailable, which is no fault of masking.
// Masking reports nothing on /events. The engine call that follows reports the outage.
func TestSlotSizeReadWithTheEngineUnavailable(t *testing.T) {
	request := marshal(t, agentRequest(readStep("call_1", "a.go", "a\n")))
	engine, _ := slotEngine(t, http.StatusServiceUnavailable, 32768)
	var log bytes.Buffer
	server := newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewJSONHandler(&log, nil)),
		Masking: true,
	})
	sub := events.Default.Subscribe()
	defer events.Default.Unsubscribe(sub)

	postChat(t, server, "Bearer client", request)

	if records := maskRecords(t, &log); len(records) != 1 || records[0].Outcome != "engine_unavailable" {
		t.Errorf("mask records = %+v, want one with the outcome engine_unavailable", records)
	}
	sent := drainEvents(t, sub)
	if mask, down := stageEvents(sent, "mask", "engine_unavailable"), stageEvents(sent, "level", "level_down"); len(mask)+len(down) != 0 {
		t.Errorf("events of masking = %v and %v, want none", mask, down)
	}
}

// Each other failed read of the slot size is a failed count: the request goes to Level 0 with the client body.
func TestSlotSizeReadFails(t *testing.T) {
	request := marshal(t, agentRequest(readStep("call_1", "a.go", "a\n")))
	for name, tc := range map[string]struct{ propsStatus, slotTokens int }{
		"props route missing": {http.StatusNotFound, 32768},
		"props without size":  {http.StatusOK, 0},
	} {
		t.Run(name, func(t *testing.T) {
			engine, chats := slotEngine(t, tc.propsStatus, tc.slotTokens)
			var log bytes.Buffer
			server := newChatServer(t, ChatCompletions{
				ClientKey: func() string { return "client" }, EngineURL: engine.URL, Logger: slog.New(slog.NewJSONHandler(&log, nil)),
				Masking: true,
			})
			sub := events.Default.Subscribe()
			defer events.Default.Unsubscribe(sub)

			postChat(t, server, "Bearer client", request)

			if records := maskRecords(t, &log); len(records) != 1 || records[0].Outcome != "count_failed" {
				t.Errorf("mask records = %+v, want one with the outcome count_failed", records)
			}
			if got := <-chats; !bytes.Equal(got, request) {
				t.Errorf("engine received\n%s\nwant the client body", got)
			}
			if n := levelDowns(t, sub); n != 1 {
				t.Errorf("level_down events = %d, want 1", n)
			}
		})
	}
}
