package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
)

func TestContextMethodSetsOnlyItsSwitches(t *testing.T) {
	layer1 := []string{"CompiledPrompt", "SessionScope"}
	full := []string{"CompiledPrompt", "SessionScope", "SessionRank", "SessionRecall"}
	for value, turnedOn := range map[string][]string{"": nil, "off": nil, "layer1": layer1, "full": full} {
		t.Setenv("ATLAS_CONTEXT_METHOD", value)
		want := productHandler("", "", "", 1, candidates{})
		for _, name := range turnedOn {
			reflect.ValueOf(&want).Elem().FieldByName(name).SetBool(true)
		}

		method, err := contextMethodSetting(false, false)
		got := productHandler("", "", "", 1, candidates{})
		setContextMethod(&got, method)

		got.ClientKey, want.ClientKey = nil, nil // Functions are never equal.
		if err != nil || !reflect.DeepEqual(got, want) {
			t.Errorf("ATLAS_CONTEXT_METHOD=%q: got %+v, error %v; want %+v", value, got, err, want)
		}
	}
}

func TestTheEndpointDoesNotStartWithAWrongContextMethod(t *testing.T) {
	dir := t.TempDir()
	binary := filepath.Join(dir, "atlas-endpoint")
	if out, err := exec.Command("go", "build", "-buildvcs=false", "-o", binary, ".").CombinedOutput(); err != nil {
		t.Fatalf("go build: %v\n%s", err, out)
	}
	for _, test := range []struct {
		settings []string
		want     string
	}{
		{[]string{"ATLAS_CONTEXT_METHOD=layer2"}, "ATLAS_CONTEXT_METHOD must be off, layer1 or full"},
		{[]string{"ATLAS_CONTEXT_METHOD=true"}, "ATLAS_CONTEXT_METHOD must be off, layer1 or full"},
		{[]string{"ATLAS_CONTEXT_METHOD=layer1", "ATLAS_EVIDENCE_CHAIN=true"}, "ATLAS_CONTEXT_METHOD must be off when ATLAS_EVIDENCE_CHAIN is true"},
		{[]string{"ATLAS_CONTEXT_METHOD=full", "ATLAS_CANDIDATES=true"}, "ATLAS_CONTEXT_METHOD must be off when ATLAS_CANDIDATES is true"},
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
