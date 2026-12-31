package main

import (
	"maps"
	"reflect"
	"strings"
	"testing"
)

// The code behind these settings is gone. An old configuration still starts the endpoint, also with a value that was an error.
func TestTheRemovedSettingsGiveOnlyAWarning(t *testing.T) {
	engine, _ := newFakeEngine(t)
	for _, test := range []struct {
		name         string
		values       map[string]string
		wantWarnings int
	}{
		{"old values", map[string]string{
			"ATLAS_CONTEXT_METHOD": "full", "ATLAS_SWITCHES_ON": "PlanElement",
			"ATLAS_EVIDENCE_CHAIN": "on", "ATLAS_V3_URL": "http://127.0.0.1:1", "ATLAS_V3_MODEL_CALLS": "40",
			"ATLAS_V3_REPAIRS": "2", "ATLAS_V3_STAGES_OFF": "pr_cot",
		}, 1},
		{"wrong values", map[string]string{
			"ATLAS_CONTEXT_METHOD": "wrong", "ATLAS_SWITCHES_ON": "Wrong",
			"ATLAS_EVIDENCE_CHAIN": "wrong", "ATLAS_V3_URL": "not an address", "ATLAS_V3_MODEL_CALLS": "many",
			"ATLAS_V3_REPAIRS": "-1", "ATLAS_V3_STAGES_OFF": "wrong",
		}, 1},
		{"empty values", map[string]string{
			"ATLAS_CONTEXT_METHOD": "", "ATLAS_SWITCHES_ON": "",
			"ATLAS_EVIDENCE_CHAIN": "", "ATLAS_V3_URL": "", "ATLAS_V3_MODEL_CALLS": "",
			"ATLAS_V3_REPAIRS": "", "ATLAS_V3_STAGES_OFF": "",
		}, 0},
	} {
		t.Run(test.name, func(t *testing.T) {
			for name, value := range test.values {
				t.Setenv(name, value)
			}

			endpoint := startEndpoint(t, engine.URL)

			for name := range test.values {
				warning := "WARN this setting has no effect setting=" + name
				if n := strings.Count(endpoint.output(), warning); n != test.wantWarnings {
					t.Errorf("%d warnings for %s, want %d. The output:\n%s", n, name, test.wantWarnings, endpoint.output())
				}
			}
		})
	}
}

// A removed setting must not move a switch that stays, so this test gives the position of each one.
func TestTheSwitchPositionsOfTheProduct(t *testing.T) {
	t.Setenv("ATLAS_EVIDENCE_CHAIN", "on")
	t.Setenv("ATLAS_SWITCHES_ON", "SaveEngineRequests")
	product := reflect.ValueOf(productHandler("", "", "", 1))
	got := map[string]bool{}
	for _, field := range reflect.VisibleFields(product.Type()) {
		if field.Type.Kind() == reflect.Bool {
			got[field.Name] = product.FieldByIndex(field.Index).Bool()
		}
	}

	want := map[string]bool{
		"FormChecks": true, "AgentSlot": true, "SessionSlots": true, "Masking": true,
		"ReturnCutReasoning": true, "SavedStart": true, "SaveEngineRequests": false,
	}
	if !maps.Equal(got, want) {
		t.Errorf("switches of the product: got %v, want %v", got, want)
	}
}
