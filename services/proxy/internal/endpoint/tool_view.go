package endpoint

import (
	"bytes"
	"encoding/json"
	"time"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
)

// toolView holds the tool definitions of one request with the short texts of the client profile.
type toolView struct {
	tools   []json.RawMessage
	texts   int // Client texts that the view replaced.
	drifted int // Tools of the profile with none of their client texts.
}

// newToolView replaces each known client text of a tool in the raw definition of that tool. It does not decode and
// encode the schema, because the parameters would lose their order. An unknown text stays as the client sent it.
func newToolView(definitions []json.RawMessage, profile toolmap.Map) *toolView {
	view := &toolView{}
	for _, definition := range definitions {
		var tool struct {
			Function struct {
				Name string `json:"name"`
			} `json:"function"`
		}
		_ = json.Unmarshal(definition, &tool) // The engine refuses a wrong definition. It has no name here and stays unchanged.
		shortTexts := profile[tool.Function.Name].ShortTexts
		found := 0
		for client, short := range shortTexts {
			if quoted := encodeJSON(client); bytes.Contains(definition, quoted) {
				definition = bytes.ReplaceAll(definition, quoted, encodeJSON(short))
				found++
			}
		}
		view.tools = append(view.tools, definition)
		view.texts += found
		if len(shortTexts) > 0 && found == 0 {
			view.drifted++
		}
	}
	return view
}

// withShortTools gives body the short tool view. It makes and reports the view one time for each request,
// so a private repair call has the same tool definitions as the first call.
// It reads the definitions from the request of the client, because an earlier step can change the JSON spelling in body.
func (h ChatCompletions) withShortTools(id string, request *chatFields, body []byte) []byte {
	if !h.ShortToolView || len(request.Tools) == 0 {
		return body
	}
	if request.toolView == nil {
		view := newToolView(request.Tools, profiles.Tools)
		h.reportToolView(id, view) // Before the view is in the request: CodeQL reads each field of a decoded request as user input.
		request.toolView = view
	}
	var fields map[string]json.RawMessage
	if request.toolView.texts == 0 || json.Unmarshal(body, &fields) != nil {
		return body
	}
	fields["tools"] = encodeJSON(request.toolView.tools)
	return encodeJSON(fields)
}

// reportToolView logs only counts and the outcome: no tool name and no description text.
func (h ChatCompletions) reportToolView(id string, view *toolView) {
	outcome := "short"
	if view.texts == 0 {
		outcome = "unchanged"
	}
	h.Logger.Info("chat request", "request_id", id, "stage", "tool_view", "outcome", outcome,
		"tools", len(view.tools), "short_texts", view.texts, "drifted_tools", view.drifted)
	if view.drifted > 0 {
		h.Logger.Warn("profile_drift", "request_id", id)
		h.emitStage(id, "profile", time.Now(), "profile_drift")
	}
}
