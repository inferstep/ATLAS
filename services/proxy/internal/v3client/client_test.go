package v3client

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"reflect"
	"slices"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/itigges22/atlas-proxy/internal/wire"
)

// fakePlanServer streams a canned SSE plan response that mirrors what
// v3-service actually emits. Useful so the bridge test doesn't depend on
// the live Python service.
func fakePlanServer(t *testing.T, sse string) *httptest.Server {
	t.Helper()
	return httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/v3/plan" {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("Content-Type", "text/event-stream")
		f, ok := w.(http.Flusher)
		if !ok {
			t.Fatal("test server doesn't support flushing")
		}
		w.WriteHeader(http.StatusOK)
		f.Flush()
		fmt.Fprint(w, sse)
		f.Flush()
	}))
}

func TestPlanStreamingParsesResult(t *testing.T) {
	// Three progress events, then a final result event, then [DONE].
	// Mirrors the wire format of /v3/plan.
	sse := strings.Join([]string{
		`data: {"stage":"plan_start","detail":"generating 3 candidates"}`,
		``,
		`data: {"stage":"plan_candidate_scored","detail":"candidate 1 score=0.80","data":{"index":0,"score":0.8}}`,
		``,
		`data: {"stage":"plan_selected","detail":"plan 1 won","data":{"index":0,"score":0.8}}`,
		``,
		`event: result`,
		`data: {"steps":[{"id":"s1","action":"edit_file","target":"app.py","why":"add route"},{"id":"s2","action":"run_command","target":"curl http://localhost:5000/hello","why":"verify"}],"verify_step":"s2","rationale":"add then verify","candidates_tested":3,"winning_score":0.8,"winning_index":0,"reasons":["step count 2 in range","verify_step=s2"]}`,
		``,
		`data: [DONE]`,
		``,
	}, "\n")
	srv := fakePlanServer(t, sse)
	defer srv.Close()

	var mu sync.Mutex
	var seenStages []string
	cb := func(stage, detail string, data map[string]interface{}) {
		mu.Lock()
		seenStages = append(seenStages, stage)
		mu.Unlock()
	}

	plan, err := PlanStreaming(context.Background(), srv.URL, "", wire.V3PlanRequest{
		UserMessage: "add a hello endpoint",
		WorkingDir:  "/workspace",
	}, cb)
	if err != nil {
		t.Fatalf("PlanStreaming: %v", err)
	}
	if plan == nil {
		t.Fatal("plan is nil")
	}
	if got, want := len(plan.Steps), 2; got != want {
		t.Errorf("got %d steps, want %d", got, want)
	}
	if plan.VerifyStep != "s2" {
		t.Errorf("got verify_step=%q, want %q", plan.VerifyStep, "s2")
	}
	if plan.WinningScore != 0.8 {
		t.Errorf("got winning_score=%v, want 0.8", plan.WinningScore)
	}

	mu.Lock()
	defer mu.Unlock()
	wantStages := []string{"plan_start", "plan_candidate_scored", "plan_selected"}
	if len(seenStages) != len(wantStages) {
		t.Fatalf("got stages %v, want %v", seenStages, wantStages)
	}
	for i, s := range wantStages {
		if seenStages[i] != s {
			t.Errorf("stage[%d]=%q, want %q", i, seenStages[i], s)
		}
	}
}

func TestPlanStreamingMissingResult(t *testing.T) {
	// SSE that ends without an `event: result` block — bridge should
	// surface this as an error rather than returning nil silently.
	sse := strings.Join([]string{
		`data: {"stage":"plan_start","detail":"go"}`,
		``,
		`data: [DONE]`,
		``,
	}, "\n")
	srv := fakePlanServer(t, sse)
	defer srv.Close()

	_, err := PlanStreaming(context.Background(), srv.URL, "", wire.V3PlanRequest{UserMessage: "x"}, nil)
	if err == nil {
		t.Fatal("expected error for missing result event")
	}
	if !strings.Contains(err.Error(), "without result") {
		t.Errorf("error %q doesn't mention missing result", err.Error())
	}
}

