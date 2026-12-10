package gates

import (
	"bytes"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

func TestCalibrationReplay(t *testing.T) {
	dir := os.Getenv("ATLAS_FORM_CALIBRATION")
	if dir == "" {
		t.Skip("set ATLAS_FORM_CALIBRATION to replay the private calibration files")
	}
	const manifestSHA = "e3b3f17789e0cf1ea34356d53159482805950f6d5058d150739d7fb35f73c178"
	runs := verifiedLines(t, filepath.Join(dir, "runs.jsonl"), manifestSHA)
	const labelsSHA = "9de8f22cb110f900009828fb94a94ccafd408695aa4659491e50bf5708e61805"
	labels := verifiedLines(t, "testdata/phase0.txt", labelsSHA)
	if len(labels) != len(runs) {
		t.Fatal("manifest and label file have different session counts")
	}
	counts := map[string]int{}
	for i, line := range runs {
		var run struct {
			Requests string `json:"requests_file"`
		}
		if err := json.Unmarshal(line, &run); err != nil {
			t.Fatal("invalid run manifest")
		}
		fields := strings.Fields(string(labels[i]))
		rows := verifiedLines(t, filepath.Join(dir, run.Requests), fields[0])
		if len(rows) != len(fields)-1 {
			t.Fatalf("session %d: request count changed", i+1)
		}
		for j, row := range rows {
			result := replayRecordedRow(t, row)
			if want := fields[j+1]; result != want {
				t.Fatalf("session %d, row %d: got %s, want %s", i+1, j+1, result, want)
			}
			counts[result]++
		}
	}
	t.Logf("frozen rows by verdict: %v", counts)
}

func verifiedLines(t *testing.T, path, digest string) [][]byte {
	t.Helper()
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal("cannot read a calibration input")
	}
	if fmt.Sprintf("%x", sha256.Sum256(data)) != digest {
		t.Fatal("calibration input digest changed")
	}
	return bytes.Split(bytes.TrimSuffix(data, []byte("\n")), []byte("\n"))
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
