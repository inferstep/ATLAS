package endpoint

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"slices"
	"strings"
	"sync"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/openai"
)

// slotTask is an agent request. The first user message names the session.
const slotTask = `{"messages":[{"role":"user","content":"%s"}],"tools":[{"type":"function","function":{"name":"read"}}]}`

// requestedSlots gives the id_slot of each engine request, in their order. Empty: the request names no slot.
func requestedSlots(t *testing.T, x *formExchange) []string {
	t.Helper()
	var slots []string
	for _, body := range x.generations {
		slots = append(slots, string(jsonFields(t, body)["id_slot"]))
	}
	return slots
}

// TestSessionSlots sends the requests one after the other and reads the slot that each one asks the engine for.
// A letter is an agent turn of that session.
func TestSessionSlots(t *testing.T) {
	bodies := map[string][]byte{
		"A": fmt.Appendf(nil, slotTask, "A"), "B": fmt.Appendf(nil, slotTask, "B"), "C": fmt.Appendf(nil, slotTask, "C"),
		"title": bytes.Replace(recordedTitle(t), []byte(`"stream": true`), []byte(`"stream": false`), 1),
	}
	cases := []struct {
		name         string
		on           bool
		slots        int
		requests     []string
		want         []string // The slot of each request.
		displacement string   // The log value of the title: can it replace the prompt cache of a session?
	}{
		{"each session keeps its slot", true, 2, []string{"A", "B", "A"}, []string{"0", "1", "0"}, ""},
		{"switch off", false, 2, []string{"A", "B", "title", "A"}, []string{"0", "0", "1", "0"}, "false"},
		{"more sessions than slots", true, 2, []string{"A", "B", "C", "A"}, []string{"0", "1", "0", "1"}, ""},
		{"a new turn makes a slot recent", true, 2, []string{"A", "B", "A", "C"}, []string{"0", "1", "0", "1"}, ""},
		{"four slots", true, 4, []string{"A", "B", "C"}, []string{"0", "1", "2"}, ""},
		{"title of the only session", true, 2, []string{"A", "title", "A"}, []string{"0", "1", "0"}, "false"},
		{"title beside an older session", true, 2, []string{"A", "B", "title"}, []string{"0", "1", "0"}, "true"},
		{"a title does not change the table", true, 2, []string{"A", "B", "title", "C"}, []string{"0", "1", "0", "0"}, "true"},
		{"one engine slot", true, 1, []string{"A", "title"}, []string{"", "0"}, "true"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			h := ChatCompletions{AgentSlot: true, SessionSlots: tc.on, EngineSlots: tc.slots, TitleSystemPrompt: profiles.TitlePrompt}
			x := switchedRoute(t, h, func(int, *http.Request) (*http.Response, error) {
				return wireResponse(200, `{"choices":[]}`), nil
			})

			for _, request := range tc.requests {
				x.post(bodies[request])
			}

			if got := requestedSlots(t, x); !slices.Equal(got, tc.want) {
				t.Errorf("slots of the requests %q = %q, want %q", tc.requests, got, tc.want)
			}
			if tc.displacement != "" && !strings.Contains(x.log.String(), `"work_cache_displacement_possible":`+tc.displacement) {
				t.Errorf("the title log does not say %s:\n%s", tc.displacement, x.log.String())
			}
		})
	}
}

// TestRepairKeepsTheSlotOfItsRequest lets two other sessions start while the first call of session A runs.
// The second of them takes the slot of A. The repair call of A must still use that slot.
func TestRepairKeepsTheSlotOfItsRequest(t *testing.T) {
	h := ChatCompletions{AgentSlot: true, SessionSlots: true, EngineSlots: 2, FormChecks: true}
	requestOfA := repairRequest(t, false)
	requestOfB := bytes.Replace(requestOfA, []byte("private task"), []byte("task of B"), 1)
	requestOfC := bytes.Replace(requestOfA, []byte("private task"), []byte("task of C"), 1)
	var x *formExchange
	x = switchedRoute(t, h, func(call int, _ *http.Request) (*http.Response, error) {
		if call == 1 {
			x.post(requestOfB)
			x.post(requestOfC)
			return wireResponse(200, engineWire(t, repairMessage(cutArgs), "length", openai.Usage{CompletionTokens: 5}, false)), nil
		}
		return wireResponse(200, engineWire(t, repairMessage(fixedArgs), "tool_calls", openai.Usage{CompletionTokens: 5}, false)), nil
	})

	x.post(requestOfA)

	if got, want := requestedSlots(t, x), []string{"0", "1", "0", "0"}; !slices.Equal(got, want) { // A, B, C, repair of A.
		t.Errorf("slots = %q, want %q", got, want)
	}
}

func TestSessionSlotsKeepTheSlotOfTheClient(t *testing.T) {
	h := ChatCompletions{AgentSlot: true, SessionSlots: true, EngineSlots: 2}
	x := switchedRoute(t, h, func(int, *http.Request) (*http.Response, error) {
		return wireResponse(200, `{"choices":[]}`), nil
	})
	request := `{"id_slot":1,` + strings.TrimPrefix(fmt.Sprintf(slotTask, "A"), "{")

	x.post([]byte(request))

	if len(x.generations) != 1 || string(x.generations[0]) != request {
		t.Errorf("engine requests = %q, want only %q", x.generations, request)
	}
}

// TestSessionsAtTheSameTime sends the turns of four sessions and some titles at the same time to an engine with four slots.
// Each session must stay on one slot, and no two sessions may share one.
func TestSessionsAtTheSameTime(t *testing.T) {
	var mu sync.Mutex
	slotsOf := map[string][]string{} // The slot of each agent request, by session.
	h := ChatCompletions{AgentSlot: true, SessionSlots: true, EngineSlots: 4, TitleSystemPrompt: profiles.TitlePrompt, SessionHeader: "Test-Session"}
	server := titleServer(t, h, func(w http.ResponseWriter, r *http.Request) {
		var request struct {
			Slot     json.RawMessage     `json:"id_slot"`
			Messages []map[string]string `json:"messages"`
			Tools    []json.RawMessage   `json:"tools"`
		}
		_ = json.NewDecoder(r.Body).Decode(&request) // A title has another message form, and only agent turns count here.
		if len(request.Tools) > 0 {
			mu.Lock()
			session := request.Messages[0]["content"]
			slotsOf[session] = append(slotsOf[session], string(request.Slot))
			mu.Unlock()
		}
		io.WriteString(w, `{"choices":[]}`)
	})
	title := strings.Replace(string(recordedTitle(t)), `"stream": true`, `"stream": false`, 1)

	var clients sync.WaitGroup
	for _, session := range []string{"A", "B", "C", "D"} {
		clients.Add(1)
		go func() {
			defer clients.Done()
			turn := fmt.Sprintf(slotTask, session)
			for _, body := range []string{turn, title, turn, title, turn} {
				resp, err := server.Client().Do(sessionRequest(t, server, session, body))
				if err != nil {
					t.Error(err)
					return
				}
				resp.Body.Close()
			}
		}()
	}
	clients.Wait()

	var used []string
	for session, slots := range slotsOf {
		if len(slots) != 3 || slots[0] != slots[1] || slots[0] != slots[2] {
			t.Errorf("session %s used the slots %q, want one slot three times", session, slots)
		}
		used = append(used, slots[0])
	}
	slices.Sort(used)
	if want := []string{"0", "1", "2", "3"}; !slices.Equal(used, want) {
		t.Errorf("slots of the four sessions = %q, want %q", used, want)
	}
}