// ---------------------------------------------------------------------------
// GenerateStreaming — the generate path. All three proxy callers treat a
// client error as "fall back to the model's own content", so every failure
// path must return, not hang.
// ---------------------------------------------------------------------------

func fakeGenerateServer(t *testing.T, handler http.HandlerFunc) *httptest.Server {
	t.Helper()
	return httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/v3/generate" {
			http.NotFound(w, r)
			return
		}
		handler(w, r)
	}))
}

func sseLines(w http.ResponseWriter, lines ...string) {
	fl, _ := w.(http.Flusher)
	for _, l := range lines {
		fmt.Fprint(w, l+"\n")
		if fl != nil {
			fl.Flush()
		}
	}
}

func TestGenerateStreamingParsesResultAndProgress(t *testing.T) {
	srv := fakeGenerateServer(t, func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/event-stream")
		sseLines(w,
			`data: {"stage":"plan_search","detail":"3 candidates","data":{"count":3}}`,
			``,
			`event: result`,
			`data: {"code":"print(1)","passed":true,"phase_solved":"phase1","candidates_tested":3}`,
			``,
			`data: [DONE]`,
			``)
	})
	defer srv.Close()

	var stages []string
	var gotData map[string]interface{}
	result, err := GenerateStreaming(context.Background(), srv.URL, "",
		wire.V3GenerateRequest{FilePath: "a.py"},
		func(stage, detail string, data map[string]interface{}) {
			stages = append(stages, stage)
			gotData = data
		})
	if err != nil {
		t.Fatalf("streaming call failed: %v", err)
	}
	if result.Code != "print(1)" || !result.Passed {
		t.Errorf("result = %+v", result)
	}
	if len(stages) != 1 || stages[0] != "plan_search" {
		t.Errorf("progress stages = %v", stages)
	}
	if gotData["count"] != float64(3) {
		t.Errorf("structured progress data = %v", gotData)
	}
}

func TestGenerateStreamingNon200IsAnError(t *testing.T) {
	srv := fakeGenerateServer(t, func(w http.ResponseWriter, r *http.Request) {
		http.Error(w, "overloaded", http.StatusServiceUnavailable)
	})
	defer srv.Close()

	_, err := GenerateStreaming(context.Background(), srv.URL, "",
		wire.V3GenerateRequest{}, nil)
	if err == nil || !strings.Contains(err.Error(), "503") {
		t.Errorf("err = %v, want the 503 surfaced", err)
	}
}

func TestGenerateStreamingMissingResultIsAnError(t *testing.T) {
	// Progress events then [DONE] with no result event — the pipeline
	// died server-side. Must be an error, not a nil result.
	srv := fakeGenerateServer(t, func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/event-stream")
		sseLines(w,
			`data: {"stage":"plan_search","detail":"working"}`,
			``,
			`data: [DONE]`,
			``)
	})
	defer srv.Close()

	_, err := GenerateStreaming(context.Background(), srv.URL, "",
		wire.V3GenerateRequest{}, nil)
	if err == nil || !strings.Contains(err.Error(), "without sending a result event") {
		t.Errorf("err = %v, want a stream that really ended empty", err)
	}
}

func TestGenerateStreamingUndecodableResultNamesTheDecodeFailure(t *testing.T) {
	// A result that does not decode must say so, and must not read like a
	// stream that sent nothing at all.
	srv := fakeGenerateServer(t, func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/event-stream")
		sseLines(w, `event: result`, `data: {not json`, ``, `data: [DONE]`, ``)
	})
	defer srv.Close()

	_, err := GenerateStreaming(context.Background(), srv.URL, "",
		wire.V3GenerateRequest{}, nil)
	if err == nil || !strings.Contains(err.Error(), "could not decode") {
		t.Errorf("err = %v, want the decode failure named", err)
	}
}

