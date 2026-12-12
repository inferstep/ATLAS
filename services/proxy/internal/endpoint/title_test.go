package endpoint

import (
	"bytes"
	"encoding/json"
	"io"
	"log/slog"
	"maps"
	"net/http"
	"net/http/httptest"
	"os"
	"reflect"
	"strings"
	"sync"
	"sync/atomic"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/logsafe"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
)

func recordedTitle(t *testing.T) []byte {
	t.Helper()
	body, err := os.ReadFile("../../../../tests/conformance/opencode/2.2.7-title.json")
	if err != nil {
		t.Fatal(err)
	}
	return body
}

func titleServer(t *testing.T, h ChatCompletions, engine http.HandlerFunc) *httptest.Server {
	t.Helper()
	upstream := httptest.NewServer(engine)
	t.Cleanup(upstream.Close)
	h.ClientKey = func() string { return "client" }
	h.EngineURL = upstream.URL
	return newChatServer(t, h)
}

func jsonFields(t *testing.T, body []byte) map[string]json.RawMessage {
	t.Helper()
	var fields map[string]json.RawMessage
	if err := json.Unmarshal(body, &fields); err != nil {
		t.Fatal(err)
	}
	return fields
}

func TestRecordedTitleRetry(t *testing.T) {
	body := recordedTitle(t)
	const empty = "data: {\"choices\":[{\"delta\":{},\"finish_reason\":\"length\"}]}\n\ndata: [DONE]\n\n"
	const named = "data: {\"choices\":[{\"delta\":{\"content\":\"Growing mint\"},\"finish_reason\":\"stop\"}],\"timings\":{\"cache_n\":7}}\n\ndata: [DONE]\n\n"
	var calls atomic.Int32
	var log bytes.Buffer
	h := ChatCompletions{TitleSystemPrompt: profiles.TitlePrompt, EngineSlots: 2,
		Logger: slog.New(slog.NewJSONHandler(logsafe.Writer{W: &log}, nil))}
	server := titleServer(t, h, func(w http.ResponseWriter, r *http.Request) {
		var fields map[string]json.RawMessage
		if err := json.NewDecoder(r.Body).Decode(&fields); err != nil {
			t.Error(err)
			return
		}
		if string(fields["max_tokens"]) != "1024" || string(fields["id_slot"]) != "1" || fields["max_completion_tokens"] != nil {
			t.Errorf("engine limits = %s, %s, slot = %s", fields["max_tokens"], fields["max_completion_tokens"], fields["id_slot"])
		}
		w.Header().Set("Content-Type", "text/event-stream")
		reply := named
		if calls.Add(1) == 1 {
			reply = empty
		}
		io.WriteString(w, reply)
	})
	fields := jsonFields(t, body)
	if string(fields["stream"]) != "true" || fields["tools"] != nil || fields["max_tokens"] != nil || fields["max_completion_tokens"] != nil {
		t.Fatal("the recorded title must stream without tools or output limits")
	}
	for _, want := range []string{empty, named} {
		resp, got := postChat(t, server, "Bearer client", body)
		if resp.StatusCode != http.StatusOK || got != want {
			t.Fatalf("title reply = %s %q, want %q", resp.Status, got, want)
		}
	}
	if strings.Count(log.String(), `"cache_n":7`) != 1 {
		t.Error("the request log did not record the engine's cache count")
	}
	if calls.Load() != 2 {
		t.Errorf("two client requests made %d engine calls", calls.Load())
	}
}

