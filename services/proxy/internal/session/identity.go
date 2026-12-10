// Package session stores the history of conversations at the endpoint.
package session

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"net/http"
	"strings"
	"unicode"

	"github.com/itigges22/atlas-proxy/internal/openai"
)

// Key contains a digest. No header value can become a file name.
type Key [sha256.Size]byte

func (key Key) String() string { return hex.EncodeToString(key[:]) }

// Identify reads only the header named by the client profile.
func Identify(headerName string, headers http.Header, messages []openai.Message) Key {
	if value := headers.Get(headerName); headerName != "" && value != "" {
		return digest([]string{"header", strings.ToLower(headerName), value})
	}
	parts := []string{"fingerprint"}
	for _, message := range messages {
		switch message.Role {
		case "system":
			parts = append(parts, contentHash(message))
		case "user":
			return digest(append(parts, contentHash(message)))
		}
	}
	return digest(parts)
}

func contentHash(message openai.Message) string {
	form, content := contentIdentity(message.Content)
	parts := []string{message.Role, form, content}
	for _, call := range message.ToolCalls {
		parts = append(parts, call.Function.Name, openai.CanonicalJSON(call.Function.Arguments))
	}
	return digest(parts).String()
}

func contentIdentity(raw json.RawMessage) (form, content string) {
	var plain string
	if len(raw) == 0 || json.Unmarshal(raw, &plain) == nil {
		return "text", strings.TrimRightFunc(plain, unicode.IsSpace)
	}
	var parts []map[string]json.RawMessage
	if err := json.Unmarshal(raw, &parts); err != nil {
		return "json", openai.CanonicalJSON(string(raw))
	}
	var joined strings.Builder
	allText := true
	for _, part := range parts {
		delete(part, "cache_control")
		var fragment string
		if string(part["type"]) != `"text"` || json.Unmarshal(part["text"], &fragment) != nil {
			allText = false
			continue
		}
		joined.WriteString(fragment)
	}
	if allText {
		return "text", strings.TrimRightFunc(joined.String(), unicode.IsSpace)
	}
	encoded, _ := json.Marshal(parts) // Each part came from this JSON array.
	return "json", openai.CanonicalJSON(string(encoded))
}

func digest(parts []string) Key {
	encoded, _ := json.Marshal(parts) // A slice of strings always marshals.
	return sha256.Sum256(encoded)
}