// stalledGenerateServer is a V3 service that sends one progress event and then
// stalls until the client hangs up or the test ends.
func stalledGenerateServer(t *testing.T) *httptest.Server {
	t.Helper()
	// release unblocks the stalled handler after the call returns: srv.Close
	// waits for active handlers, and the server does not always see the
	// client hang up.
	release := make(chan struct{})
	srv := fakeGenerateServer(t, func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/event-stream")
		sseLines(w, `data: {"stage":"plan_search","detail":"stalling"}`, ``)
		select {
		case <-r.Context().Done():
		case <-release:
		}
	})
	t.Cleanup(srv.Close)
	t.Cleanup(func() { close(release) }) // cleanups run last-in first-out, so this runs before srv.Close
	return srv
}

// The user presses Ctrl-C during a long PlanSearch.
func TestCancelAbortsAStalledV3Stream(t *testing.T) {
	srv := stalledGenerateServer(t)
	callCtx, cancel := context.WithCancel(context.Background())
	defer cancel()
	time.AfterFunc(150*time.Millisecond, cancel)

	start := time.Now()
	_, err := GenerateStreaming(callCtx, srv.URL, "", wire.V3GenerateRequest{}, nil)
	elapsed := time.Since(start)

	if err == nil {
		t.Fatal("a stalled V3 run returned no error")
	}
	if !errors.Is(err, context.Canceled) {
		t.Errorf("the error does not wrap the cancel: %v", err)
	}
	if elapsed > 3*time.Second {
		t.Errorf("the call took %v, want under %v", elapsed.Round(time.Millisecond), 3*time.Second)
	}
}

// The first_reply object goes out in the shape the V3 service reads: the
// service's own test posts the same fixture. A request without one sends no
// first_reply key, so the 3.x callers send what they sent before.
func TestGenerateStreamingSendsTheFirstReply(t *testing.T) {
	var got []map[string]interface{}
	srv := fakeGenerateServer(t, func(w http.ResponseWriter, r *http.Request) {
		var body map[string]interface{}
		_ = json.NewDecoder(r.Body).Decode(&body)
		got = append(got, body)
		w.Header().Set("Content-Type", "text/event-stream")
		sseLines(w, `event: result`, `data: {"code":"x = 1\n","passed":true}`, ``, `data: [DONE]`, ``)
	})
	defer srv.Close()
	fixture, err := os.ReadFile("../../../v3-service/testdata/first_reply_request.json")
	if err != nil {
		t.Fatal(err)
	}
	var want interface{}
	if err := json.Unmarshal(fixture, &want); err != nil {
		t.Fatal(err)
	}
	score := -1.5
	reply := &wire.V3FirstReply{Code: "print(\"total\")\n", GatesPassed: true, Score: &score, DeliverThreshold: &score}

	for _, req := range []wire.V3GenerateRequest{{FirstReply: reply}, {}} {
		if _, err := GenerateStreaming(context.Background(), srv.URL, "", req, nil); err != nil {
			t.Fatal(err)
		}
	}

	if len(got) != 2 {
		t.Fatalf("%d requests reached the service, want 2", len(got))
	}
	if !reflect.DeepEqual(got[0]["first_reply"], want) {
		t.Errorf("sent first_reply %v, want the fixture %v", got[0]["first_reply"], want)
	}
	if v, ok := got[1]["first_reply"]; ok {
		t.Errorf("a request with no first reply sent first_reply=%v", v)
	}
}

