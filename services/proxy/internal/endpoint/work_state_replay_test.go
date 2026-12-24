package endpoint

import (
	"bufio"
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
)

const blockTitle = "Work state of this turn (facts from the messages):\n"

// clientTexts are the parts of the block that hold the text of the client or of the model.
var clientTexts = regexp.MustCompile(`(?m)^(- Changed files|- First error line of that test): .*$`)

// workStateReplay sends the stored requests of a client through the route. It answers each model call itself,
// and the real engine only counts tokens.
type workStateReplay struct {
	handler ChatCompletions
	server  *http.ServeMux
	sent    []byte // The last engine request.
	log     bytes.Buffer
	blocks  io.Writer // One JSON line for each request that was sent with a block.

	requests, withBlock, withNoChange, overBudget, leftOut, forbidden, addedChars int
}

// TestWorkStateReplay is the harm replay of docs/reports/4.0/evidence-chain-early-check.md on private records.
// ATLAS_WORK_STATE_REPLAY_RUNS names the folders of the runs, and each folder has a runs.jsonl.
// The test writes the private blocks to the file ATLAS_WORK_STATE_REPLAY_BLOCKS and prints only counts.
func TestWorkStateReplay(t *testing.T) {
	folders, engineURL := os.Getenv("ATLAS_WORK_STATE_REPLAY_RUNS"), os.Getenv("ATLAS_WORK_STATE_REPLAY_ENGINE")
	if folders == "" {
		t.Skip("ATLAS_WORK_STATE_REPLAY_RUNS names no folder")
	}
	blocks, err := os.OpenFile(os.Getenv("ATLAS_WORK_STATE_REPLAY_BLOCKS"), os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err != nil {
		t.Fatal(err)
	}
	defer func() {
		if err := blocks.Close(); err != nil {
			t.Errorf("the file of the blocks is not complete: %v", err)
		}
	}()
	replay := &workStateReplay{server: http.NewServeMux(), blocks: blocks}
	replay.handler = ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engineURL, Transport: transportFunc(replay.engine),
		Logger:  slog.New(slog.NewTextHandler(&replay.log, nil)),
		Masking: true, ReturnCutReasoning: true, EvidenceChain: true, ContextTokens: 32768, OutputTokens: 4096,
		TitleSystemPrompt: profiles.TitlePrompt, CompactionPrompts: profiles.Compaction.SummaryPrompts,
	}
	replay.handler.Register(replay.server)

	runs := 0
	for _, folder := range filepath.SplitList(folders) {
		for _, line := range readLines(t, filepath.Join(folder, "runs.jsonl")) {
			var run struct {
				RequestsFile string `json:"requests_file"`
			}
			if err := json.Unmarshal(line, &run); err != nil || run.RequestsFile == "" {
				t.Fatalf("a row of %s names no requests file: %v", folder, err)
			}
			name := filepath.Base(folder) + "/" + strings.TrimSuffix(filepath.Base(run.RequestsFile), ".jsonl")
			replay.sendRun(t, name, readLines(t, filepath.Join(folder, run.RequestsFile)))
			runs++
		}
	}

	t.Logf("runs %d, requests read %d, with a block %d, blocks in a turn with no change %d, over the budget with a block %d, "+
		"blocks left out for the budget %d, blocks with a forbidden word %d, added characters %d", runs, replay.requests, replay.withBlock,
		replay.withNoChange, replay.overBudget, replay.leftOut, replay.forbidden, replay.addedChars)
	if replay.withBlock == 0 || replay.withNoChange+replay.overBudget+replay.forbidden != 0 {
		t.Error("the replay stops the work state block")
	}
}

// engine keeps a model call and answers it. The other calls count tokens, and they go to the real engine.
func (r *workStateReplay) engine(req *http.Request) (*http.Response, error) {
	if req.URL.Path != chatPath {
		return http.DefaultTransport.RoundTrip(req)
	}
	body, err := io.ReadAll(req.Body)
	if err != nil {
		return nil, err
	}
	r.sent = body
	return wireResponse(http.StatusOK, `{"choices":[]}`), nil
}