func TestTitleLimits(t *testing.T) {
	base := jsonFields(t, recordedTitle(t))
	base["stream"] = json.RawMessage("false")
	base["id_slot"] = json.RawMessage("0")
	base["extension"] = json.RawMessage(`{"integer":9007199254740993,"decimal":1.2300e-09}`)
	base["stream_options"] = json.RawMessage(`{"include_usage":true,"other":9223372036854775809}`)
	const reply = `{"choices":[{"message":{"content":"Growing mint"},"finish_reason":"stop"}]}`
	bodies := make(chan []byte, 1)
	h := ChatCompletions{TitleSystemPrompt: profiles.TitlePrompt, EngineSlots: 2}
	server := titleServer(t, h, func(w http.ResponseWriter, r *http.Request) {
		body, err := io.ReadAll(r.Body)
		if err != nil {
			t.Error(err)
		}
		bodies <- body
		io.WriteString(w, reply)
	})
	for _, tc := range []struct {
		name, limits, want string
	}{
		{"no limit", `{}`, "1024"},
		{"small max tokens", `{"max_tokens":17}`, "17"},
		{"decimal max tokens", `{"max_tokens":100.0}`, "100"},
		{"exponent completion limit", `{"max_tokens":500,"max_completion_tokens":1e2}`, "100"},
		{"fractional native limit", `{"n_predict":17.5,"max_tokens":100}`, "17"},
		{"large max tokens", `{"max_tokens":8192}`, "1024"},
		{"small completion limit", `{"max_completion_tokens":31}`, "31"},
		{"large completion limit", `{"max_completion_tokens":4096}`, "1024"},
		{"smaller max tokens", `{"max_tokens":19,"max_completion_tokens":4096}`, "19"},
		{"smaller completion limit", `{"max_tokens":4096,"max_completion_tokens":23}`, "23"},
		{"unlimited native override", `{"max_tokens":47,"n_predict":-1}`, "47"},
		{"nonpositive limit", `{"max_completion_tokens":0,"max_tokens":-1}`, "1024"},
	} {
		fields := maps.Clone(base)
		limits := jsonFields(t, []byte(tc.limits))
		maps.Copy(fields, limits)
		body, err := json.Marshal(fields)
		if err != nil {
			t.Fatal(err)
		}
		want := jsonFields(t, body)
		for name := range limits {
			want[name] = json.RawMessage(tc.want)
		}
		if len(limits) == 0 {
			want["max_tokens"] = json.RawMessage(tc.want)
		}
		want["id_slot"] = json.RawMessage("1")
		resp, got := postChat(t, server, "Bearer client", body)
		upstream := jsonFields(t, <-bodies)
		if !reflect.DeepEqual(upstream, want) {
			t.Errorf("%s: engine fields = %s, want %s", tc.name, upstream, want)
		}
		if resp.StatusCode != http.StatusOK || got != reply {
			t.Errorf("%s: complete title reply = %s %q", tc.name, resp.Status, got)
		}
	}
}

func TestTitlePassThrough(t *testing.T) {
	title := string(recordedTitle(t))
	toolCall, err := os.ReadFile("../../../../tests/conformance/opencode/2.5.1-read-result.json")
	if err != nil {
		t.Fatal(err)
	}
	const rejection = `{"error":{"message":"engine rejected the request"}}`
	for _, tc := range []struct{ name, body, prompt string }{
		{"ordinary", ` { "messages" : [{"role":"user","content":"Hello"}] }`, profiles.TitlePrompt},
		{"near match", strings.Replace(title, "You name", "you name", 1), profiles.TitlePrompt},
		{"user message", strings.Replace(title, `"system"`, `"user"`, 1), profiles.TitlePrompt},
		{"with tools", strings.Replace(title, "{", `{"tools":[{"type":"function","function":{"name":"read"}}],`, 1), profiles.TitlePrompt},
		{"another system message", strings.Replace(title, `"role": "user"`, `"role": "system"`, 1), profiles.TitlePrompt},
		{"public tool call", string(toolCall), profiles.TitlePrompt},
		{"absent rule", title, ""},
		{"malformed", `{"messages":`, profiles.TitlePrompt},
	} {
		t.Run(tc.name, func(t *testing.T) {
			h := ChatCompletions{TitleSystemPrompt: tc.prompt, EngineSlots: 2}
			server := titleServer(t, h, func(w http.ResponseWriter, r *http.Request) {
				body, err := io.ReadAll(r.Body)
				if err != nil || string(body) != tc.body {
					t.Errorf("engine request bytes changed (read error %v)", err)
				}
				w.WriteHeader(http.StatusBadRequest)
				io.WriteString(w, rejection)
			})
			resp, got := postChat(t, server, "Bearer client", []byte(tc.body))
			if resp.StatusCode != http.StatusBadRequest || got != rejection {
				t.Errorf("client received %s %q", resp.Status, got)
			}
		})
	}
}

