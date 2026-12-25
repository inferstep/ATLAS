package endpoint

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
	"time"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
)

const privateSystemText = "Private system text. "

// startTask is the first request of a session. The user message names the session.
func startTask(session string) string {
	return fmt.Sprintf(`{"messages":[{"role":"system","content":%q},{"role":"user","content":%q}],`+
		`"tools":[{"type":"function","function":{"name":"read"}}]}`, strings.Repeat(privateSystemText, 200), session)
}

// savingEngine is an engine with slots and a slot folder. Each byte of a prompt is one token.
type savingEngine struct {
	folder       string // Empty: the engine started with no slot folder.
	model, build string
	refuses      string // The action on a slot that the engine refuses, or "".
	noRoom       bool   // A save of a slot with tokens fails, as when the file does not fit in the volume.
	slots        [2][]byte
	calls        []string // The actions on the slots, the evaluations and the chat requests, in their order.
	chats        []string // The bodies of the chat requests.
}

func (e *savingEngine) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	var request struct {
		Messages []struct{ Content string }
		Tools    json.RawMessage
		Content  string
		Prompt   []int
		Filename string
		Slot     int `json:"id_slot"`
	}
	body, _ := io.ReadAll(r.Body)
	_ = json.Unmarshal(body, &request)
	var slot int
	_, _ = fmt.Sscanf(r.URL.Path, "/slots/%d", &slot)
	switch action := r.URL.Query().Get("action"); {
	case r.URL.Path == "/props":
		_ = json.NewEncoder(w).Encode(map[string]string{"model_path": e.model, "build_info": e.build})
	case r.URL.Path == "/apply-template":
		prompt := request.Messages[0].Content + string(request.Tools)
		for _, message := range request.Messages[1:] {
			prompt += message.Content
		}
		_ = json.NewEncoder(w).Encode(map[string]string{"prompt": prompt})
	case r.URL.Path == "/tokenize":
		_ = json.NewEncoder(w).Encode(map[string][]int{"tokens": tokensOf(request.Content)})
	case r.URL.Path == "/completion":
		e.calls = append(e.calls, fmt.Sprintf("evaluate %d", request.Slot))
		e.slots[request.Slot] = make([]byte, len(request.Prompt))
		for i, token := range request.Prompt {
			e.slots[request.Slot][i] = byte(token)
		}
		_, _ = io.WriteString(w, `{}`)
	case r.URL.Path == chatPath:
		e.calls = append(e.calls, fmt.Sprintf("chat %d", request.Slot))
		e.chats = append(e.chats, string(body))
		_, _ = io.WriteString(w, `{"choices":[]}`)
	case action != "":
		e.calls = append(e.calls, fmt.Sprintf("%s %d", action, slot))
		e.act(w, action, slot, request.Filename)
	default:
		http.NotFound(w, r)
	}
}

func (e *savingEngine) act(w http.ResponseWriter, action string, slot int, name string) {
	if action == "erase" {
		e.slots[slot] = nil
		_, _ = io.WriteString(w, `{}`)
		return
	}
	if action == "save" && e.noRoom && len(e.slots[slot]) > 0 { // The save of the empty slot still works.
		http.Error(w, "no room", http.StatusBadRequest)
		return
	}
	folder, err := os.OpenRoot(e.folder) // An engine with no slot folder gives an error here.
	if err != nil || action == e.refuses {
		http.Error(w, "refused", http.StatusBadRequest)
		return
	}
	defer func() { _ = folder.Close() }()
	if action == "save" {
		file, _ := folder.OpenFile(name, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0o600)
		_, _ = file.Write(slices.Concat(e.slots[slot], checkpointMark, []byte("checkpoints")))
		_ = file.Close()
		_, _ = fmt.Fprintf(w, `{"n_saved":%d}`, len(e.slots[slot]))
		return
	}
	file, err := folder.OpenFile(name, os.O_RDONLY, 0)
	if err != nil {
		http.Error(w, "refused", http.StatusBadRequest)
		return
	}
	defer func() { _ = file.Close() }()
	state, _ := io.ReadAll(file)
	e.slots[slot] = state
	_, _ = fmt.Fprintf(w, `{"n_restored":%d}`, len(state))
}

func tokensOf(text string) []int {
	tokens := make([]int, len(text))
	for i := range len(text) {
		tokens[i] = int(text[i])
	}
	return tokens
}