// The turn object goes out in the shape the V3 service reads: the service's
// own test posts the same request file.
func TestGenerateStreamingSendsTheTurn(t *testing.T) {
	var got map[string]interface{}
	srv := fakeGenerateServer(t, func(w http.ResponseWriter, r *http.Request) {
		_ = json.NewDecoder(r.Body).Decode(&got)
		w.Header().Set("Content-Type", "text/event-stream")
		sseLines(w, `event: result`, `data: {"code":"x = 1\n","passed":true}`, ``, `data: [DONE]`, ``)
	})
	defer srv.Close()
	fixture, err := os.ReadFile("../../../v3-service/testdata/turn_request.json")
	if err != nil {
		t.Fatal(err)
	}
	var want map[string]interface{}
	if err := json.Unmarshal(fixture, &want); err != nil {
		t.Fatal(err)
	}
	turn := &wire.V3Turn{StartStage: "refinement", Failures: []wire.V3Failure{
		{Code: "import sys\nprint(sum(sys.stdin))\n", Error: "Traceback (most recent call last):\n" +
			"  File \"solution.py\", line 2, in <module>\n    print(sum(sys.stdin))\n" +
			"TypeError: unsupported operand type(s) for +: 'int' and 'str'\n"},
		{Code: "import sys\nprint(totl)\n", Error: "Traceback (most recent call last):\n" +
			"  File \"solution.py\", line 2, in <module>\n    print(totl)\n" +
			"NameError: name 'totl' is not defined\n"},
	}}
	req := wire.V3GenerateRequest{FilePath: "solution.py", UserMessage: "Print the total of the numbers on stdin.", Turn: turn}

	if _, err := GenerateStreaming(context.Background(), srv.URL, "", req, nil); err != nil {
		t.Fatal(err)
	}

	if !reflect.DeepEqual(got["turn"], want["turn"]) {
		t.Errorf("sent turn %v, want the turn of the file %v", got["turn"], want["turn"])
	}
}

// The request id a caller passes travels to the service as a header, and a
// call without one sends none: it joins a candidate pool to the request that
// caused it.
func TestTheRequestIDTravelsAsAHeader(t *testing.T) {
	var got []string
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		got = append(got, r.Header.Get(wire.RequestIDHeader))
		w.Header().Set("Content-Type", "text/event-stream")
		if r.URL.Path == "/v3/plan" {
			sseLines(w, `event: result`, `data: {"steps":[{"id":"s1"}]}`, ``, `data: [DONE]`, ``)
			return
		}
		sseLines(w, `event: result`, `data: {"code":"x = 1\n"}`, ``, `data: [DONE]`, ``)
	}))
	defer srv.Close()

	ctx := context.Background()
	if _, err := GenerateStreaming(ctx, srv.URL, "req-generate", wire.V3GenerateRequest{}, nil); err != nil {
		t.Fatal(err)
	}
	if _, err := GenerateStreaming(ctx, srv.URL, "", wire.V3GenerateRequest{}, nil); err != nil {
		t.Fatal(err)
	}
	if _, err := PlanStreaming(ctx, srv.URL, "req-plan", wire.V3PlanRequest{}, nil); err != nil {
		t.Fatal(err)
	}
	if _, err := PlanStreaming(ctx, srv.URL, "", wire.V3PlanRequest{}, nil); err != nil {
		t.Fatal(err)
	}

	want := []string{"req-generate", "", "req-plan", ""}
	if !slices.Equal(got, want) {
		t.Errorf("the service saw request ids %q, want %q", got, want)
	}
}

func TestClientGenerateStreamingSendsBearerToken(t *testing.T) {
	var gotAuth []string
	srv := fakeGenerateServer(t, func(w http.ResponseWriter, r *http.Request) {
		gotAuth = append([]string(nil), r.Header.Values("Authorization")...)
		w.Header().Set("Content-Type", "text/event-stream")
		sseLines(w, `event: result`, `data: {"code":"x = 1\n","passed":true}`, ``, `data: [DONE]`, ``)
	})
	defer srv.Close()

	result, err := (Client{Token: "secret"}).GenerateStreaming(
		context.Background(), srv.URL, "", wire.V3GenerateRequest{FilePath: "a.py"}, nil)
	if err != nil {
		t.Fatalf("GenerateStreaming failed: %v", err)
	}
	if result == nil || result.Code != "x = 1\n" {
		t.Errorf("result = %+v, want code x = 1", result)
	}
	wantAuth := []string{"Bearer secret"}
	if !slices.Equal(gotAuth, wantAuth) {
		t.Errorf("Authorization headers = %q, want %q", gotAuth, wantAuth)
	}
}

