package conformance_test

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"reflect"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/conformance/testdata/managed"
	"github.com/itigges22/atlas-proxy/internal/openai"
)

func checkJSON(t *testing.T, got []byte, want string) {
	t.Helper()
	var actual, expected any
	if err := json.Unmarshal(got, &actual); err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal([]byte(want), &expected); err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(actual, expected) {
		t.Fatalf("received %s\nwant %s", got, want)
	}
}

type streamReader struct {
	*bufio.Reader
	usageField string
}

func (s streamReader) payload(t *testing.T) []byte {
	t.Helper()
	line, err := s.ReadBytes('\n')
	if err != nil || !bytes.HasPrefix(line, []byte("data: ")) {
		t.Fatalf("expected data event, got %q (%v)", line, err)
	}
	if separator, err := s.ReadString('\n'); err != nil || separator != "\n" {
		t.Fatalf("event separator = %q (%v)", separator, err)
	}
	return bytes.TrimSuffix(line[len("data: "):], []byte("\n"))
}

func (s streamReader) choice(t *testing.T, delta, finish string) {
	t.Helper()
	want := fmt.Sprintf(`{"id":"chatcmpl-fixture","object":"chat.completion.chunk","model":"test-model","created":1,
		"choices":[{"index":0,"delta":%s,"finish_reason":%s}]%s}`, delta, finish, s.usageField)
	checkJSON(t, s.payload(t), want)
}

func managedServer(t *testing.T, choose func(context.Context) (openai.SelectedReply, error)) *httptest.Server {
	t.Helper()
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		body, err := io.ReadAll(r.Body)
		if err != nil {
			t.Error(err)
			return
		}
		if err := managed.Write(r.Context(), w, body, choose); err != nil && !errors.Is(err, errEngineStopped) && r.Context().Err() == nil {
			t.Error(err)
		}
	}))
	t.Cleanup(server.Close)
	return server
}

var errEngineStopped = errors.New("fixture engine stopped")

func readThroughRepair(t *testing.T, request, usageField string, reply openai.SelectedReply, result error) streamReader {
	t.Helper()
	choose := make(chan struct{})
	server := managedServer(t, func(ctx context.Context) (openai.SelectedReply, error) {
		select {
		case <-ctx.Done():
			return openai.SelectedReply{}, ctx.Err()
		case <-choose:
			return reply, result
		}
	})
	resp := post(t, server, fixture(t, request))
	checkHeaders(t, resp, 200, "text/event-stream")
	reader := streamReader{Reader: bufio.NewReader(resp.Body), usageField: usageField}
	for _, reasoning := range []string{
		`\nATLAS: draft (candidate 1)\n`, `First draft.\n`,
		`\nATLAS: draft (candidate 2)\n`, `Second draft.\n`,
		`\nATLAS: repair (candidate 3)\n`, `Checking the greeting.\n`,
	} {
		reader.choice(t, `{"reasoning_content":"`+reasoning+`"}`, "null")
	}
	// All three stages reached the HTTP reader before the producer could return its choice.
	close(choose)
	return reader
}

func (s streamReader) end(t *testing.T) {
	t.Helper()
	if event := string(s.payload(t)); event != "[DONE]" {
		t.Fatalf("terminal event = %q, want [DONE]", event)
	}
	if rest := readBody(t, s); len(rest) != 0 {
		t.Fatalf("unexpected bytes after [DONE]: %q", rest)
	}
}

func TestManagedText(t *testing.T) {
	reader := readThroughRepair(t, "opencode/2.5.1-read-result.json", `,"usage":null`, managed.TextReply(), nil)
	reader.choice(t, `{"reasoning_content":"\nATLAS: selected (candidate 3)\n"}`, "null")
	reader.choice(t, `{"role":"assistant","content":"Hello from the selected reply."}`, "null")
	reader.choice(t, "{}", `"stop"`)
	checkJSON(t, reader.payload(t), `{"id":"chatcmpl-fixture","object":"chat.completion.chunk","created":1,"model":"test-model",
		"choices":[],"usage":{"prompt_tokens":12,"completion_tokens":6,"total_tokens":18}}`)
	reader.end(t)
}

func TestManagedTools(t *testing.T) {
	reply := openai.SelectedReply{Candidate: 3, FinishReason: "tool_calls", ToolCalls: []openai.ToolCallDelta{
		{Index: 0, ID: "call_a", Type: "function", Function: &openai.FunctionDelta{Name: "read", Arguments: `{"path":`}},
		{Index: 1, ID: "call_b", Type: "function", Function: &openai.FunctionDelta{Name: "count", Arguments: `{"n":`}},
		{Index: 0, Function: &openai.FunctionDelta{Arguments: `"note"}`}},
		{Index: 1, Function: &openai.FunctionDelta{Arguments: `2}`}},
	}}
	reader := readThroughRepair(t, "writer/edge-tools.json", "", reply, nil)
	reader.choice(t, `{"reasoning_content":"\nATLAS: selected (candidate 3)\n"}`, "null")
	reader.choice(t, `{"role":"assistant"}`, "null")
	for _, call := range []string{
		`{"index":0,"id":"call_a","type":"function","function":{"name":"read","arguments":"{\"path\":"}}`,
		`{"index":1,"id":"call_b","type":"function","function":{"name":"count","arguments":"{\"n\":"}}`,
		`{"index":0,"function":{"arguments":"\"note\"}"}}`,
		`{"index":1,"function":{"arguments":"2}"}}`,
	} {
		reader.choice(t, `{"tool_calls":[`+call+`]}`, "null")
	}
	reader.choice(t, "{}", `"tool_calls"`)
	reader.end(t)
}

func TestErrorAfterHeaders(t *testing.T) {
	reader := readThroughRepair(t, "opencode/2.5.1-read-result.json", `,"usage":null`, openai.SelectedReply{}, errEngineStopped)
	checkJSON(t, reader.payload(t), `{"error":{"message":"fixture engine stopped","type":"server_error","param":null,"code":null}}`)
	if rest := readBody(t, reader); len(rest) != 0 {
		t.Fatalf("unexpected bytes after the error: %q", rest)
	}
}

func TestManagedCompleteReply(t *testing.T) {
	server := managedServer(t, func(context.Context) (openai.SelectedReply, error) {
		return managed.TextReply(), nil
	})
	resp := post(t, server, []byte(`{"model":"test-model","stream":false,"messages":[{"role":"user","content":"Say hello."}]}`))
	checkHeaders(t, resp, 200, "application/json")
	checkJSON(t, readBody(t, resp.Body), `{"id":"chatcmpl-fixture","object":"chat.completion","created":1,"model":"test-model",
		"choices":[{"index":0,"message":{"role":"assistant","content":"Hello from the selected reply."},"finish_reason":"stop"}],
		"usage":{"prompt_tokens":12,"completion_tokens":6,"total_tokens":18}}`)
}
