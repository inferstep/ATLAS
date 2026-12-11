package gates

import (
	"bytes"
	"encoding/json"
	"os"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/gates/gatestest"
	"github.com/itigges22/atlas-proxy/internal/openai"
)

func TestCalibrationReplay(t *testing.T) {
	counts := map[string]int{}
	gatestest.EachRecording(t, os.Getenv("ATLAS_FORM_CALIBRATION"), "testdata", func(row []byte, want string) {
		result := replayRecordedRow(t, row)
		if result != want {
			t.Fatalf("got %s, want %s", result, want)
		}
		counts[result]++
	})
	t.Logf("frozen rows by verdict: %v", counts)
}

func replayRecordedRow(t *testing.T, data []byte) string {
	t.Helper()
	var row struct {
		Body  struct{ Tools []openai.Tool }
		Reply *string
	}
	if err := json.Unmarshal(data, &row); err != nil {
		t.Fatal("invalid calibration row")
	}
	if row.Reply == nil {
		return "missing"
	}
	reply := recordedStream(t, *row.Reply)
	before := marshal(t, reply)
	var failures []Failure
	for _, enabled := range []bool{false, true} {
		form, err := NewForm(enabled, row.Body.Tools)
		if err != nil {
			t.Fatal("cannot compile the recorded request's tool definitions")
		}
		failures, err = form.CheckStream(reply)
		if err != nil || (!enabled && len(failures) != 0) {
			t.Fatalf("unexpected gate fault or rejection (enabled=%t)", enabled)
		}
		if !bytes.Equal(before, marshal(t, reply)) {
			t.Fatalf("gate changed a recorded candidate (enabled=%t)", enabled)
		}
	}
	switch {
	case len(failures) != 0:
		return failures[0].Check
	case len(reply.ToolCalls) != 0:
		return "call"
	case reply.Content == nil || strings.TrimSpace(*reply.Content) == "":
		t.Fatal("accepted an empty recorded reply")
	case len(row.Body.Tools) == 0:
		return "side"
	}
	return "text"
}

func recordedStream(t *testing.T, raw string) openai.SelectedReply {
	t.Helper()
	var reply openai.SelectedReply
	var content strings.Builder
	for line := range strings.SplitSeq(raw, "\n") {
		payload, ok := strings.CutPrefix(line, "data: ")
		if !ok || payload == "[DONE]" {
			continue
		}
		choice := recordedChoice(t, payload)
		if choice == nil {
			continue // The usage frame has no choice.
		}
		if choice.Delta.Content != nil {
			content.WriteString(*choice.Delta.Content)
		}
		reply.ToolCalls = append(reply.ToolCalls, choice.Delta.ToolCalls...)
		if choice.FinishReason != nil {
			reply.FinishReason = *choice.FinishReason
		}
	}
	if reply.FinishReason == "" {
		t.Fatal("missing recorded finish reason")
	}
	if content.Len() > 0 {
		s := content.String()
		reply.Content = &s
	}
	return reply
}

func recordedChoice(t *testing.T, payload string) *openai.ChunkChoice {
	t.Helper()
	var frame openai.Chunk
	if err := json.Unmarshal([]byte(payload), &frame); err != nil {
		t.Fatal("invalid recorded stream frame")
	}
	if len(frame.Choices) == 0 {
		return nil
	}
	if len(frame.Choices) != 1 || frame.Choices[0].Index != 0 {
		t.Fatal("unexpected additional choice in calibration data")
	}
	return &frame.Choices[0]
}
