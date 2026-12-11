package transcript

import (
	"encoding/json"
	"maps"
	"math/big"
	"slices"
	"strings"
)

// CallForResult finds the unique preceding call with the result's identifier in its task.
func (h Transcript) CallForResult(result Fact) (Fact, bool) {
	if result.Kind != ToolResult || result.ID == "" {
		return Fact{}, false
	}
	var match Fact
	for _, fact := range h.Facts {
		if fact.Message >= result.Message {
			break
		}
		if fact.Task == result.Task && fact.Kind == ToolCall && fact.ID == result.ID {
			if match.Kind == ToolCall {
				return Fact{}, false
			}
			match = fact
		}
	}
	return match, match.Kind == ToolCall
}

// SameToolRequest compares the requested operation independently of the call identifier.
func (f Fact) SameToolRequest(other Fact) bool {
	if f.Kind != ToolCall || other.Kind != ToolCall || f.Name == "" || f.Name != other.Name {
		return false
	}
	a := argumentObject(f.Arguments)
	b := argumentObject(other.Arguments)
	return a != nil && b != nil && maps.EqualFunc(a, b, equalValue)
}

func argumentObject(arguments string) map[string]any {
	if !json.Valid([]byte(arguments)) {
		return nil
	}
	var object map[string]any
	decoder := json.NewDecoder(strings.NewReader(arguments))
	decoder.UseNumber()
	if decoder.Decode(&object) != nil {
		return nil
	}
	return object
}

func equalValue(left, right any) bool {
	switch a := left.(type) {
	case map[string]any:
		b, ok := right.(map[string]any)
		return ok && maps.EqualFunc(a, b, equalValue)
	case []any:
		b, ok := right.([]any)
		return ok && slices.EqualFunc(a, b, equalValue)
	case json.Number:
		b, ok := right.(json.Number)
		return ok && (a == b || decimalKey(a) == decimalKey(b))
	default:
		return left == right
	}
}

// decimalKey represents a decimal value exactly without expanding its exponent or rounding to float64.
func decimalKey(number json.Number) string {
	mantissa, power, _ := strings.Cut(strings.ToLower(number.String()), "e")
	whole, fraction, _ := strings.Cut(mantissa, ".")
	whole, negative := strings.CutPrefix(whole, "-")
	digits := strings.TrimLeft(whole+fraction, "0")
	if digits == "" {
		return "0"
	}
	significant := strings.TrimRight(digits, "0")
	var exponent big.Int
	if power != "" {
		exponent.SetString(power, 10) // The JSON decoder validated the exponent.
	}
	exponent.Add(&exponent, big.NewInt(int64(len(digits)-len(significant)-len(fraction))))
	if negative {
		significant = "-" + significant
	}
	return significant + "e" + exponent.String()
}