// sendRun sends the client requests of one run. The records with the kind engine_call are requests of the endpoint itself.
func (r *workStateReplay) sendRun(t *testing.T, run string, records [][]byte) {
	number := 0
	for _, line := range records {
		var record struct {
			Kind string
			Body json.RawMessage
		}
		if err := json.Unmarshal(line, &record); err != nil {
			t.Fatal(err)
		}
		if record.Kind == "engine_call" || len(record.Body) == 0 {
			continue
		}
		number++
		r.requests++
		r.log.Reset()
		r.sent = nil
		request := httptest.NewRequest(http.MethodPost, chatPath, bytes.NewReader(record.Body))
		request.Header.Set("Authorization", "Bearer client")
		r.server.ServeHTTP(httptest.NewRecorder(), request)
		if r.sent == nil || strings.Contains(r.log.String(), "outcome=count_failed") || strings.Contains(r.log.String(), "outcome=engine_unavailable") {
			t.Fatalf("%s request %d: the engine got no counted request", run, number)
		}
		if strings.Contains(r.log.String(), "outcome=over_budget") {
			r.leftOut++
		}
		r.countBlock(t, run, number, record.Body)
	}
}

func (r *workStateReplay) countBlock(t *testing.T, run string, number int, clientBody []byte) {
	var client, sent openai.Request
	if json.Unmarshal(clientBody, &client) != nil || json.Unmarshal(r.sent, &sent) != nil || len(sent.Messages) == 0 {
		t.Fatalf("%s request %d: the messages could not be read", run, number)
	}
	before, block, found := strings.Cut(textOf(sent.Messages[len(sent.Messages)-1].Content), blockTitle)
	if !found {
		return
	}
	r.withBlock++
	r.addedChars += len([]rune(blockTitle+block)) + len("\n\n")
	if !strings.HasSuffix(before, "\n\n") || !hasAppliedChange(client.Messages) {
		r.withNoChange++
	}
	if forbiddenWords.MatchString(clientTexts.ReplaceAllString(block, "$1")) {
		r.forbidden++
	}
	tokens, err := r.handler.countTokens(context.Background(), r.sent)
	if err != nil {
		t.Fatal(err)
	}
	if tokens > r.handler.ContextTokens-r.handler.OutputTokens {
		r.overBudget++
	}
	order := sha256.Sum256(fmt.Appendf(nil, "1329:%s:%d", run, number))
	row, _ := json.Marshal(map[string]any{"order": fmt.Sprintf("%x", order), "run": run, "request": number, "block": blockTitle + block})
	if _, err := r.blocks.Write(append(row, '\n')); err != nil {
		t.Fatal(err)
	}
}

// hasAppliedChange looks for an applied change with a plain rule of its own: from the end of the messages back to the last
// typed user message, a result of the tool edit or write that is no error object.
func hasAppliedChange(messages []openai.Message) bool {
	applied := map[string]bool{} // By tool call identifier.
	for i := len(messages) - 1; i >= 0; i-- {
		message, text := messages[i], textOf(messages[i].Content)
		if message.Role == "tool" {
			applied[message.ToolCallID] = !strings.HasPrefix(text, `{"error"`)
		}
		for _, call := range message.ToolCalls {
			if (call.Function.Name == "edit" || call.Function.Name == "write") && applied[call.ID] {
				return true
			}
		}
		fromClient := func(start string) bool { return strings.HasPrefix(text, start) }
		if message.Role == "user" && !slices.ContainsFunc(profiles.Compaction.ClientRows, fromClient) {
			return false
		}
	}
	return false
}

func readLines(t *testing.T, path string) [][]byte {
	t.Helper()
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	var lines [][]byte
	scanner := bufio.NewScanner(bytes.NewReader(data))
	scanner.Buffer(nil, len(data)+1)
	for scanner.Scan() {
		lines = append(lines, bytes.Clone(scanner.Bytes()))
	}
	return lines
}
