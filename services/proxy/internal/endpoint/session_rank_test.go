package endpoint

import (
	"bytes"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"regexp"
	"slices"
	"strings"
	"sync/atomic"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/logsafe"
)

// The engine of these tests counts each byte of a request as one token.

const regionsTitle = "# Old parts of this session"

// newRequest is a new message of the user. At the end of a session it follows the packet, so the packet can have old regions.
var newRequest = []any{map[string]any{"role": "user", "content": "hello"}}

// oldCommands gives a session with one old command for each result, and newRequest at its end.
// Each command has the word hello of the request.
func oldCommands(results ...string) map[string]any {
	var steps [][]any
	for i, result := range results {
		id := fmt.Sprintf("old_%d", i)
		steps = append(steps, toolStep(id, "shell", "command", fmt.Sprintf("echo hello %d", i), result))
	}
	// The big result of the next step gives the request the size from which the endpoint makes a packet.
	steps = append(steps, sixSteps(bigResult)...)
	return agentRequest(append(steps, newRequest)...)
}

func rankServer(t *testing.T, engineURL string, log io.Writer, compiledPrompt, sessionRank bool) *httptest.Server {
	t.Helper()
	return newChatServer(t, ChatCompletions{
		ClientKey: func() string { return "client" }, EngineURL: engineURL, Logger: slog.New(slog.NewTextHandler(log, nil)),
		Masking: true, ContextTokens: 32768, CompiledPrompt: compiledPrompt, SessionRank: sessionRank,
	})
}

func TestSessionRankAddsTheRegionsThatFit(t *testing.T) {
	// The second result is too large for the packet. Its region stays out as a whole, and the regions after it are tried.
	request := marshal(t, oldCommands("first", strings.Repeat("x", packetTokens), "third"))
	engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
	server := rankServer(t, engine.URL, io.Discard, true, true)

	postChatFrom(t, server, "Bearer client", recordedUserAgent, request)

	sent := <-chats
	_, packet := messagesOf(t, sent)
	first := strings.Index(packet, "shell \necho hello 0\n\nfirst\n")
	third := strings.Index(packet, "shell \necho hello 2\n\nthird\n")
	if first < 0 || third < first || strings.Contains(packet, "xxxx") {
		t.Errorf("the packet must have the first and the third result in this order, and no part of the second one:\n%s", packet)
	}
	alone := marshal(t, map[string]any{"messages": []any{map[string]any{"role": "user", "content": packet}}})
	if len(alone) > packetTokens || len(sent) > compiledPromptTokens {
		t.Errorf("the packet has %d tokens and the request has %d", len(alone), len(sent))
	}

	for range 3 {
		postChatFrom(t, server, "Bearer client", recordedUserAgent, request)
		if again := <-chats; !bytes.Equal(again, sent) {
			t.Fatalf("the same request gave\n%s\nand before\n%s", again, sent)
		}
	}
}

// With the current request in the packet, no switch of the old regions changes the request to the engine or adds a token count.
func TestThePacketWithTheCurrentRequestGetsNoRegion(t *testing.T) {
	// The rank would choose the first old command for its word hello. The recall would bring back the second one for cart_total.
	request := writesAgain("Now I change cart_total.", "1: f", toolStep("call_hello", "shell", "command", "echo hello", "first"), oldTotal)
	messages := request["messages"].([]any)
	request["messages"] = messages[:len(messages)-1] // Without newRequest, the only user message is older than the kept part.
	engine := startRecallEngine(t)
	handler := recallHandler(engine, io.Discard)
	handler.SessionRank, handler.SessionRecall = false, false
	off, countsOff := engine.sentBy(t, handler, request)
	if _, packet := messagesOf(t, off); !strings.Contains(packet, "# The current request of the user\n\nThe user wrote:\n```\nhello\n") {
		t.Fatalf("the packet does not have the current request:\n%s", packet)
	}

	for _, sessionRecall := range []bool{false, true} {
		handler.SessionRank, handler.SessionRecall = true, sessionRecall
		on, countsOn := engine.sentBy(t, handler, request)
		if !bytes.Equal(on, off) || countsOn != countsOff {
			t.Errorf("SessionRecall %t: the endpoint made %d counts and the engine received\n%s\nwant %d counts and\n%s",
				sessionRecall, countsOn, on, countsOff, off)
		}
	}
}

