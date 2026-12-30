package transcript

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
