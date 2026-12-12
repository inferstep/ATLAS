package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"sync/atomic"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/wire"
)

func TestCandidateSettings(t *testing.T) {
	const names = "ATLAS_CANDIDATES ATLAS_V3_URL ATLAS_V3_MODEL_CALLS ATLAS_V3_CANDIDATES ATLAS_V3_REPAIRS"
	for name, tc := range map[string]struct {
		settings map[string]string
		want     candidates
		refused  bool
	}{
		"no setting: off": {},
		"off, and the other settings are not read": {
			settings: map[string]string{"ATLAS_CANDIDATES": "false", "ATLAS_V3_URL": "not an address", "ATLAS_V3_CANDIDATES": "0"}},
		"on, with the start values of the service": {
			settings: map[string]string{"ATLAS_CANDIDATES": "true"},
			want:     candidates{on: true, url: "http://localhost:8070", limits: wire.V3Limits{ModelCalls: 40, Candidates: 6, Repairs: 2}}},
		"on, with the smallest counts": {
			settings: map[string]string{"ATLAS_CANDIDATES": "true", "ATLAS_V3_URL": "http://v3.test:9000/",
				"ATLAS_V3_MODEL_CALLS": "0", "ATLAS_V3_CANDIDATES": "1", "ATLAS_V3_REPAIRS": "0"},
			want: candidates{on: true, url: "http://v3.test:9000", limits: wire.V3Limits{ModelCalls: 0, Candidates: 1, Repairs: 0}}},
		"a switch that is not true or false": {settings: map[string]string{"ATLAS_CANDIDATES": "maybe"}, refused: true},
		"an address with no scheme":          {settings: map[string]string{"ATLAS_CANDIDATES": "true", "ATLAS_V3_URL": "localhost:8070"}, refused: true},
		"model calls below zero":             {settings: map[string]string{"ATLAS_CANDIDATES": "true", "ATLAS_V3_MODEL_CALLS": "-1"}, refused: true},
		"model calls not whole":              {settings: map[string]string{"ATLAS_CANDIDATES": "true", "ATLAS_V3_MODEL_CALLS": "1.5"}, refused: true},
		"no candidate":                       {settings: map[string]string{"ATLAS_CANDIDATES": "true", "ATLAS_V3_CANDIDATES": "0"}, refused: true},
		"repairs not a number":               {settings: map[string]string{"ATLAS_CANDIDATES": "true", "ATLAS_V3_REPAIRS": "two"}, refused: true},
	} {
		t.Run(name, func(t *testing.T) {
			for _, setting := range strings.Fields(names) {
				t.Setenv(setting, tc.settings[setting])
			}

			got, err := candidateSettings()

			if (err != nil) != tc.refused || got != tc.want {
				t.Errorf("got %+v, error %v; want %+v, refused %v", got, err, tc.want, tc.refused)
			}
		})
	}
}

// The command starts with the candidates off, also with a V3 address where no service runs and with a count
// that the command refuses when the candidates are on. The V3 service gets no request.
func TestTheEndpointStartsWithTheCandidatesOffAndSendsTheServiceNoRequest(t *testing.T) {
	var serviceRequests atomic.Int32
	service := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) { serviceRequests.Add(1) }))
	defer service.Close()
	stopped := httptest.NewServer(http.NotFoundHandler())
	stopped.Close()
	recording, err := os.ReadFile("../../../../tests/conformance/opencode/2.5.1-read-result.json")
	if err != nil {
		t.Fatal(err)
	}
	for name, settings := range map[string][]string{
		"no switch setting":        {"ATLAS_V3_URL=" + service.URL},
		"the switch is off":        {"ATLAS_CANDIDATES=false", "ATLAS_V3_URL=" + service.URL, "ATLAS_V3_CANDIDATES=0"},
		"off and no service there": {"ATLAS_CANDIDATES=false", "ATLAS_V3_URL=" + stopped.URL},
	} {
		engine, _ := newFakeEngine(t)

		endpoint := startEndpoint(t, engine.URL, settings...)
		status, reply := send(t, http.MethodPost, endpoint.url+"/v1/chat/completions", firstKey, json.RawMessage(recording))

		if status != http.StatusOK || !strings.Contains(reply, "violet") || serviceRequests.Load() != 0 {
			t.Errorf("%s: status %d, %d service requests, reply %s", name, status, serviceRequests.Load(), reply)
		}
	}
}