// In each case the switch has no effect on the request to the engine.
func TestSessionRankKeepsTheRequest(t *testing.T) {
	long := oldCommands("first")
	noRoom := oldCommands("first")
	noRoom["messages"].([]any)[1] = map[string]any{"role": "user", "content": "hello " + strings.Repeat("y", packetTokens)}
	for _, tc := range []struct {
		name           string
		compiledPrompt bool
		request        map[string]any
	}{
		{"the compiled prompt is off", false, long},
		{"the request is short", true, agentRequest(sixSteps("short")...)},
		{"no region fits", true, noRoom},
	} {
		t.Run(tc.name, func(t *testing.T) {
			engine, chats := startEngine(t, http.StatusOK, `{"choices":[]}`)
			off := rankServer(t, engine.URL, io.Discard, tc.compiledPrompt, false)
			on := rankServer(t, engine.URL, io.Discard, tc.compiledPrompt, true)

			postChatFrom(t, off, "Bearer client", recordedUserAgent, marshal(t, tc.request))
			postChatFrom(t, on, "Bearer client", recordedUserAgent, marshal(t, tc.request))

			if want, got := <-chats, <-chats; !bytes.Equal(got, want) {
				t.Errorf("with the switch on, the engine received\n%s\nwant\n%s", got, want)
			}
		})
	}
}

// Each count after the count of the complete request with the packet can fail. The packet then has no region.
func TestAFailedCountSendsThePacketWithoutRegions(t *testing.T) {
	// Masking counts one time and the packet, which has no file copy, counts one time. The regions then need three counts:
	// the packet alone, the packet with the region, and the complete request.
	for _, failed := range []int{3, 4, 5} {
		t.Run(fmt.Sprintf("count %d", failed), func(t *testing.T) {
			var counts atomic.Int32
			var received []byte
			engine := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				switch {
				case r.URL.Path == chatPath:
					received, _ = io.ReadAll(r.Body)
					_, _ = io.WriteString(w, `{"choices":[]}`)
				case r.URL.Path == "/apply-template" && int(counts.Add(1)) == failed:
					w.WriteHeader(http.StatusInternalServerError)
				default:
					countTokensByByte(w, r)
				}
			}))
			t.Cleanup(engine.Close)
			server := rankServer(t, engine.URL, io.Discard, true, true)

			resp, _ := postChatFrom(t, server, "Bearer client", recordedUserAgent, marshal(t, oldCommands("first")))

			if int(counts.Load()) < failed {
				t.Fatalf("the endpoint made only %d counts", counts.Load())
			}
			_, packet := messagesOf(t, received)
			if resp.StatusCode != http.StatusOK || packet == "" || strings.Contains(packet, regionsTitle) {
				t.Errorf("status %d, want 200 and a packet without regions:\n%s", resp.StatusCode, received)
			}
		})
	}
}

func TestFittingRegionsStopsAtTheLimitOfTheCounts(t *testing.T) {
	order := make([]int, regionsTried)
	for i := range order {
		order[i] = 100 - i
	}
	counts := 0
	// The regions 100, 99 and 97 fit.
	chosen, err := fittingRegions(order, func(chosen []int) (bool, error) {
		counts++
		return !slices.ContainsFunc(chosen, func(region int) bool { return region == 98 || region < 97 }), nil
	})

	if want := []int{100, 99, 97}; err != nil || !slices.Equal(chosen, want) {
		t.Errorf("got %v and the error %v, want %v", chosen, err, want)
	}
	if counts != regionCounts-2 {
		t.Errorf("got %d counts, want %d", counts, regionCounts-2)
	}
}

