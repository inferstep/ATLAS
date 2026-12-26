package endpoint

import (
	"bytes"
	"encoding/json"
	"maps"
	"net/http"
	"os"
	"path"
	"regexp"
	"slices"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/gates"
)

// smallPartActs tells in how many requests of one run each small part acts.
// docs/reports/4.0/small-parts-count.md has the definitions.
type smallPartActs struct {
	Run                   string `json:"run"` // The name of the folder and the number of the row in its runs.jsonl.
	MaskingTuned          int    `json:"masking_tuned"`
	MaskingTunedFull      int    `json:"masking_tuned_full"`        // With the settings of ATLAS_CONTEXT_METHOD=full.
	MaskingTunedPacket    int    `json:"masking_tuned_full_packet"` // The part of MaskingTunedFull in which a packet is sent.
	ShortToolView         int    `json:"short_tool_view"`
	LoopChecks            int    `json:"loop_checks"`
	LoopRepeatedOutput    int    `json:"loop_repeated_output"`
	LoopRepeatedCall      int    `json:"loop_repeated_call"`
	ApplyGate             int    `json:"apply_gate"`
	SyntaxCheck           int    `json:"syntax_check"`
	SessionRuleGate       int    `json:"session_rule_gate"`
	SessionRowRepair      int    `json:"session_row_repair"`
	PlanElement           int    `json:"plan_element"`
	RequestsWithAPacket   int    `json:"requests_with_a_packet"` // With the settings of full.
	RequestsRead          int    `json:"requests_read"`
	RepliesThatCannotRead int    `json:"replies_that_cannot_be_read"`
}

// replayFault finds the log rows of a check or a count that did not work. Such a request says nothing about a part.
var replayFault = regexp.MustCompile(`outcome=(count_failed|engine_unavailable|store_off)|msg=(level_down|store_off)|` +
	`msg="(parse request failed|session check failed|apply check failed)"`)

