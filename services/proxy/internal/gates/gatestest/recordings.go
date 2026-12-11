// Package gatestest reads the frozen form fixtures for the validator and route replays.
package gatestest

import (
	"bytes"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// EachRecording verifies the manifest, label file and request files before passing their rows to the replay.
func EachRecording(t *testing.T, dir, fixtures string, visit func(row []byte, label string)) {
	t.Helper()
	if dir == "" {
		t.Skip("set ATLAS_FORM_CALIBRATION to replay the private calibration files")
	}
	const manifestSHA = "e3b3f17789e0cf1ea34356d53159482805950f6d5058d150739d7fb35f73c178"
	runs := verifiedLines(t, filepath.Join(dir, "runs.jsonl"), manifestSHA)
	const labelsSHA = "9de8f22cb110f900009828fb94a94ccafd408695aa4659491e50bf5708e61805"
	labels := verifiedLines(t, filepath.Join(fixtures, "phase0.txt"), labelsSHA)
	if len(labels) != len(runs) {
		t.Fatal("manifest and label file have different session counts")
	}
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
			visit(row, fields[j+1])
		}
	}
}

func verifiedLines(t *testing.T, path, digest string) [][]byte {
	t.Helper()
	data := ReadVerified(t, path, digest)
	return bytes.Split(bytes.TrimSuffix(data, []byte("\n")), []byte("\n"))
}

// ReadVerified checks the source digest before the replay consumes the data.
func ReadVerified(t *testing.T, path, digest string) []byte {
	t.Helper()
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal("cannot read a calibration input")
	}
	if fmt.Sprintf("%x", sha256.Sum256(data)) != digest {
		t.Fatal("calibration input digest changed")
	}
	return data
}
