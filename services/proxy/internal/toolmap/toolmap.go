// Package toolmap recognizes a client and gives the class of each client tool.
// It also gives the session header and the texts that the client writes itself.
// No code needs the name of a client or a tool: the names are in the client profiles (ADR 0021).
package toolmap

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"path"
	"regexp"
	"slices"

	"github.com/itigges22/atlas-proxy/internal/session"
)

// Class tells what a tool does for the client.
type Class string

const (
	Read   Class = "read"   // shows a file
	Search Class = "search" // finds files or text
	Write  Class = "write"  // writes a complete file
	Edit   Class = "edit"   // changes a part of a file
	Shell  Class = "shell"  // runs a command
	Other  Class = "other"  // each other tool, also a tool that the profile does not name
)

var classes = []Class{Read, Search, Write, Edit, Shell, Other}

// ChangesFile tells if a tool of the class changes the file that its call names.
func (c Class) ChangesFile() bool {
	return c == Write || c == Edit
}

// Role tells what an argument of a call means, whatever name the client gives it.
type Role string

const (
	Path       Role = "path"
	Content    Role = "content"  // the complete text of a write
	OldText    Role = "old_text" // the text that an edit replaces
	NewText    Role = "new_text"
	ReplaceAll Role = "replace_all"
	Offset     Role = "offset"
	Limit      Role = "limit"
	Command    Role = "command"
)

var roles = []Role{Path, Content, OldText, NewText, ReplaceAll, Offset, Limit, Command}

// CallArguments holds the arguments of one call by their roles.
type CallArguments struct {
	Path       string  `json:"path"`
	Content    *string `json:"content"`
	OldText    *string `json:"old_text"`
	NewText    *string `json:"new_text"`
	ReplaceAll bool    `json:"replace_all"`
	Offset     any     `json:"offset"`
	Limit      any     `json:"limit"`
	Command    string  `json:"command"`
}

// CompleteRead is the form of a result that shows a complete file. With no line limit, no result has this form.
type CompleteRead struct {
	FirstRow  string `json:"first_row"`  // <path> is the path of the call, <lines> is the number of rows below
	Row       string `json:"row"`        // the start of each row below: <number> is the line number
	CutLine   string `json:"cut_line"`   // the end of a line that the client cut
	LineLimit int    `json:"line_limit"` // the most lines that the client shows in one read
}

// Tool is the profile data of one tool.
type Tool struct {
	Class Class `json:"class"`
	// Arguments gives the client name of each argument that ATLAS reads. The client must declare each of them.
	Arguments map[Role]string `json:"arguments"`
	// Results holds the known forms of a successful result. Each tool that reads or changes a file has one or more.
	Results      []*regexp.Regexp `json:"results"`
	CompleteRead CompleteRead     `json:"complete_read"`
	// KeepsFiles marks a tool of the class other that changes no file.
	KeepsFiles bool `json:"keeps_files"`
	// ShortTexts maps an exact description text of the client to its short text for the model.
	// It holds the text of the tool and the texts of its parameters.
	ShortTexts map[string]string `json:"short_texts"`
}

// Map holds the tools of one client by their names.
type Map map[string]Tool

// Class gives the class of a tool. A tool that the profile does not name has the class other.
func (m Map) Class(name string) Class {
	if tool, ok := m[name]; ok {
		return tool.Class
	}
	return Other
}

// KeepsFiles tells if a call of the tool changes no file, whatever its arguments are.
func (m Map) KeepsFiles(name string) bool {
	tool := m[name]
	return tool.Class == Read || tool.Class == Search || tool.KeepsFiles
}

// CallArguments reads the arguments of a call to the tool. An argument of a wrong type is an error and is left out.
func (m Map) CallArguments(name, text string) (CallArguments, error) {
	var byName map[string]json.RawMessage
	if err := json.Unmarshal([]byte(text), &byName); err != nil {
		return CallArguments{}, err
	}
	byRole := map[Role]json.RawMessage{}
	for role, clientName := range m[name].Arguments {
		if value, ok := byName[clientName]; ok {
			byRole[role] = value
		}
	}
	encoded, err := json.Marshal(byRole)
	if err != nil {
		return CallArguments{}, err
	}
	var args CallArguments
	err = json.Unmarshal(encoded, &args)
	return args, err
}

// KnownResult tells if the text of a successful result has one of the forms that the profile gives for the tool.
func (m Map) KnownResult(name, text string) bool {
	return slices.ContainsFunc(m[name].Results, func(form *regexp.Regexp) bool { return form.MatchString(text) })
}

