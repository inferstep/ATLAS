package events

import (
	_ "embed"
	"encoding/json"
)

//go:embed debug_format.schema.json
var formatSchema []byte

// FormatVersion reads the version that the contract requires in each saved turn.
func FormatVersion() int {
	var format struct {
		Defs struct {
			FormatVersion struct{ Const int }
		} `json:"$defs"`
	}
	if err := json.Unmarshal(formatSchema, &format); err != nil || format.Defs.FormatVersion.Const < 1 {
		panic("invalid formatVersion in embedded debug format")
	}
	return format.Defs.FormatVersion.Const
}