// savedStartEndpoint serves an endpoint with the saved start on, and an engine that uses its folder.
// post sends a request, checks that the client gets a reply, and gives the calls that the engine got for it.
func savedStartEndpoint(t *testing.T) (engine *savingEngine, h *ChatCompletions, post func(body string) []string, log *bytes.Buffer) {
	t.Helper()
	log = &bytes.Buffer{}
	engine = &savingEngine{folder: t.TempDir(), model: "model.gguf", build: "b1"}
	engineServer := httptest.NewServer(engine)
	t.Cleanup(engineServer.Close)
	h = &ChatCompletions{
		ClientKey: func() string { return "key" }, EngineURL: engineServer.URL, Logger: slog.New(slog.NewJSONHandler(log, nil)),
		AgentSlot: true, SessionSlots: true, EngineSlots: 2, SavedStart: true, SavedStartFolder: engine.folder,
		TitleSystemPrompt: profiles.TitlePrompt,
	}
	var mux *http.ServeMux
	post = func(body string) []string {
		t.Helper()
		if mux == nil { // The first request comes after the test changed the endpoint.
			mux = http.NewServeMux()
			h.Register(mux)
		}
		engine.calls = nil
		request := httptest.NewRequest(http.MethodPost, chatPath, strings.NewReader(body))
		request.Header.Set("Authorization", "Bearer key")
		reply := httptest.NewRecorder()
		mux.ServeHTTP(reply, request)
		if reply.Code != http.StatusOK {
			t.Fatalf("status %d, want 200: %s", reply.Code, reply.Body)
		}
		return engine.calls
	}
	return engine, h, post, log
}

func savedFiles(t *testing.T, folder string) []string {
	t.Helper()
	files, err := filepath.Glob(filepath.Join(folder, "*"))
	if err != nil {
		t.Fatal(err)
	}
	return files
}

// The check save shows that the engine uses the folder. Then the endpoint makes the file and restores it.
var (
	makesFile    = []string{"erase 0", "save 0", "evaluate 0", "save 0", "erase 0", "restore 0", "chat 0"}
	restoresFile = []string{"restore 1", "chat 1"}
)

func TestSavedStartOfNewSessions(t *testing.T) {
	engine, _, post, log := savedStartEndpoint(t)
	laterTurn := strings.Replace(startTask("A"), `],"tools"`, `,{"role":"assistant","content":"Done."},{"role":"user","content":"More."}],"tools"`, 1)

	for _, step := range []struct {
		name, request string
		want          []string
	}{
		{"the first session makes the file", startTask("A"), makesFile},
		{"a new session restores it", startTask("B"), restoresFile},
		{"a later turn does not", laterTurn, []string{"chat 0"}},
		{"the slot already holds Part 1", startTask("C"), []string{"chat 1"}},
		{"a title replaces Part 1 in slot 0", string(recordedTitle(t)), []string{"chat 0"}},
		{"so the next session restores it", startTask("D"), []string{"restore 0", "chat 0"}},
	} {
		if got := post(step.request); !slices.Equal(got, step.want) {
			t.Errorf("%s: the engine got %q, want %q", step.name, got, step.want)
		}
	}

	files := savedFiles(t, engine.folder)
	if len(files) != 1 {
		t.Fatalf("files = %q, want one", files)
	}
	content, err := os.ReadFile(files[0])
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(string(content), privateSystemText) || bytes.Contains(content, checkpointMark) {
		t.Error("the file must hold Part 1 and no checkpoints")
	}
	if !strings.Contains(log.String(), `"stage":"saved_start",`) {
		t.Errorf("the log does not show the saved start:\n%s", log)
	}
	if strings.Contains(log.String(), "Private") {
		t.Errorf("the log holds text of the request:\n%s", log)
	}
}

func TestSavedStartOffSendsOnlyTheChatRequests(t *testing.T) {
	withSwitchOn, _, postOn, _ := savedStartEndpoint(t)
	postOn(startTask("A"))
	withSwitchOff, h, postOff, _ := savedStartEndpoint(t)
	h.SavedStart = false

	if got := postOff(startTask("A")); !slices.Equal(got, []string{"chat 0"}) {
		t.Errorf("the engine got %q, want only the chat request", got)
	}
	if !slices.Equal(withSwitchOff.chats, withSwitchOn.chats) {
		t.Errorf("the chat requests differ:\noff %q\non  %q", withSwitchOff.chats, withSwitchOn.chats)
	}
}

func TestSavedStartNeedsTheSamePartOneModelAndBuild(t *testing.T) {
	for _, tc := range []struct {
		name    string
		change  func(engine *savingEngine)
		request string
	}{
		{"system text", func(*savingEngine) {}, strings.Replace(startTask("B"), "Private", "Other", 1)},
		{"tool definition", func(*savingEngine) {}, strings.Replace(startTask("B"), `"read"`, `"write"`, 1)},
		{"model", func(e *savingEngine) { e.model = "other.gguf" }, startTask("B")},
		{"engine build", func(e *savingEngine) { e.build = "b2" }, startTask("B")},
	} {
		t.Run(tc.name, func(t *testing.T) {
			engine, _, post, _ := savedStartEndpoint(t)
			post(startTask("A"))
			tc.change(engine)

			if got := post(tc.request); !slices.Contains(got, "evaluate 1") {
				t.Errorf("the engine got %q, want a new file", got)
			}
			if files := savedFiles(t, engine.folder); len(files) != 2 {
				t.Errorf("files = %q, want two", files)
			}
		})
	}
}

