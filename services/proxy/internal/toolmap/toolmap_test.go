package toolmap

import (
	"strings"
	"testing"
	"testing/fstest"

	"github.com/itigges22/atlas-proxy/profiles/clients"
)

func TestLoadGivesTheClassOfEachTool(t *testing.T) {
	files := fstest.MapFS{"client.json": {Data: []byte(`{"name": "Client", "tools": {
		"save":  {"class": "write", "arguments": ["path"]},
		"find":  {"class": "search"},
		"guide": {"class": "other", "keeps_files": true},
		"fetch": {"class": "other"}}}`)}}

	maps, err := Load(files)

	if err != nil || len(maps) != 1 {
		t.Fatalf("got %d maps and error %v, want one map", len(maps), err)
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
		if got := maps[0].Class(want.tool); got != want.class {
			t.Errorf("class of %q: got %q, want %q", want.tool, got, want.class)
		}
		if got := maps[0].KeepsFiles(want.tool); got != want.keepsFiles {
			t.Errorf("%q keeps files: got %v, want %v", want.tool, got, want.keepsFiles)
		}
	}
}

func TestLoadRefusesAnErrorInAProfile(t *testing.T) {
	for _, test := range []struct{ name, profile, want string }{
		{"unknown class", `{"tools": {"save": {"class": "writer"}}}`, `tool save: unknown class "writer"`},
		{"no class", `{"tools": {"save": {}}}`, `tool save: unknown class ""`},
		{"unknown member", `{"tools": {"save": {"class": "write", "argument": ["path"]}}}`, `unknown field "argument"`},
	} {
		_, err := Load(fstest.MapFS{"client.json": {Data: []byte(test.profile)}})

		if err == nil || !strings.Contains(err.Error(), test.want) {
			t.Errorf("%s: got error %v, want %q", test.name, err, test.want)
		}
	}
}

func TestLoadSkipsAProfileWithoutTools(t *testing.T) {
	maps, err := Load(fstest.MapFS{"client.json": {Data: []byte(`{"name": "Client", "connect": {}}`)}})

	if err != nil || len(maps) != 0 {
		t.Errorf("got maps %v and error %v, want none", maps, err)
	}
}

func TestOneShippedProfileHasTools(t *testing.T) {
	maps, err := Load(clients.Files)

	if err != nil || len(maps) != 1 {
		t.Fatalf("got %d maps and error %v, want one map", len(maps), err)
	}
}
