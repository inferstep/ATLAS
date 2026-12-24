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

func TestNoSwitchIsOnWithoutAResearchSetting(t *testing.T) {
	for _, name := range []string{"ATLAS_SWITCHES_ON", "ATLAS_CONTEXT_METHOD", "ATLAS_EVIDENCE_CHAIN"} {
		t.Setenv(name, "") // The test ends with the first value again, also after Unsetenv.
	}
	for _, absent := range []bool{false, true} {
		if absent {
			os.Unsetenv("ATLAS_SWITCHES_ON")
		}
		got, want := productHandler("", "", "", 1, candidates{}), productHandler("", "", "", 1, candidates{})

		err := applyResearchSettings(&got)

		got.ClientKey, want.ClientKey = nil, nil // Functions are never equal.
		if err != nil || !reflect.DeepEqual(got, want) {
			t.Errorf("ATLAS_SWITCHES_ON absent=%v: got %+v, error %v; want %+v", absent, got, err, want)
		}
		for _, name := range waitingSwitches {
			if reflect.ValueOf(got).FieldByName(name).Bool() {
				t.Errorf("ATLAS_SWITCHES_ON absent=%v: %s is on", absent, name)
			}
		}
	}
}

// waitingSwitches are the names that ATLAS_SWITCHES_ON knows.
var waitingSwitches = []string{
	"ApplyGate", "LoopChecks", "MaskingTuned", "PlanElement", "SessionRowRepair", "SessionRuleGate", "ShortToolView", "SyntaxCheck",
}

func TestEachNameSetsOnlyItsSwitch(t *testing.T) {
	for _, name := range waitingSwitches {
		t.Setenv("ATLAS_SWITCHES_ON", " "+name+" ")
		got, want := productHandler("", "", "", 1, candidates{}), productHandler("", "", "", 1, candidates{})
		reflect.ValueOf(&want).Elem().FieldByName(name).SetBool(true)

		err := setSwitchesOn(&got)

		got.ClientKey, want.ClientKey = nil, nil // Functions are never equal.
		if err != nil || !reflect.DeepEqual(got, want) {
			t.Errorf("ATLAS_SWITCHES_ON=%s: got %+v, error %v; want %+v", name, got, err, want)
		}
	}
}

func TestTheEndpointStartsWithTheseSwitches(t *testing.T) {
	engine, _ := newFakeEngine(t)
	const allButSyntaxCheck = "PlanElement, SessionRuleGate, SessionRowRepair, MaskingTuned, ShortToolView, ApplyGate, LoopChecks"
	for _, settings := range [][]string{
		{"ATLAS_SWITCHES_ON=PlanElement", "ATLAS_CONTEXT_METHOD=layer1"},
		{"ATLAS_SWITCHES_ON=PlanElement", "ATLAS_CONTEXT_METHOD=full"},
		// Without SyntaxCheck, the endpoint does not read the wrong address.
		{"ATLAS_SWITCHES_ON=" + allButSyntaxCheck, "ATLAS_CONTEXT_METHOD=full", "ATLAS_V3_URL=localhost:8070"},
	} {
		startEndpoint(t, engine.URL, settings...) // It stops the test when the program does not listen.
	}
}

func TestTheEndpointDoesNotStartWithAWrongResearchSetting(t *testing.T) {
	const knownSwitches = "known switches are ApplyGate,LoopChecks,MaskingTuned,PlanElement,SessionRowRepair,SessionRuleGate,ShortToolView,SyntaxCheck"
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
		{[]string{"ATLAS_SWITCHES_ON=TextGates"}, `ATLAS_SWITCHES_ON has the empty or unknown switch \"TextGates\"; ` + knownSwitches},
		{[]string{"ATLAS_SWITCHES_ON=ApplyGate,,LoopChecks"}, `ATLAS_SWITCHES_ON has the empty or unknown switch \"\"; ` + knownSwitches},
		{[]string{"ATLAS_SWITCHES_ON=applygate"}, `ATLAS_SWITCHES_ON has the empty or unknown switch \"applygate\"; ` + knownSwitches},
		{[]string{"ATLAS_SWITCHES_ON=PlanElement", "ATLAS_CONTEXT_METHOD=off"}, "PlanElement in ATLAS_SWITCHES_ON has no effect with ATLAS_CONTEXT_METHOD=off"},
		{[]string{"ATLAS_SWITCHES_ON=SyntaxCheck", "ATLAS_V3_URL=localhost:8070"}, "ATLAS_V3_URL must be an http or https address"},
		{[]string{"ATLAS_SWITCHES_ON=SyntaxCheck", "ATLAS_V3_REPAIRS=two"}, "ATLAS_V3_REPAIRS must be a whole number, 0 or more"},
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
