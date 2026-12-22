package toolmap

import (
	"encoding/json"
	"io/fs"
	"strings"
	"testing"
	"testing/fstest"

	"github.com/itigges22/atlas-proxy/profiles/clients"
)

func TestLoadGivesTheClassOfEachTool(t *testing.T) {
	files := fstest.MapFS{"client.json": {Data: []byte(`{"name": "Client", "user_agent": "client/*", "tools": {
		"save":  {"class": "write", "arguments": ["path"]},
		"find":  {"class": "search"},
		"guide": {"class": "other", "keeps_files": true},
		"fetch": {"class": "other"}}}`)}}

	loaded, err := Load(files)

	if err != nil || len(loaded) != 1 {
		t.Fatalf("got %d clients and error %v, want one client", len(loaded), err)
	}
	for _, want := range []struct {
		tool       string
		class      Class
		keepsFiles bool
	}{
		{"save", Write, false},
		{"find", Search, true},
		{"guide", Other, true},
		{"fetch", Other, false},
		{"not in the profile", Other, false},
	} {
		if got := loaded[0].Tools.Class(want.tool); got != want.class {
			t.Errorf("class of %q: got %q, want %q", want.tool, got, want.class)
		}
		if got := loaded[0].Tools.KeepsFiles(want.tool); got != want.keepsFiles {
			t.Errorf("%q keeps files: got %v, want %v", want.tool, got, want.keepsFiles)
		}
	}
}

func TestLoadRefusesAnErrorInAProfile(t *testing.T) {
	for _, test := range []struct{ name, profile, want string }{
		{"unknown class", `{"user_agent": "client/*", "tools": {"save": {"class": "writer"}}}`, `tool save: unknown class "writer"`},
		{"no class", `{"user_agent": "client/*", "tools": {"save": {}}}`, `tool save: unknown class ""`},
		{"unknown member", `{"user_agent": "client/*", "tools": {"save": {"class": "write", "argument": ["path"]}}}`, `unknown field "argument"`},
		{"no user agent", `{"tools": {"save": {"class": "write"}}}`, `client.json: tools and no user_agent`},
		{"user agent with a syntax error", `{"user_agent": "client/[", "tools": {"save": {"class": "write"}}}`, `user_agent "client/[": syntax error in pattern`},
	} {
		_, err := Load(fstest.MapFS{"client.json": {Data: []byte(test.profile)}})

		if err == nil || !strings.Contains(err.Error(), test.want) {
			t.Errorf("%s: got error %v, want %q", test.name, err, test.want)
		}
	}
}

func TestLoadSkipsAProfileWithoutTools(t *testing.T) {
	loaded, err := Load(fstest.MapFS{"client.json": {Data: []byte(`{"name": "Client", "connect": {}}`)}})

	if err != nil || len(loaded) != 0 {
		t.Errorf("got clients %v and error %v, want none", loaded, err)
	}
}

func TestOneShippedProfileHasToolsAndRecognizesItsVersion(t *testing.T) {
	loaded, err := Load(clients.Files)

	if err != nil || len(loaded) != 1 {
		t.Fatalf("got %d clients and error %v, want one client", len(loaded), err)
	}
	for userAgent, want := range map[string]bool{
		"opencode/latest/2.2.7/cli":  true,
		"opencode/dev/2.2.7/desktop": true,
		"opencode/latest/2.5.1/cli":  false,
		"opencode/latest/2.2.70/cli": false,
		"Go-http-client/1.1":         false,
		"":                           false,
	} {
		if got := loaded[0].Sent(userAgent); got != want {
			t.Errorf("User-Agent %q: got %v, want %v", userAgent, got, want)
		}
	}
}

// A new version of the client changes both members of the profile.
func TestTheShippedUserAgentHasTheVersionOfTheProfile(t *testing.T) {
	data, err := fs.ReadFile(clients.Files, "opencode.json")
	if err != nil {
		t.Fatal(err)
	}
	var profile struct {
		Version   string `json:"version"`
		UserAgent string `json:"user_agent"`
	}
	if err := json.Unmarshal(data, &profile); err != nil {
		t.Fatal(err)
	}
	if profile.Version == "" || !strings.Contains(profile.UserAgent, "/"+profile.Version+"/") {
		t.Errorf("user_agent %q does not have the version %q", profile.UserAgent, profile.Version)
	}
}