func TestClientGenerateStreamingOmitsAuthWhenTokenEmpty(t *testing.T) {
	var gotAuth []string
	srv := fakeGenerateServer(t, func(w http.ResponseWriter, r *http.Request) {
		gotAuth = append([]string(nil), r.Header.Values("Authorization")...)
		w.Header().Set("Content-Type", "text/event-stream")
		sseLines(w, `event: result`, `data: {"code":"x = 1\n","passed":true}`, ``, `data: [DONE]`, ``)
	})
	defer srv.Close()

	result, err := (Client{}).GenerateStreaming(
		context.Background(), srv.URL, "", wire.V3GenerateRequest{FilePath: "a.py"}, nil)
	if err != nil {
		t.Fatalf("GenerateStreaming failed: %v", err)
	}
	if result == nil || result.Code != "x = 1\n" {
		t.Errorf("result = %+v, want code x = 1", result)
	}
	if len(gotAuth) != 0 {
		t.Errorf("Authorization headers = %q, want none", gotAuth)
	}
}

func TestClientGenerateStreamingBlocksRedirectWithoutLeakingToken(t *testing.T) {
	const token = "secret-v3-redirect-token"
	var targetHits atomic.Int32
	redirectTarget := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		targetHits.Add(1)
		w.WriteHeader(http.StatusOK)
	}))
	defer redirectTarget.Close()

	srv := fakeGenerateServer(t, func(w http.ResponseWriter, r *http.Request) {
		http.Redirect(w, r, redirectTarget.URL+"/v3/generate", http.StatusFound)
	})
	defer srv.Close()

	_, err := (Client{Token: token}).GenerateStreaming(
		context.Background(), srv.URL, "", wire.V3GenerateRequest{FilePath: "a.py"}, nil)
	if err == nil {
		t.Fatal("expected error on 302 redirect, got nil")
	}
	if !strings.Contains(err.Error(), "302") {
		t.Errorf("err = %q, want status 302", err.Error())
	}
	if strings.Contains(err.Error(), token) {
		t.Errorf("err leaked token: %q", err.Error())
	}
	if hits := targetHits.Load(); hits != 0 {
		t.Errorf("redirect target received %d requests, want 0", hits)
	}
}

func TestClientGenerateStreamingSurfaces401WithoutToken(t *testing.T) {
	const token = "secret-v3-unauth-token"
	srv := fakeGenerateServer(t, func(w http.ResponseWriter, r *http.Request) {
		http.Error(w, "unauthorized", http.StatusUnauthorized)
	})
	defer srv.Close()

	_, err := (Client{Token: token}).GenerateStreaming(
		context.Background(), srv.URL, "", wire.V3GenerateRequest{FilePath: "a.py"}, nil)
	if err == nil {
		t.Fatal("expected error on 401, got nil")
	}
	if !strings.Contains(err.Error(), "401") {
		t.Errorf("err = %q, want status 401", err.Error())
	}
	if strings.Contains(err.Error(), token) {
		t.Errorf("err leaked token: %q", err.Error())
	}
}

type roundTripFunc func(*http.Request) (*http.Response, error)

func (f roundTripFunc) RoundTrip(r *http.Request) (*http.Response, error) { return f(r) }