// Client is the profile data of one client version.
type Client struct {
	Tools         Map
	SessionHeader string                  // the header that has one value for each session, also after a compaction
	TitlePrompt   string                  // the complete system message of a title request
	Compaction    session.CompactionRules // the texts that the client writes when it compacts a session
	MaskKeptSteps int                     // the newest steps that tuned masking keeps in full, or 0 for no tuned masking
	userAgent     string                  // the path.Match pattern of its User-Agent header
}

// Sent tells if a request with this User-Agent header comes from the client version of the profile.
func (c Client) Sent(userAgent string) bool {
	matched, _ := path.Match(c.userAgent, userAgent) // Load refuses a pattern with an error.
	return matched
}

// Load reads each client profile in files. It skips a profile that has no tools.
func Load(files fs.FS) ([]Client, error) {
	names, err := fs.Glob(files, "*.json")
	if err != nil {
		return nil, err
	}
	var loaded []Client
	for _, name := range names {
		data, err := fs.ReadFile(files, name)
		if err != nil {
			return nil, err
		}
		client, err := decodeClient(files, data)
		if err != nil {
			return nil, fmt.Errorf("client profile %s: %w", name, err)
		}
		if len(client.Tools) > 0 {
			loaded = append(loaded, client)
		}
	}
	return loaded, nil
}

// decodeClient refuses a profile that has tools and no correct user_agent, because it recognizes no client.
// The session header, the title prompt, the compaction texts and the kept steps are optional.
func decodeClient(files fs.FS, data []byte) (Client, error) {
	// The other members of a profile are for `atlas connect`.
	var profile struct {
		UserAgent       string                     `json:"user_agent"`
		SessionHeader   string                     `json:"session_header"`
		TitlePromptFile string                     `json:"title_prompt_file"`
		Compaction      json.RawMessage            `json:"compaction"`
		MaskKeptSteps   int                        `json:"mask_kept_steps"`
		Tools           map[string]json.RawMessage `json:"tools"`
	}
	if err := json.Unmarshal(data, &profile); err != nil {
		return Client{}, err
	}
	if len(profile.Tools) == 0 {
		return Client{}, nil
	}
	if profile.UserAgent == "" {
		return Client{}, errors.New("tools and no user_agent")
	}
	if _, err := path.Match(profile.UserAgent, ""); err != nil {
		return Client{}, fmt.Errorf("user_agent %q: %w", profile.UserAgent, err)
	}
	client := Client{Tools: Map{}, SessionHeader: profile.SessionHeader, MaskKeptSteps: profile.MaskKeptSteps, userAgent: profile.UserAgent}
	if profile.TitlePromptFile != "" {
		prompt, err := fs.ReadFile(files, profile.TitlePromptFile)
		if err != nil {
			return Client{}, fmt.Errorf("title_prompt_file: %w", err)
		}
		client.TitlePrompt = string(prompt)
	}
	if profile.Compaction != nil {
		if err := decodeStrict(profile.Compaction, &client.Compaction); err != nil {
			return Client{}, fmt.Errorf("compaction: %w", err)
		}
	}
	for name, raw := range profile.Tools {
		tool, err := decodeTool(raw)
		if err != nil {
			return Client{}, fmt.Errorf("tool %s: %w", name, err)
		}
		client.Tools[name] = tool
	}
	return client, nil
}

// decodeStrict refuses a member that target does not have.
func decodeStrict(raw json.RawMessage, target any) error {
	decoder := json.NewDecoder(bytes.NewReader(raw))
	decoder.DisallowUnknownFields()
	return decoder.Decode(target)
}

// decodeTool refuses a class, a role or a member that it does not know, because each one is an error in the profile.
func decodeTool(raw json.RawMessage) (Tool, error) {
	var tool Tool
	if err := decodeStrict(raw, &tool); err != nil {
		return Tool{}, err
	}
	if !slices.Contains(classes, tool.Class) {
		return Tool{}, fmt.Errorf("unknown class %q", tool.Class)
	}
	for role := range tool.Arguments {
		if !slices.Contains(roles, role) {
			return Tool{}, fmt.Errorf("unknown argument role %q", role)
		}
	}
	if (tool.Class == Read || tool.Class.ChangesFile()) && len(tool.Results) == 0 {
		return Tool{}, fmt.Errorf("class %s and no results", tool.Class)
	}
	for client, short := range tool.ShortTexts {
		if client == "" || short == "" {
			return Tool{}, fmt.Errorf("short_texts: %q has the short text %q, and both must have text", client, short)
		}
		// The endpoint replaces the texts one after the other, so it could replace such a short text again.
		if _, isClientText := tool.ShortTexts[short]; isClientText {
			return Tool{}, fmt.Errorf("short_texts: the short text %q is also a client text", short)
		}
	}
	return tool, nil
}
