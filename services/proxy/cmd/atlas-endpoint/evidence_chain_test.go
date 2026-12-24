package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

func TestEvidenceChainSetting(t *testing.T) {
	for value, want := range map[string]bool{"": false, "false": false, "true": true} {
		t.Setenv("ATLAS_EVIDENCE_CHAIN", value)

		got, err := evidenceChainSetting(false)

		if err != nil || got != want {
			t.Errorf("ATLAS_EVIDENCE_CHAIN=%q: got %v, error %v; want %v", value, got, err, want)
		}
	}
}

func TestTheEndpointDoesNotStartWithAWrongEvidenceChainSetting(t *testing.T) {
	dir := t.TempDir()
	binary := filepath.Join(dir, "atlas-endpoint")
	if out, err := exec.Command("go", "build", "-buildvcs=false", "-o", binary, ".").CombinedOutput(); err != nil {
		t.Fatalf("go build: %v\n%s", err, out)
	}
	for _, test := range []struct {
		settings []string
		want     string
	}{
		{[]string{"ATLAS_EVIDENCE_CHAIN=maybe"}, "ATLAS_EVIDENCE_CHAIN must be true or false"},
		{[]string{"ATLAS_EVIDENCE_CHAIN=true", "ATLAS_CANDIDATES=true"}, "ATLAS_EVIDENCE_CHAIN and ATLAS_CANDIDATES cannot both be true"},
		{[]string{"ATLAS_EVIDENCE_CHAIN=true", "ATLAS_V3_URL=localhost:8070"}, "ATLAS_V3_URL must be an http or https address"},
		{[]string{"ATLAS_EVIDENCE_CHAIN=true", "ATLAS_V3_MODEL_CALLS=-1"}, "ATLAS_V3_MODEL_CALLS must be a whole number, 0 or more"},
		{[]string{"ATLAS_EVIDENCE_CHAIN=true", "ATLAS_V3_CANDIDATES=0"}, "ATLAS_V3_CANDIDATES must be a whole number, 1 or more"},
		{[]string{"ATLAS_EVIDENCE_CHAIN=true", "ATLAS_V3_REPAIRS=two"}, "ATLAS_V3_REPAIRS must be a whole number, 0 or more"},
	} {
		cmd := exec.Command(binary)
		cmd.Env = append(os.Environ(), "HOME="+dir, "ATLAS_SERVICE_TOKEN_FILE="+filepath.Join(dir, "absent-token"),
			"ATLAS_PROXY_HOST=127.0.0.1", "ATLAS_PROXY_PORT=0")
		cmd.Env = append(cmd.Env, test.settings...)

		output, err := cmd.CombinedOutput()

		if err == nil || !strings.Contains(string(output), test.want) {
			t.Errorf("%v: error %v, output\n%s\nwant an error exit with %q", test.settings, err, output, test.want)
		}
	}
}