// TestSmallPartsReplay sends the stored client requests through one endpoint for each small part. It calls no model.
// It has the settings of TestCompiledPromptReplay, and it writes one JSON line for each run to the findings file.
// ATLAS_SYNTAX_REPLAY_V3 is the address of a V3 service on Python 3.13, and ATLAS_SYNTAX_REPLAY_KEY is its token.
func TestSmallPartsReplay(t *testing.T) {
	v3 := os.Getenv("ATLAS_SYNTAX_REPLAY_V3")
	if os.Getenv("ATLAS_COMPILED_PROMPT_REPLAY_RUNS") != "" && v3 == "" {
		t.Fatal("ATLAS_SYNTAX_REPLAY_V3 gives no address of a V3 service")
	}
	replay := replayRuns(t, &promptReplay{}, func(t *testing.T, replay *promptReplay, _ int, records [][]byte) {
		run := &promptRun{promptReplay: replay, name: t.Name(), planAnswer: "> Read the file.\n- Change the file.\n- Run the tests."}
		level1 := switches{}
		full := switches{compiledPrompt: true, sessionScope: true, sessionRank: true, sessionRecall: true}
		fullWithPlan := full
		fullWithPlan.planElement = true

		base := run.newPosition(t, level1)
		tuned := run.partPosition(t, level1, func(h *ChatCompletions) { h.MaskingTuned = true })
		shortTools := run.partPosition(t, level1, func(h *ChatCompletions) { h.ShortToolView = true })
		loops := run.partPosition(t, level1, func(h *ChatCompletions) { h.LoopChecks = true })
		apply := run.partPosition(t, level1, func(h *ChatCompletions) { h.ApplyGate = true })
		syntax := run.partPosition(t, level1, func(h *ChatCompletions) {
			h.SyntaxCheck, h.V3URL, h.V3Key = true, v3, os.Getenv("ATLAS_SYNTAX_REPLAY_KEY")
		})
		rules := run.partPosition(t, level1, func(h *ChatCompletions) { h.SessionRuleGate = true })
		rows := run.partPosition(t, level1, func(h *ChatCompletions) { h.SessionRowRepair = true })
		method := run.newPosition(t, full)
		methodTuned := run.partPosition(t, full, func(h *ChatCompletions) { h.MaskingTuned = true })
		methodPlan := run.newPosition(t, fullWithPlan)

		acts := smallPartActs{Run: path.Base(t.Name())}
		for _, request := range storedRequests(t, records) {
			run.number++
			run.reply, run.counted = request.Reply, map[string][]byte{}
			acts.RequestsRead++

			baseBody, baseLog := run.firstCall(t, base, request)
			tunedBody, _ := run.firstCall(t, tuned, request)
			shortBody, _ := run.firstCall(t, shortTools, request)
			countIf(&acts.MaskingTuned, !bytes.Equal(tunedBody, baseBody))
			countIf(&acts.ShortToolView, !bytes.Equal(toolsOf(t, shortBody), toolsOf(t, baseBody)))
			countIf(&acts.RepliesThatCannotRead, bytes.Contains(baseLog, []byte(`msg="engine reply failed"`)))

			_, loopLog := run.firstCall(t, loops, request)
			stopped := bytes.Contains(loopLog, []byte("check=loop call="))
			output := stopped && repeatsOutput(t, request.Reply)
			countIf(&acts.LoopChecks, stopped)
			countIf(&acts.LoopRepeatedOutput, output)
			countIf(&acts.LoopRepeatedCall, stopped && !output)

			_, applyLog := run.firstCall(t, apply, request)
			_, syntaxLog := run.firstCall(t, syntax, request)
			_, ruleLog := run.firstCall(t, rules, request)
			_, rowLog := run.firstCall(t, rows, request)
			countIf(&acts.ApplyGate, bytes.Contains(applyLog, []byte(`msg="apply check"`)))
			countIf(&acts.SyntaxCheck, bytes.Contains(syntaxLog, []byte(`msg="body does not parse"`)))
			countIf(&acts.SessionRuleGate, bytes.Contains(ruleLog, []byte(`msg="session hit"`)))
			countIf(&acts.SessionRowRepair, bytes.Contains(rowLog, []byte(`msg="session hit"`)))

			methodBody, _ := run.firstCall(t, method, request)
			methodTunedBody, _ := run.firstCall(t, methodTuned, request)
			planBody, _ := run.firstCall(t, methodPlan, request)
			packet := bytes.Contains(methodBody, []byte(packetStart))
			changed := !bytes.Equal(methodTunedBody, methodBody)
			countIf(&acts.RequestsWithAPacket, packet)
			countIf(&acts.MaskingTunedFull, changed)
			countIf(&acts.MaskingTunedPacket, changed && packet)
			countIf(&acts.PlanElement, bytes.Contains(planBody, []byte("The model wrote this plan earlier in this session.")))
		}
		replay.mu.Lock()
		defer replay.mu.Unlock()
		if err := json.NewEncoder(replay.findings).Encode(acts); err != nil {
			t.Fatal(err)
		}
	})
	for _, name := range slices.Sorted(maps.Keys(replay.counts)) {
		t.Errorf("%s: %d, want 0", name, replay.counts[name])
	}
}

// partPosition gives a position with one more switch than newPosition can set.
func (r *promptRun) partPosition(t *testing.T, set switches, turnOn func(*ChatCompletions)) position {
	p := r.newPosition(t, set)
	turnOn(&p.handler)
	p.server = http.NewServeMux()
	p.handler.Register(p.server)
	return p
}

// firstCall sends one client request to one endpoint. It gives the body of the first model call and the log of the request.
// A later model call of the request is a private repair.
func (r *promptRun) firstCall(t *testing.T, p position, request storedRequest) (body, log []byte) {
	t.Helper()
	bodies := r.exchange(p, request.Headers, request.Body)
	log = bytes.Clone(p.log.Bytes())
	if fault := replayFault.Find(log); fault != nil {
		t.Fatalf("request %d: %s", r.number, fault)
	}
	if len(bodies) == 0 {
		t.Fatalf("request %d: the endpoint made no model call", r.number)
	}
	return bodies[0], log
}

func countIf(count *int, acts bool) {
	if acts {
		*count++
	}
}

func toolsOf(t *testing.T, body []byte) []byte {
	fields, _ := readBody(t, body)
	return fields["tools"]
}

// repeatsOutput tells if the text of a stored reply repeats. The loop check reads this text before it looks for a repeated tool call.
func repeatsOutput(t *testing.T, reply string) bool {
	loops := gates.LoopGate{Enabled: true}
	stream := bytes.HasPrefix([]byte(reply), []byte("data: ")) || bytes.HasPrefix([]byte(reply), []byte(": "))
	return loops.CheckReply(readClient(t, reply, stream).message) != nil
}
