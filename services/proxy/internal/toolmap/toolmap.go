// Package toolmap recognizes a client and gives the class of each client tool.
// No code needs the name of a client or a tool: the names are in the client profiles (ADR 0021).
package toolmap

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"path"
	"slices"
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

// Tool is the profile data of one tool.
type Tool struct {
	Class Class `json:"class"`
	// Arguments holds the properties that the client must declare for the tool. ATLAS reads them.
	Arguments []string `json:"arguments"`
	// KeepsFiles marks a tool of the class other that changes no file.
	KeepsFiles bool `json:"keeps_files"`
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

// Client is the profile data of one client version.
type Client struct {
	Tools     Map
	userAgent string // the path.Match pattern of its User-Agent header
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
		client, err := decodeClient(data)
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
func decodeClient(data []byte) (Client, error) {
	// The other members of a profile are for `atlas connect`.
	var profile struct {
		UserAgent string                     `json:"user_agent"`
		Tools     map[string]json.RawMessage `json:"tools"`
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
	client := Client{Tools: Map{}, userAgent: profile.UserAgent}
	for name, raw := range profile.Tools {
		tool, err := decodeTool(raw)
		if err != nil {
			return Client{}, fmt.Errorf("tool %s: %w", name, err)
		}
		client.Tools[name] = tool
	}
	return client, nil
}

// decodeTool refuses a class or a member that it does not know, because each one is an error in the profile.
func decodeTool(raw json.RawMessage) (Tool, error) {
	decoder := json.NewDecoder(bytes.NewReader(raw))
	decoder.DisallowUnknownFields()
	var tool Tool
	if err := decoder.Decode(&tool); err != nil {
		return Tool{}, err
	}
	if !slices.Contains(classes, tool.Class) {
		return Tool{}, fmt.Errorf("unknown class %q", tool.Class)
	}
	return tool, nil
}