func TestClientGenerateStreamingScrubsTokenFromTransportErrorAndPreservesCancel(t *testing.T) {
	const token = "synthetic-v3-transport-secret"
	client := Client{
		Token: token,
		Transport: roundTripFunc(func(*http.Request) (*http.Response, error) {
			return nil, fmt.Errorf("transport aborted with token=%s: %w", token, context.Canceled)
		}),
	}

	_, err := client.GenerateStreaming(
		context.Background(), "http://v3.invalid", "", wire.V3GenerateRequest{FilePath: "a.py"}, nil)
	if err == nil {
		t.Fatal("expected transport error, got nil")
	}
	if !errors.Is(err, context.Canceled) {
		t.Errorf("err = %v, want errors.Is(err, context.Canceled) == true", err)
	}
	if strings.Contains(err.Error(), token) {
		t.Errorf("transport error leaked token: %q", err.Error())
	}
}

func TestParseCheckGivesTheAnswerOfTheService(t *testing.T) {
	var got *http.Request
	var body string
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		sent, _ := io.ReadAll(r.Body)
		got, body = r, string(sent)
		_, _ = io.WriteString(w, `{"status":"failed","error":"line 2"}`)
	}))
	defer srv.Close()

	result, err := (Client{Token: "secret"}).ParseCheck(context.Background(), srv.URL, "req-1", "app.py", "x = (")

	if want := (ParseResult{Status: ParseFailed, Error: "line 2"}); err != nil || result != want {
		t.Errorf("got %+v and the error %v, want %+v", result, err, want)
	}
	if got.Method != http.MethodPost || got.URL.Path != "/internal/parse_check" || body != `{"path":"app.py","source":"x = ("}` {
		t.Errorf("the service got %s %s %s", got.Method, got.URL.Path, body)
	}
	if got.Header.Get("Authorization") != "Bearer secret" || got.Header.Get(wire.RequestIDHeader) != "req-1" {
		t.Errorf("the service got the headers %v, want the token and the request id", got.Header)
	}
}

func TestParseCheckRefusesABadAnswer(t *testing.T) {
	for name, answer := range map[string]struct {
		status int
		body   string
	}{
		"another status code": {http.StatusServiceUnavailable, `{"status":"passed","error":""}`},
		"not JSON":            {http.StatusOK, "passed"},
		"an unknown status":   {http.StatusOK, `{"status":"maybe","error":""}`},
		"too long":            {http.StatusOK, `{"status":"passed","error":"` + strings.Repeat("x", maxParseAnswer) + `"}`},
	} {
		t.Run(name, func(t *testing.T) {
			srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
				w.WriteHeader(answer.status)
				_, _ = io.WriteString(w, answer.body)
			}))
			defer srv.Close()

			result, err := (Client{}).ParseCheck(context.Background(), srv.URL, "", "app.py", "x = 1")

			if err == nil {
				t.Errorf("got %+v, want an error", result)
			}
		})
	}
}

func TestParseCheckFollowsNoRedirect(t *testing.T) {
	var followed atomic.Int32
	other := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) { followed.Add(1) }))
	defer other.Close()
	srv := httptest.NewServer(http.RedirectHandler(other.URL, http.StatusTemporaryRedirect))
	defer srv.Close()

	_, err := (Client{Token: "secret"}).ParseCheck(context.Background(), srv.URL, "", "app.py", "x = 1")

	if err == nil || followed.Load() != 0 {
		t.Errorf("error %v and %d requests to the other address, want an error and 0", err, followed.Load())
	}
}

func TestParseCheckRemovesTheTokenFromAnError(t *testing.T) {
	client := Client{Token: "synthetic-secret", Transport: roundTripFunc(func(*http.Request) (*http.Response, error) {
		return nil, errors.New("connection with synthetic-secret refused")
	})}

	_, err := client.ParseCheck(context.Background(), "http://v3.invalid", "", "app.py", "x = 1")

	if err == nil || strings.Contains(err.Error(), "synthetic-secret") {
		t.Errorf("error %v, want an error without the token", err)
	}
}
