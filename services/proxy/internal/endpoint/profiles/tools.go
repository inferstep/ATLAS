package profiles

// CandidateTools lists the client tools that the candidate step reads,
// with the argument names expected in each tool's parameters schema.
var CandidateTools = map[string][]string{
	"write": {"path", "content"},
	"edit":  {"path", "oldString", "newString"},
	"read":  {"path"},
	"shell": {"command"},
}
