package endpoint

import (
	"bytes"
	"encoding/json"
	"reflect"
	"slices"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/gates"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
)

// Compare every repair to the original. A rejected attempt cannot authorize a new operation.
func repairScope(original, next openai.AssistantReply, failed []gates.Failure) *gates.Failure {
	if len(original.ToolCalls) != len(next.ToolCalls) {
		return &gates.Failure{Check: "scope", Reason: "preserve the original number of calls"}
	}
	if len(original.ToolCalls) > 0 && !reflect.DeepEqual(original.Content, next.Content) {
		return &gates.Failure{Check: "scope", Reason: "preserve the original text"}
	}
	bad := make(map[int]gates.Failure, len(failed))
	for _, f := range failed {
		bad[f.Call] = f
	}
	for i, call := range original.ToolCalls {
		other := next.ToolCalls[i]
		if call.Type == other.Type && call.Function.Name == other.Function.Name {
			if call.Function.Arguments == other.Function.Arguments {
				continue
			}
			if failure, ok := bad[i+1]; ok && sameArguments(call.Function, other.Function, failure) {
				continue
			}
		}
		return &gates.Failure{Call: i + 1, Check: "scope", Reason: "preserve the function, its operation and all valid sibling calls"}
	}
	return nil
}

// Without a client-specific tool contract, accept only demonstrable form edits.
// Dropping a trailing message or closing a container supplies no new argument values.
func sameArguments(original, corrected openai.FunctionCall, failure gates.Failure) bool {
	before, after := strings.TrimSpace(original.Arguments), strings.TrimSpace(corrected.Arguments)
	if strings.HasPrefix(before, after) || strings.TrimRight(after, "}]") == strings.TrimRight(before, "}]") {
		return true
	}
	if failure.Check == "json" && onlyEscapesQuotes(before, after) {
		return true
	}
	old, kept := argumentFields(before), argumentFields(after)
	if old == nil || kept == nil {
		return false
	}
	switch failure.Check {
	case "additionalProperties":
		if len(old) != len(kept)+1 {
			return false
		}
	case "type":
		if len(old) != len(kept) {
			return false
		}
	case applyCheck:
		return sameOutside(original.Name, old, kept, toolmap.OldText, toolmap.NewText)
	case syntaxCheck:
		return sameOutside(original.Name, old, kept, toolmap.Content)
	default:
		return false
	}
	return retainedValues(old, kept, failure)
}

// A repair of an edit or of a written file can change only the arguments with the given roles. No argument can come or go.
func sameOutside(tool string, old, kept map[string]json.RawMessage, roles ...toolmap.Role) bool {
	var changeable []string
	for _, role := range roles {
		changeable = append(changeable, profiles.Tools[tool].Arguments[role])
	}
	for name, value := range old {
		other, ok := kept[name]
		if !ok || (!slices.Contains(changeable, name) && !bytes.Equal(value, other)) {
			return false
		}
	}
	return len(old) == len(kept)
}

// A scalar can lose its quotes at the failed field. Keep every other value, including nested arguments, intact.
func retainedValues(old, kept map[string]json.RawMessage, failure gates.Failure) bool {
	for key, value := range kept {
		if bytes.Equal(old[key], value) {
			continue
		}
		pointer := "/" + strings.ReplaceAll(strings.ReplaceAll(key, "~", "~0"), "/", "~1")
		if failure.Check != "type" || pointer != failure.Path || !unquotedScalar(old[key], value) {
			return false
		}
	}
	return true
}

func unquotedScalar(before, after json.RawMessage) bool {
	if len(after) == 0 || !strings.ContainsRune("-0123456789tf", rune(after[0])) {
		return false
	}
	var value string
	return json.Unmarshal(before, &value) == nil && value == string(after)
}

// Only insert escapes inside a value. Escaping a quote next to JSON punctuation can merge fields or array elements.
func onlyEscapesQuotes(before, after string) bool {
	for i := 0; i < len(before); i++ {
		if len(after) > 0 && before[i] == after[0] {
			after = after[1:]
			continue
		}
		if before[i] != '"' || !strings.HasPrefix(after, `\"`) {
			return false
		}
		left := strings.TrimRight(before[:i], " \t\r\n")
		right := strings.TrimLeft(before[i+1:], " \t\r\n")
		if len(left) == 0 || len(right) == 0 || strings.ContainsAny(left[len(left)-1:]+right[:1], `{}[],:"`) {
			return false
		}
		after = after[2:]
	}
	return len(after) == 0
}

// Read each key once. Decoding straight into a map would hide a duplicate key in a correction.
func argumentFields(s string) map[string]json.RawMessage {
	reader := json.NewDecoder(strings.NewReader(s))
	if start, _ := reader.Token(); start != json.Delim('{') {
		return nil
	}
	fields := make(map[string]json.RawMessage)
	for reader.More() {
		token, err := reader.Token()
		key, ok := token.(string)
		if err != nil || !ok || fields[key] != nil {
			return nil
		}
		var value json.RawMessage
		if reader.Decode(&value) != nil {
			return nil
		}
		fields[key] = value
	}
	if end, _ := reader.Token(); end != json.Delim('}') {
		return nil
	}
	return fields
}