func TestSessionRankLogHoldsOnlyNumbers(t *testing.T) {
	engine, _ := startEngine(t, http.StatusOK, `{"choices":[]}`)
	var log bytes.Buffer
	server := rankServer(t, engine.URL, logsafe.Writer{W: &log}, true, true)

	postChatFrom(t, server, "Bearer client", recordedUserAgent, marshal(t, oldCommands("private-text", strings.Repeat("private-", packetTokens/7))))

	want := regexp.MustCompile(`stage=compiled_prompt duration_ms=\d+ outcome=sent sent=\d+ copies=0 copies_left_out=0 held_steps=0 cards=0 cards_left_out=0 rules=0 scope_left_out=false regions=1 regions_left_out=1 rank_us=\d+\n`)
	if !want.MatchString(log.String()) {
		t.Errorf("the log does not hold the counts of the regions:\n%s", log.String())
	}
	if strings.Contains(log.String(), "private-") {
		t.Errorf("the log holds a private text:\n%s", log.String())
	}
}

// The old regions stand between the earlier messages and the current request. The cards, the rules and the plan stay as without them.
func TestTheRegionsKeepTheTaskCardsAndThePlan(t *testing.T) {
	third := []any{map[string]any{"role": "user", "content": "Now list the other files."}} // It follows the packet and matches the old command.
	request := marshal(t, agentRequest(append(secondTask(toolStep("call_a", "shell", "command", "list other files", "a.txt")), third)...))
	const plan = "- a\n> b\n- c"
	var packets []string
	for _, sessionRank := range []bool{false, true} {
		engine, chats := startEngineWithReplies(t, engineText(t, plan, "stop", false), engineText(t, "Ready.", "stop", false))
		h := planHandler(engine, nil)
		h.SessionScope, h.SessionRank = true, sessionRank

		postChatFrom(t, newChatServer(t, h), "Bearer client", recordedUserAgent, request)

		<-chats // The plan call.
		_, packet := messagesOf(t, <-chats)
		packets = append(packets, packet)
	}

	_, section := regionsOf(t, packets[1])
	if section == "" || strings.Replace(packets[1], section, "", 1) != packets[0] {
		t.Errorf("want the same packet and the old regions in it:\n%s\nwithout the regions:\n%s", packets[1], packets[0])
	}
	if !strings.Contains(packets[0], "The work for that message, as the messages") || !strings.Contains(packets[0], planHeading) {
		t.Errorf("want a task card and a plan:\n%s", packets[0])
	}
}

// The request has room for the old region or for the plan, and not for both.
func TestThePlanHasPriorityOverTheRegions(t *testing.T) {
	request := marshal(t, oldCommands("first"))
	reply := engineText(t, "Ready.", "stop", false)
	engine, chats := startEngineWithReplies(t, reply, engineText(t, "- a\n> b\n- c", "stop", false), reply)
	h := planHandler(engine, nil)
	h.SessionRank, h.PlanElement = true, false
	postChatFrom(t, newChatServer(t, h), "Bearer client", recordedUserAgent, request)
	withRegion := <-chats

	var log bytes.Buffer
	h.PlanElement, h.Logger = true, slog.New(slog.NewTextHandler(&log, nil))
	h.ContextTokens = len(withRegion) + 4096 + 10 // 4096 is the output allowance of the request, and 10 tokens stay free.
	postChatFrom(t, newChatServer(t, h), "Bearer client", recordedUserAgent, request)

	if planCall := <-chats; !bytes.Contains(planCall, []byte(regionsTitle)) {
		t.Fatalf("the packet has no region before the plan:\n%s", planCall)
	}
	if _, packet := messagesOf(t, <-chats); !strings.Contains(packet, planHeading) || strings.Contains(packet, regionsTitle) {
		t.Errorf("want the plan and no old region:\n%s", packet)
	}
	if !strings.Contains(log.String(), "outcome=made") || !strings.Contains(log.String(), "regions_dropped=1") {
		t.Errorf("the log:\n%s", log.String())
	}
}
