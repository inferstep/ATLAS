// Package v3client is the proxy's client for the V3 Python service: the
// /v3/generate and /v3/plan event streams, and the parse check. It reads no
// setting: the caller passes the request id.
package v3client

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/wire"
)

// sseDataPrefix starts the data line of a server-sent event.
const sseDataPrefix = "data: "

// ProgressFn is called for each V3 pipeline progress event.
// `data` carries the structured payload from the V3 service: counts, timings,
// indices, strategy labels. Empty for stages without one; the proxy bridge
// falls back to the human-readable `detail` in that case.
type ProgressFn func(stage, detail string, data map[string]interface{})

// Client sends requests to the V3 Python service.
// When Token is not empty, outbound requests carry Authorization: Bearer <Token>.
// When Transport is nil, http.DefaultTransport is used.
type Client struct {
	Token     string
	Transport http.RoundTripper
}

// noRedirects stops http.Client from following redirects, so a service token
// is never forwarded to another host or port.
func noRedirects(*http.Request, []*http.Request) error {
	return http.ErrUseLastResponse
}

type scrubbedError struct {
	msg string
	err error
}

func (e *scrubbedError) Error() string { return e.msg }
func (e *scrubbedError) Unwrap() error { return e.err }

// scrubToken removes token from any error message leaving the client while
// preserving wrapped sentinel errors such as context.Canceled and
// context.DeadlineExceeded.
func scrubToken(err error, token string) error {
	if err == nil || token == "" {
		return err
	}
	msg := err.Error()
	if !strings.Contains(msg, token) {
		return err
	}
	return &scrubbedError{
		msg: strings.ReplaceAll(msg, token, "[REDACTED]"),
		err: err,
	}
}

// GenerateStreaming sends a file generation request to the V3 Python
// service and streams progress events back via the callback. Returns the
// final result when the pipeline completes.
//
// requestID travels as wire.RequestIDHeader when it is not empty.
func GenerateStreaming(reqCtx context.Context, v3URL, requestID string,
	req wire.V3GenerateRequest, onProgress ProgressFn) (*wire.V3GenerateResponse, error) {
	return (Client{}).GenerateStreaming(reqCtx, v3URL, requestID, req, onProgress)
}

// GenerateStreaming sends a file generation request to the V3 Python
// service and streams progress events back via the callback. Returns the
// final result when the pipeline completes.
//
// When c.Token is not empty, the request carries Authorization: Bearer <c.Token>.
// Redirects are not followed, so the token cannot be sent to another host or port.
func (c Client) GenerateStreaming(reqCtx context.Context, v3URL, requestID string,
	req wire.V3GenerateRequest, onProgress ProgressFn) (res *wire.V3GenerateResponse, err error) {
	defer func() { err = scrubToken(err, c.Token) }()
	endpoint := v3URL + "/v3/generate"
	// Bind the agent's request context so a user Ctrl-C (which cancels
	// ctx.Ctx via /cancel) actually aborts an in-flight V3 run. The
	// May-10 comment claimed cancellation "still works", but http.NewRequest
	// carried no context, so Ctrl-C could not stop a multi-minute
	// PlanSearch — exactly the "ctrl-c does not stop it" report. nil falls
	// back to Background for any non-agent caller.
	if reqCtx == nil {
		reqCtx = context.Background()
	}

	httpReq, err := c.newRequest(reqCtx, endpoint, requestID, req)
	if err != nil {
		return nil, err
	}

	// Abort is user-driven via the bound request context.
	client := &http.Client{
		Transport:     c.Transport,
		CheckRedirect: noRedirects,
	}
	resp, err := client.Do(httpReq)
	if err != nil {
		return nil, fmt.Errorf("V3 service call failed: %w", err)
	}
	defer func() { _ = resp.Body.Close() }()

	if resp.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("V3 service returned %d", resp.StatusCode)
	}

	// Read SSE stream: progress events + final result
	scanner := bufio.NewScanner(resp.Body)
	scanner.Buffer(make([]byte, 0, 1<<20), 1<<20) // 1MB buffer
	result, resultErr := readV3GenerateStream(scanner, onProgress)

	if result == nil {
		// "completed without result" was the message for every one of
		// these, including the case where this side hung up: the context
		// ends, the request is cancelled, Scan returns false, and V3 is
		// blamed for finishing empty while it was still working. Report
		// which of them actually happened.
		switch {
		case resultErr != nil:
			return nil, resultErr
		case reqCtx.Err() != nil:
			return nil, fmt.Errorf("V3 call ended before a result: %w", reqCtx.Err())
		case scanner.Err() != nil:
			return nil, fmt.Errorf("V3 stream ended early: %w", scanner.Err())
		default:
			return nil, fmt.Errorf("V3 stream closed without sending a result event")
		}
	}
	return result, nil
}

