package toolmap

import (
	"bytes"
	"encoding/json"
	"io/fs"
	"os"
	"reflect"
	"strings"
	"testing"
	"testing/fstest"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/profiles/clients"
)

func TestLoadGivesTheClassOfEachTool(t *testing.T) {
	files := fstest.MapFS{"client.json": {Data: []byte(`{"name": "Client", "user_agent": "client/*", "tools": {
		"save":  {"class": "write", "arguments": {"path": "file"}, "results": ["^Saved$"]},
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
		{"unknown argument role", `{"user_agent": "client/*", "tools": {"save": {"class": "write", "arguments": {"folder": "dir"}, "results": ["^Saved$"]}}}`,
			`tool save: unknown argument role "folder"`},
		{"result form with a syntax error", `{"user_agent": "client/*", "tools": {"save": {"class": "write", "results": ["("]}}}`,
			"tool save: error parsing regexp"},
		{"read with no result form", `{"user_agent": "client/*", "tools": {"open": {"class": "read"}}}`, "tool open: class read and no results"},
		{"write with no result form", `{"user_agent": "client/*", "tools": {"save": {"class": "write"}}}`, "tool save: class write and no results"},
		{"edit with no result form", `{"user_agent": "client/*", "tools": {"patch": {"class": "edit"}}}`, "tool patch: class edit and no results"},
		{"unknown member", `{"user_agent": "client/*", "tools": {"save": {"class": "write", "argument": ["path"]}}}`, `unknown field "argument"`},
		{"no user agent", `{"tools": {"save": {"class": "write"}}}`, `client.json: tools and no user_agent`},
		{"user agent with a syntax error", `{"user_agent": "client/[", "tools": {"save": {"class": "write"}}}`, `user_agent "client/[": syntax error in pattern`},
		{"unknown compaction member", `{"user_agent": "client/*", "compaction": {"summary_prompt": "Sum up"}, "tools": {"find": {"class": "search"}}}`,
			`compaction: json: unknown field "summary_prompt"`},
		{"empty client text", `{"user_agent": "client/*", "tools": {"find": {"class": "search", "short_texts": {"": "Find"}}}}`,
			`tool find: short_texts: "" has the short text "Find", and both must have text`},
		{"empty short text", `{"user_agent": "client/*", "tools": {"find": {"class": "search", "short_texts": {"Find a file": ""}}}}`,
			`tool find: short_texts: "Find a file" has the short text "", and both must have text`},
		{"short text that is also a client text",
			`{"user_agent": "client/*", "tools": {"find": {"class": "search", "short_texts": {"Find a file": "Find", "Find": "Search"}}}}`,
			`tool find: short_texts: the short text "Find" is also a client text`},
		{"no title prompt file", `{"user_agent": "client/*", "title_prompt_file": "title.txt", "tools": {"find": {"class": "search"}}}`,
			"title_prompt_file: open title.txt: file does not exist"},
	} {
		_, err := Load(fstest.MapFS{"client.json": {Data: []byte(test.profile)}})

		if err == nil || !strings.Contains(err.Error(), test.want) {
			t.Errorf("%s: got error %v, want %q", test.name, err, test.want)
		}
	}
}

func TestLoadGivesTheSessionTextsOfAProfile(t *testing.T) {
	loaded, err := Load(fstest.MapFS{
		"client.json": {Data: []byte(`{"user_agent": "client/*", "tools": {"find": {"class": "search"}},
			"session_header": "Client-Session", "title_prompt_file": "title.txt", "mask_kept_steps": 4,
			"compaction": {"summary_prompts": ["Sum up"], "checkpoint": "<start>", "summary_start": "<sum>", "summary_end": "</sum>",
				"recent_start": "<new>", "recent_end": "</new>", "user_entry": "User: ", "entry_markers": ["User: ", "Tool: "],
				"client_rows": ["Too long"]}}`)},
		"title.txt": {Data: []byte("Name the session.\n")},
	})

	if err != nil || len(loaded) != 1 {
		t.Fatalf("got %d clients and error %v, want one client", len(loaded), err)
	}
	if got := loaded[0].SessionHeader; got != "Client-Session" {
		t.Errorf("session header: got %q", got)
	}
	if got := loaded[0].TitlePrompt; got != "Name the session.\n" {
		t.Errorf("title prompt: got %q", got)
	}
	if got := loaded[0].MaskKeptSteps; got != 4 {
		t.Errorf("kept steps: got %d", got)
	}
	want := session.CompactionRules{
		SummaryPrompts: []string{"Sum up"}, Checkpoint: "<start>", SummaryStart: "<sum>", SummaryEnd: "</sum>",
		RecentStart: "<new>", RecentEnd: "</new>", UserEntry: "User: ", EntryMarkers: []string{"User: ", "Tool: "},
		ClientRows: []string{"Too long"},
	}
	if got := loaded[0].Compaction; !reflect.DeepEqual(got, want) {
		t.Errorf("compaction texts:\n got %q\nwant %q", got, want)
	}
}

func TestTheSessionTextsOfAProfileAreOptional(t *testing.T) {
	loaded, err := Load(fstest.MapFS{"client.json": {Data: []byte(`{"user_agent": "client/*", "tools": {"find": {"class": "search"}}}`)}})

	if err != nil || len(loaded) != 1 {
		t.Fatalf("got %d clients and error %v, want one client", len(loaded), err)
	}
	client := loaded[0]
	if client.SessionHeader != "" || client.TitlePrompt != "" || client.MaskKeptSteps != 0 || !reflect.DeepEqual(client.Compaction, session.CompactionRules{}) {
		t.Errorf("got header %q, title prompt %q, %d kept steps and compaction texts %q, want empty values",
			client.SessionHeader, client.TitlePrompt, client.MaskKeptSteps, client.Compaction)
	}
}

// The source of the texts is docs/reports/4.0/client-compaction.md. The order of the client rows counts:
// the first one is the row after a reply that hit the output limit.
func TestTheShippedProfileHasTheSessionTextsOfTheClient(t *testing.T) {
	loaded, err := Load(clients.Files)
	if err != nil {
		t.Fatal(err)
	}
	if got := loaded[0].SessionHeader; got != "x-opencode-session-id" {
		t.Errorf("session header: got %q", got)
	}
	if got := loaded[0].MaskKeptSteps; got != 5 { // The choice of docs/reports/4.0/k-and-token-budget.md.
		t.Errorf("kept steps: got %d", got)
	}
	want := session.CompactionRules{
		SummaryPrompts: []string{
			"You MUST summarize the conversation",
			"Update the existing checkpoint in the conversation above",
			"The previous response did not fill in the required summary template",
		},
		Checkpoint:   "<conversation-checkpoint>",
		SummaryStart: "<summary>",
		SummaryEnd:   "</summary>",
		RecentStart:  "<recent-context>",
		RecentEnd:    "</recent-context>",
		UserEntry:    "[User]: ",
		EntryMarkers: []string{
			"[User]: ", "[Assistant]: ", "[Assistant tool call]: ", "[Tool result]: ", "[Tool error]: ",
			"[Synthetic context]: ", "[Shell]: ", "[Skill activated: ", "[Attached ",
		},
		ClientRows: []string{
			"Your last response hit the output token limit",
			"The previous response was interrupted",
			"<system-update>",
			"The working directory has been changed to ",
		},
	}
	if got := loaded[0].Compaction; !reflect.DeepEqual(got, want) {
		t.Errorf("compaction texts:\n got %q\nwant %q", got, want)
	}
}

// The accepted texts are the forms that the client writes (its files read.ts, write.ts and edit.ts at version 2.2.7).
func TestTheShippedProfileKnowsTheResultsOfTheClient(t *testing.T) {
	loaded, err := Load(clients.Files)
	if err != nil {
		t.Fatal(err)
	}
	for _, tc := range []struct {
		tool, result string
		want         bool
	}{
		{"read", "Read file a.py, lines 1-2\n1: x\n2: ", true},
		{"read", "Read file a.py, lines 8-9\n8: x\n9: y", true},
		{"read", "Read file a.py, lines 1-2\n1: x\n2: y\n[Output truncated. Continue reading with offset: 3]", true},
		{"read", "Read file a.py, 0 lines", true},
		{"read", "Read file a.py, lines 1-2 (offset 9 is past the end; the file has 2 lines)\n1: x\n2: y", true},
		{"read", "Read directory src, entries 1-2\na.py\nlib/", true},
		{"read", "Read directory src, 0 entries", true},
		{"read", "Image read successfully", true},
		{"read", "Read file a.py, lines 1-2\nx\ny", false},
		{"write", "Wrote file successfully: a.py", true},
		{"write", "Created file successfully: a.py", true},
		{"write", "Saved: a.py", false},
		{"edit", "Edited a.py (1 replacement)", true},
		{"edit", "Edited a.py (2 replacements)", true},
		{"edit", "Saved: a.py", false},
	} {
		if got := loaded[0].Tools.KnownResult(tc.tool, tc.result); got != tc.want {
			t.Errorf("%s result %q: got %v, want %v", tc.tool, tc.result, got, tc.want)
		}
	}
}

// recordedTools gives the raw definitions of both recordings, joined by the name of the tool.
func recordedTools(t *testing.T) map[string]string {
	t.Helper()
	recorded := map[string]string{}
	for _, name := range []string{"2.2.7-live-read-result.json", "2.2.7-smoke.json"} {
		data, err := os.ReadFile("../../../../tests/conformance/opencode/" + name)
		if err != nil {
			t.Fatal(err)
		}
		var request struct{ Tools []json.RawMessage }
		if err := json.Unmarshal(data, &request); err != nil {
			t.Fatal(err)
		}
		for _, definition := range request.Tools {
			var tool openai.Tool
			if err := json.Unmarshal(definition, &tool); err != nil {
				t.Fatal(err)
			}
			recorded[tool.Function.Name] += string(definition)
		}
	}
	return recorded
}

// A client text with an error would never match, and the model would get the long text.
func TestTheShippedClientTextsAreInTheRecordedTools(t *testing.T) {
	loaded, err := Load(clients.Files)
	if err != nil {
		t.Fatal(err)
	}
	recorded := recordedTools(t)
	texts := 0
	for name, tool := range loaded[0].Tools {
		for client := range tool.ShortTexts {
			texts++
			var quoted bytes.Buffer
			encoder := json.NewEncoder(&quoted)
			encoder.SetEscapeHTML(false) // The client sends "<" and ">" as they are.
			if err := encoder.Encode(client); err != nil {
				t.Fatal(err)
			}
			if !strings.Contains(recorded[name], strings.TrimSpace(quoted.String())) {
				t.Errorf("tool %s: no recording has the client text %q", name, client)
			}
		}
	}
	if texts != 45 {
		t.Errorf("the profile has %d short texts, want 45", texts)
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
