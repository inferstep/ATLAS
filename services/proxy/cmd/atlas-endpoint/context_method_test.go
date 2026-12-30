package main

import (
	"reflect"
	"strings"
	"testing"
)

// The code behind the two settings is gone. An old configuration still starts the endpoint, and nothing else changes.
func TestTheOldContextSettingsGiveOnlyAWarning(t *testing.T) {
	engine, _ := newFakeEngine(t)
	for _, values := range [][2]string{{"full", "PlanElement"}, {"wrong", "Wrong"}, {"", ""}} {
		t.Setenv("ATLAS_CONTEXT_METHOD", values[0])
		t.Setenv("ATLAS_SWITCHES_ON", values[1])

		endpoint := startEndpoint(t, engine.URL)
		got, want := productHandler("", "", "", 1), productHandler("", "", "", 1)
		err := applyResearchSettings(&got)

		wantWarnings := 1
		if values[0] == "" {
			wantWarnings = 0
		}
		for _, name := range []string{"ATLAS_CONTEXT_METHOD", "ATLAS_SWITCHES_ON"} {
			warning := `WARN this setting has no effect setting=` + name
			if n := strings.Count(endpoint.output(), warning); n != wantWarnings {
				t.Errorf("values %q: %d warnings for %s, want %d. The output:\n%s", values, n, name, wantWarnings, endpoint.output())
			}
		}
		got.ClientKey, want.ClientKey = nil, nil // Functions are never equal.
		if err != nil || !reflect.DeepEqual(got, want) {
			t.Errorf("values %q: got %+v, error %v; want the product %+v", values, got, err, want)
		}
	}
}