// newRequest builds the POST of req to the V3 service, with the token of the client.
func (c Client) newRequest(reqCtx context.Context, endpoint, requestID string, req any) (*http.Request, error) {
	body, err := json.Marshal(req)
	if err != nil {
		return nil, fmt.Errorf("marshal V3 request: %w", err)
	}

	httpReq, err := http.NewRequestWithContext(reqCtx, "POST", endpoint, bytes.NewReader(body))
	if err != nil {
		return nil, fmt.Errorf("create V3 request: %w", err)
	}
	httpReq.Header.Set("Content-Type", "application/json")
	// Trace identity, forwarded so a candidate pool can be joined back to the
	// request that caused it. It is a JOIN KEY only: it may be absent, it may
	// repeat outside a controlled harness, and nothing downstream may treat it
	// as unique or as cancellation authority. It never reaches the model.
	if requestID != "" {
		httpReq.Header.Set(wire.RequestIDHeader, requestID)
	}
	if c.Token != "" {
		httpReq.Header.Set("Authorization", "Bearer "+c.Token)
	}
	return httpReq, nil
}

// readV3GenerateStream reads the V3 event stream to its end: it passes each
// progress event to onProgress and returns the result event, or why the
// result could not be decoded.
func readV3GenerateStream(scanner *bufio.Scanner, onProgress ProgressFn) (*wire.V3GenerateResponse, error) {
	var result *wire.V3GenerateResponse
	var resultErr error

	for scanner.Scan() {
		line := scanner.Text()

		// Final result event
		if strings.HasPrefix(line, "event: result") {
			// Next line has the data
			if scanner.Scan() {
				dataLine := scanner.Text()
				result, resultErr = decodeV3Result(dataLine, result, resultErr)
			}
			continue
		}

		// Done marker
		if line == "data: [DONE]" {
			break
		}

		// Progress event
		reportV3Progress(line, onProgress)
	}
	return result, resultErr
}

// decodeV3Result decodes the data line of a result event. A line that is no
// data line leaves the result and its error as they were.
func decodeV3Result(dataLine string, result *wire.V3GenerateResponse, resultErr error) (*wire.V3GenerateResponse, error) {
	if strings.HasPrefix(dataLine, sseDataPrefix) {
		data := strings.TrimPrefix(dataLine, sseDataPrefix)
		var r wire.V3GenerateResponse
		if err := json.Unmarshal([]byte(data), &r); err != nil {
			resultErr = fmt.Errorf("V3 sent a result this proxy could not decode "+
				"(%d bytes): %w", len(data), err)
		} else {
			result = &r
			resultErr = nil
		}
	}
	return result, resultErr
}

// reportV3Progress passes a progress event line to onProgress. A line that
// does not decode as one is skipped.
func reportV3Progress(line string, onProgress ProgressFn) {
	if strings.HasPrefix(line, sseDataPrefix) {
		data := strings.TrimPrefix(line, sseDataPrefix)
		var event struct {
			Stage  string                 `json:"stage"`
			Detail string                 `json:"detail"`
			Data   map[string]interface{} `json:"data"`
		}
		if json.Unmarshal([]byte(data), &event) == nil && onProgress != nil {
			onProgress(event.Stage, event.Detail, event.Data)
		}
	}
}

