package main

import (
	"encoding/json"
	"net/http"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
	"time"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
)

func TestASwitchedOffStoreAnswersAndSavesNothing(t *testing.T) {
	engine, _ := newFakeEngine(t)
	endpoint := startEndpoint(t, engine.URL, "ATLAS_SESSION_STORE=false")
	recording, err := os.ReadFile("../../../../tests/conformance/opencode/2.5.1-read-result.json")
	if err != nil {
		t.Fatal(err)
	}

	status, reply := send(t, http.MethodPost, endpoint.url+"/v1/chat/completions", firstKey, json.RawMessage(recording))
	_, health := send(t, http.MethodGet, endpoint.url+"/health", "", nil)

	if status != http.StatusOK || !strings.Contains(reply, "The color is violet.") || !strings.Contains(reply, "data: [DONE]") {
		t.Errorf("chat with the store off: %d %s", status, reply)
	}
	if health != `{"session_store":"disabled","status":"ok"}`+"\n" {
		t.Errorf("GET /health = %s", health)
	}
	sessions := filepath.Join(filepath.Dir(endpoint.keyFile), ".local", "share", "atlas", "sessions")
	if _, err := os.Stat(sessions); !os.IsNotExist(err) {
		t.Errorf("the sessions folder exists with the store off (error %v)", err)
	}
}

func TestTheRetentionSettingRemovesAnOlderConversationAndKeepsANewerOne(t *testing.T) {
	const day = 24 * time.Hour
	for _, tc := range []struct {
		setting             string
		removedAge, keptAge time.Duration
	}{
		{setting: "1", removedAge: day + time.Hour, keptAge: day - time.Hour},
		{setting: "", removedAge: 14*day + time.Hour, keptAge: 14*day - time.Hour},
	} {
		home := t.TempDir()
		t.Setenv("HOME", home)
		t.Setenv("ATLAS_SESSION_STORE", "")
		t.Setenv("ATLAS_SESSION_RETENTION_DAYS", tc.setting)
		// The name of a conversation folder is a key of 64 hexadecimal digits.
		sessions := filepath.Join(home, ".local", "share", "atlas", "sessions")
		removed, kept := filepath.Join(sessions, strings.Repeat("a", 64)), filepath.Join(sessions, strings.Repeat("b", 64))
		for folder, age := range map[string]time.Duration{removed: tc.removedAge, kept: tc.keptAge} {
			if err := os.MkdirAll(folder, 0o700); err != nil {
				t.Fatal(err)
			}
			lastUse := time.Now().Add(-age)
			if err := os.Chtimes(folder, lastUse, lastUse); err != nil {
				t.Fatal(err)
			}
		}
		handler := productHandler("", "", "", 1)

		if err := setSessionStore(&handler); err != nil {
			t.Fatal(err)
		}

		if _, err := os.Stat(removed); !os.IsNotExist(err) {
			t.Errorf("ATLAS_SESSION_RETENTION_DAYS=%q kept a conversation of age %s (error %v)", tc.setting, tc.removedAge, err)
		}
		if _, err := os.Stat(kept); err != nil {
			t.Errorf("ATLAS_SESSION_RETENTION_DAYS=%q removed a conversation of age %s: %v", tc.setting, tc.keptAge, err)
		}
	}
}

func TestAWrongSessionSettingStopsTheStartAndNamesTheValues(t *testing.T) {
	for _, tc := range []struct{ name, value, want string }{
		{"ATLAS_SESSION_STORE", "maybe", "ATLAS_SESSION_STORE must be true or false"},
		{"ATLAS_SESSION_RETENTION_DAYS", "0", "ATLAS_SESSION_RETENTION_DAYS must be a whole number of days from 1 to 3650"},
		{"ATLAS_SESSION_RETENTION_DAYS", "-1", "ATLAS_SESSION_RETENTION_DAYS must be a whole number of days from 1 to 3650"},
		{"ATLAS_SESSION_RETENTION_DAYS", "1.5", "ATLAS_SESSION_RETENTION_DAYS must be a whole number of days from 1 to 3650"},
		{"ATLAS_SESSION_RETENTION_DAYS", "3651", "ATLAS_SESSION_RETENTION_DAYS must be a whole number of days from 1 to 3650"},
	} {
		t.Run(tc.name+"="+tc.value, func(t *testing.T) {
			t.Setenv(tc.name, tc.value)

			err := run()

			if err == nil || !strings.Contains(err.Error(), tc.want) {
				t.Errorf("the start gives the error %v, want %q", err, tc.want)
			}
		})
	}
}

// Without the rules of the client profile, the store does not recognize the summary that a client makes of a long conversation.
func TestTheProductStoreHasTheSummaryRulesOfTheClientProfile(t *testing.T) {
	t.Setenv("HOME", t.TempDir())
	handler := productHandler("", "", "", 1)

	if err := setSessionStore(&handler); err != nil {
		t.Fatal(err)
	}

	got := handler.Sessions.ClientRows()
	if len(got) == 0 || !reflect.DeepEqual(got, profiles.Compaction.ClientRows) {
		t.Errorf("the store has the client rows %q, want %q", got, profiles.Compaction.ClientRows)
	}
}
