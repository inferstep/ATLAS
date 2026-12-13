package app

import (
	"encoding/json"
	"testing"

	"github.com/itigges22/atlas-tui/internal/proxyclient"
)

// The 4.0 endpoint sends its candidate, gate and repair records to the event
// stream as metric events with record_type and no name or value. The events
// pane printed them as "<nil> = <nil>"; a record now shows its type and its
// fields, and an older metric with name and value keeps its text.
func TestMetricLineShowsRecordFields(t *testing.T) {
	for _, tc := range []struct {
		name    string
		payload string
		want    string
	}{
		{
			name:    "candidate",
			payload: `{"record_type":"candidate","candidate_id":"c1"}`,
			want:    "candidate  candidate_id c1",
		},
		{
			name:    "candidate with score",
			payload: `{"record_type":"candidate","candidate_id":"c2","p":0.93}`,
			want:    "candidate  candidate_id c2  p 0.93",
		},
		{
			name:    "gate",
			payload: `{"record_type":"gate","gate":"form","decision":"repair","candidate_id":"c1"}`,
			want:    "gate  gate form  decision repair  candidate_id c1",
		},
		{
			name:    "repair",
			payload: `{"record_type":"repair","gate":"form","attempt":1,"candidate_id":"c2"}`,
			want:    "repair  gate form  attempt 1  candidate_id c2",
		},
		{
			name:    "checked fact",
			payload: `{"record_type":"checked_fact","check":"lint","passed":false}`,
			want:    "checked_fact  check lint  passed false",
		},
		{
			name:    "older metric with name and value",
			payload: `{"name":"total_tokens","value":12500}`,
			want:    "total_tokens = 12500",
		},
	} {
		t.Run(tc.name, func(t *testing.T) {
			var payload map[string]interface{}
			if err := json.Unmarshal([]byte(tc.payload), &payload); err != nil {
				t.Fatalf("decode %s: %v", tc.payload, err)
			}
			ev := proxyclient.Envelope{Type: proxyclient.EvtMetric, Payload: payload}
			if got := summarizePayload(ev); got != tc.want {
				t.Errorf("summarizePayload(%s) = %q, want %q", tc.payload, got, tc.want)
			}
		})
	}
}