// PlanStreaming sends a plan-generation request to the V3 Python
// service and streams plan_* progress events through the callback.
// Returns the winning Plan when the planner finishes.
//
// Plans are cheap-but-not-free: 3 candidate samples × ~5s each = ~15s
// wall time, mostly dominated by the LLM. Timeout is 5 min — well above
// expected (15s) and below the agent loop's overall request timeout.
func PlanStreaming(reqCtx context.Context, v3URL, requestID string, req wire.V3PlanRequest,
	onProgress ProgressFn) (*wire.Plan, error) {
	body, err := json.Marshal(req)
	if err != nil {
		return nil, fmt.Errorf("marshal plan request: %w", err)
	}

	endpoint := v3URL + "/v3/plan"
	// Bind the agent's request context so a user Ctrl-C (via /cancel)
	// aborts an in-flight plan run, mirroring GenerateStreaming.
	// nil falls back to Background for any non-agent caller.
	if reqCtx == nil {
		reqCtx = context.Background()
	}
	httpReq, err := http.NewRequestWithContext(reqCtx, "POST", endpoint, bytes.NewReader(body))
	if err != nil {
		return nil, fmt.Errorf("create plan request: %w", err)
	}
	httpReq.Header.Set("Content-Type", "application/json")
	if requestID != "" {
		httpReq.Header.Set(wire.RequestIDHeader, requestID)
	}

	// May 10 2026: timeout removed (was 5 min). Plan generation can run
	// long on multi-candidate scoring; bounding it via the client
	// timeout killed slow-but-progressing calls. Abort is user-driven
	// via the bound request context.
	client := &http.Client{}
	resp, err := client.Do(httpReq)
	if err != nil {
		return nil, fmt.Errorf("plan call failed: %w", err)
	}
	defer func() { _ = resp.Body.Close() }()

	if resp.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("plan service returned %d", resp.StatusCode)
	}

	scanner := bufio.NewScanner(resp.Body)
	// The plan result is one SSE `data:` line: a flat step list plus rationale
	// and scoring metadata. 1MB comfortably bounds it while still clearing the
	// 64KB scanner default, which a verbose plan could trip (ErrTooLong would
	// silently drop the plan).
	scanner.Buffer(make([]byte, 0, 64<<10), 1<<20)

	plan := readPlanStream(scanner, onProgress)

	if err := scanner.Err(); err != nil {
		// Most likely bufio.ErrTooLong on an oversized result line. Surface it
		// so the cause is diagnosable instead of a misleading "no result".
		return nil, fmt.Errorf("reading plan stream: %w", err)
	}

	if plan == nil {
		return nil, fmt.Errorf("plan service completed without result")
	}

	return plan, nil
}

// readPlanStream reads the plan event stream to its end: it passes each
// progress event to onProgress and returns the plan of the result event, or
// nil when no result decoded.
func readPlanStream(scanner *bufio.Scanner, onProgress ProgressFn) *wire.Plan {
	var plan *wire.Plan

	for scanner.Scan() {
		line := scanner.Text()

		if strings.HasPrefix(line, "event: result") {
			if scanner.Scan() {
				dataLine := scanner.Text()
				plan = decodePlanResult(dataLine, plan)
			}
			continue
		}

		if line == "data: [DONE]" {
			break
		}

		reportV3Progress(line, onProgress)
	}
	return plan
}

// decodePlanResult decodes the data line of a plan's result event. A line that
// is no data line, or does not decode, leaves the plan as it was.
func decodePlanResult(dataLine string, plan *wire.Plan) *wire.Plan {
	if strings.HasPrefix(dataLine, sseDataPrefix) {
		data := strings.TrimPrefix(dataLine, sseDataPrefix)
		var p wire.Plan
		if json.Unmarshal([]byte(data), &p) == nil {
			return &p
		}
	}
	return plan
}

// The results of a parse check.
const (
	ParsePassed     = "passed"
	ParseFailed     = "failed"
	ParseNotChecked = "not_checked" // V3 has no parser for the language of the file.
)

// ParseResult is the answer of the parse check of one file. Error is empty unless Status is ParseFailed.
type ParseResult struct {
	Status string `json:"status"`
	Error  string `json:"error"`
}

// maxParseAnswer is far above the largest real answer: a status and one error of the parser.
const maxParseAnswer = 64 << 10

// ParseCheck asks the V3 service if the source of a file parses. V3 runs no code of it.
// The token, the request id and the redirects follow the rules of GenerateStreaming.
func (c Client) ParseCheck(ctx context.Context, v3URL, requestID, path, source string) (result ParseResult, err error) {
	defer func() { err = scrubToken(err, c.Token) }()
	req, err := c.newRequest(ctx, v3URL+"/internal/parse_check", requestID, map[string]string{"path": path, "source": source})
	if err != nil {
		return ParseResult{}, err
	}
	resp, err := (&http.Client{Transport: c.Transport, CheckRedirect: noRedirects}).Do(req)
	if err != nil {
		return ParseResult{}, fmt.Errorf("parse check failed: %w", err)
	}
	defer func() { _ = resp.Body.Close() }()
	if resp.StatusCode != http.StatusOK {
		return ParseResult{}, fmt.Errorf("parse check returned %d", resp.StatusCode)
	}
	if err := json.NewDecoder(io.LimitReader(resp.Body, maxParseAnswer)).Decode(&result); err != nil {
		return ParseResult{}, fmt.Errorf("read parse check: %w", err)
	}
	switch result.Status {
	case ParsePassed, ParseFailed, ParseNotChecked:
		return result, nil
	}
	return ParseResult{}, errors.New("parse check gave an unknown status")
}