func TestTitleWhileAgentTurnIsOpen(t *testing.T) {
	started, release := make(chan struct{}), make(chan struct{})
	unlock := sync.OnceFunc(func() { close(release) })
	h := ChatCompletions{TitleSystemPrompt: profiles.TitlePrompt, EngineSlots: 2, AgentSlot: true, SessionHeader: "Test-Session"}
	server := titleServer(t, h, func(w http.ResponseWriter, r *http.Request) {
		var req struct {
			Slot  *int              `json:"id_slot"`
			Tools []json.RawMessage `json:"tools"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			t.Error(err)
			return
		}
		if len(req.Tools) != 0 {
			if req.Slot == nil || *req.Slot != 0 {
				t.Error("the agent did not request work slot 0")
			}
			close(started)
			<-release
		} else if req.Slot == nil || *req.Slot != 1 {
			t.Error("the title did not request side slot 1")
		}
		io.WriteString(w, `{"choices":[]}`)
	})
	defer unlock()
	work := sessionRequest(t, server, "same", `{"tools":[{"type":"function","function":{"name":"read"}}]}`)
	done := make(chan error, 1)
	go func() {
		resp, err := server.Client().Do(work)
		if err == nil {
			resp.Body.Close()
		}
		done <- err
	}()
	await(t, started)
	title := strings.Replace(string(recordedTitle(t)), `"stream": true`, `"stream": false`, 1)
	resp, err := server.Client().Do(sessionRequest(t, server, "same", title))
	if err != nil {
		t.Fatal(err)
	}
	resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		t.Fatal(resp.Status)
	}
	unlock()
	if err := await(t, done); err != nil {
		t.Fatal(err)
	}
}

func TestTitleUsesSharedSlot(t *testing.T) {
	var log bytes.Buffer
	h := ChatCompletions{TitleSystemPrompt: profiles.TitlePrompt, EngineSlots: 1,
		Logger: slog.New(slog.NewJSONHandler(&log, nil))}
	const reply = `{"choices":[{"message":{"content":"Growing mint"},"finish_reason":"stop"}],"timings":{"cache_n":0}}`
	server := titleServer(t, h, func(w http.ResponseWriter, r *http.Request) {
		var req struct {
			Slot *int `json:"id_slot"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil || req.Slot == nil || *req.Slot != 0 {
			t.Error("the title did not request the shared slot")
		}
		io.WriteString(w, reply)
	})
	title := bytes.Replace(recordedTitle(t), []byte(`"stream": true`), []byte(`"stream": false`), 1)
	resp, got := postChat(t, server, "Bearer client", title)
	if resp.StatusCode != http.StatusOK || got != reply {
		t.Fatalf("shared-slot reply = %s %q", resp.Status, got)
	}
	var record struct {
		ID       string      `json:"request_id"`
		Stage    string      `json:"stage"`
		Slot     json.Number `json:"requested_slot"`
		Possible bool        `json:"work_cache_displacement_possible"`
	}
	records := json.NewDecoder(&log)
	if err := records.Decode(&record); err != nil {
		t.Fatal(err)
	}
	if record.ID != resp.Header.Get("X-Request-ID") || record.Stage != "title" || record.Slot != "0" || !record.Possible {
		t.Errorf("shared-slot request record = %+v", record)
	}
	var cache struct {
		ID     string      `json:"request_id"`
		Cached json.Number `json:"cache_n"`
	}
	if err := records.Decode(&cache); err != nil || cache.ID != record.ID || cache.Cached != "0" {
		t.Errorf("engine cache record = %+v, error %v", cache, err)
	}
}

func TestLargeTitleReply(t *testing.T) {
	// The client gets a complete title reply over 1 MiB in full.
	reply := `{"extension":"` + strings.Repeat("x", 1<<20) + `","choices":[]}`
	server := titleServer(t, ChatCompletions{TitleSystemPrompt: profiles.TitlePrompt}, func(w http.ResponseWriter, r *http.Request) {
		var fields map[string]json.RawMessage
		if err := json.NewDecoder(r.Body).Decode(&fields); err != nil || string(fields["id_slot"]) != "0" || string(fields["max_tokens"]) != "1024" {
			t.Error("the title did not receive the limit and the default shared slot")
		}
		io.WriteString(w, reply)
	})
	body := bytes.Replace(recordedTitle(t), []byte(`"stream": true`), []byte(`"stream": false`), 1)
	resp, got := postChat(t, server, "Bearer client", body)
	if resp.StatusCode != http.StatusOK || got != reply {
		t.Errorf("large title reply = %s, %d bytes", resp.Status, len(got))
	}
}

// TestAgentSlot sends one request in each position of the switch and reads the body that the engine received.
func TestAgentSlot(t *testing.T) {
	const agent = `{"messages":[{"role":"user","content":"task"}], "tools":[{"type":"function","function":{"name":"read"}}]}`
	const clientSlot = `{"id_slot":1,"messages":[{"role":"user","content":"task"}],"tools":[{"type":"function","function":{"name":"read"}}]}`
	summary := `{"messages":[{"role":"user","content":"` + profiles.Compaction.SummaryPrompts[0] + `"}]}`
	cases := []struct {
		name     string
		on       bool
		slots    int
		body     string
		wantSlot string // Empty: the engine receives the bytes of the client.
	}{
		{"agent turn", true, 2, agent, "0"},
		{"summary request", true, 2, summary, "0"},
		{"slot of the client", true, 2, clientSlot, "1"},
		{"chat turn without tools", true, 2, `{"messages":[{"role":"user","content":"hello"}],  "stream":false}`, ""},
		{"unrecognized request", true, 2, `{"messages":7,  "tools":"none"}`, ""},
		{"one engine slot", true, 1, agent, ""},
		{"switch off", false, 2, agent, ""},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			h := ChatCompletions{AgentSlot: tc.on, EngineSlots: tc.slots,
				Sessions: session.NewStore(session.Options{Disabled: true, Compaction: profiles.Compaction})}
			x := switchedRoute(t, h, func(int, *http.Request) (*http.Response, error) {
				return wireResponse(200, `{"choices":[]}`), nil
			})
			x.post([]byte(tc.body))
			if len(x.generations) != 1 {
				t.Fatalf("engine calls = %d, want 1", len(x.generations))
			}
			got := string(x.generations[0])
			if tc.wantSlot == "" && got != tc.body {
				t.Errorf("engine body = %s, want the bytes of the client", got)
			}
			if tc.wantSlot != "" && string(jsonFields(t, x.generations[0])["id_slot"]) != tc.wantSlot {
				t.Errorf("engine body = %s, want id_slot %s", got, tc.wantSlot)
			}
			var sent, received map[string]any
			if json.Unmarshal([]byte(tc.body), &sent) != nil || json.Unmarshal(x.generations[0], &received) != nil {
				return // The unrecognized request has its own line above.
			}
			delete(sent, "id_slot")
			delete(received, "id_slot")
			if !reflect.DeepEqual(sent, received) {
				t.Errorf("engine body = %s, want the fields of the client", got)
			}
		})
	}
}

// TestAgentSlotOfARepair lets the first reply fail its form check, so that the agent turn makes a repair call.
func TestAgentSlotOfARepair(t *testing.T) {
	h := ChatCompletions{AgentSlot: true, EngineSlots: 2, FormChecks: true}
	x := switchedRoute(t, h, func(call int, _ *http.Request) (*http.Response, error) {
		if call == 1 {
			return wireResponse(200, engineWire(t, repairMessage(cutArgs), "length", openai.Usage{CompletionTokens: 5}, false)), nil
		}
		return wireResponse(200, engineWire(t, repairMessage(fixedArgs), "tool_calls", openai.Usage{CompletionTokens: 5}, false)), nil
	})
	x.post(repairRequest(t, false))
	if len(x.generations) != 2 {
		t.Fatalf("engine calls = %d, want the first call and one repair", len(x.generations))
	}
	for i, body := range x.generations {
		if slot := string(jsonFields(t, body)["id_slot"]); slot != "0" {
			t.Errorf("engine call %d has id_slot %q, want 0", i+1, slot)
		}
	}
}