// TestSavedStartFaults changes the engine or the file after session A made it. Session B must get its reply without the file.
func TestSavedStartFaults(t *testing.T) {
	onlyFile := func(t *testing.T, engine *savingEngine) string { return savedFiles(t, engine.folder)[0] }
	for _, tc := range []struct {
		name  string
		fault func(t *testing.T, engine *savingEngine)
		want  []string
	}{
		{"missing file and no slot folder", func(t *testing.T, e *savingEngine) {
			_ = os.Remove(onlyFile(t, e))
			e.folder = ""
		}, []string{"erase 1", "save 1", "chat 1"}},
		{"missing file and an engine with another folder", func(t *testing.T, e *savingEngine) {
			_ = os.Remove(onlyFile(t, e))
			e.folder = t.TempDir()
		}, []string{"erase 1", "save 1", "chat 1"}},
		{"cut file", func(t *testing.T, e *savingEngine) { _ = os.Truncate(onlyFile(t, e), 100) }, restoresFile},
		{"refused restore", func(_ *testing.T, e *savingEngine) { e.refuses = "restore" }, restoresFile},
	} {
		t.Run(tc.name, func(t *testing.T) {
			engine, h, post, _ := savedStartEndpoint(t)
			post(startTask("A"))
			tc.fault(t, engine)

			if got := post(startTask("B")); !slices.Equal(got, tc.want) {
				t.Errorf("the engine got %q, want %q", got, tc.want)
			}
			if files := savedFiles(t, h.SavedStartFolder); len(files) != 0 {
				t.Errorf("files = %q, want none: the endpoint removes a file that the engine cannot use", files)
			}
		})
	}
}

// One failed save stops new files: the next new session does not try to make a file again.
func TestSavedStartStopsMakingFilesAfterOneFailedSave(t *testing.T) {
	engine, _, post, log := savedStartEndpoint(t)
	engine.noRoom = true

	wantFirst := []string{"erase 0", "save 0", "evaluate 0", "save 0", "chat 0"}
	if got := post(startTask("A")); !slices.Equal(got, wantFirst) {
		t.Errorf("the first new session: the engine got %q, want %q", got, wantFirst)
	}
	if got := post(startTask("B")); !slices.Equal(got, []string{"chat 1"}) {
		t.Errorf("the second new session: the engine got %q, want only the chat request on the other slot", got)
	}

	failed := 0
	for _, line := range strings.Split(log.String(), "\n") {
		if strings.Contains(line, `"stage":"saved_start_file"`) && strings.Contains(line, `"outcome":"failed"`) {
			failed++
		}
	}
	if failed != 1 {
		t.Errorf("the log holds %d failed saved_start_file stages, want one:\n%s", failed, log)
	}
	if files := savedFiles(t, engine.folder); len(files) != 0 {
		t.Errorf("files = %q, want none", files)
	}
}

func TestSavedStartsKeepTheNewestFiles(t *testing.T) {
	engine, _, post, _ := savedStartEndpoint(t)
	post(startTask("A"))
	oldest := savedFiles(t, engine.folder)[0]
	if err := os.Chtimes(oldest, time.Time{}, time.Now().Add(-time.Hour)); err != nil {
		t.Fatal(err)
	}

	post(strings.Replace(startTask("B"), "Private", "Second", 1))
	post(strings.Replace(startTask("C"), "Private", "Third", 1))

	files := savedFiles(t, engine.folder)
	if len(files) != savedStartFiles || slices.Contains(files, oldest) {
		t.Errorf("files = %q, want the %d newest without %s", files, savedStartFiles, oldest)
	}
}

// A mark can lie across two blocks of the read.
func TestRemoveCheckpointsAcrossBlocks(t *testing.T) {
	path := t.TempDir()
	const stateSize = 1<<20 - 3
	if err := os.WriteFile(filepath.Join(path, "slot"), slices.Concat(make([]byte, stateSize), checkpointMark, make([]byte, 1<<20)), 0o600); err != nil {
		t.Fatal(err)
	}
	folder, err := os.OpenRoot(path)
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = folder.Close() }()

	if err := removeCheckpoints(folder, "slot"); err != nil {
		t.Fatal(err)
	}

	if info, err := folder.Stat("slot"); err != nil || info.Size() != stateSize {
		t.Errorf("the file is %v (error %v), want %d bytes", info, err, stateSize)
	}
}
