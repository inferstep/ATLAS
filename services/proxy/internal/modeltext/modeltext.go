// Package modeltext holds each text that the endpoint writes for the model.
//
// A change of a text here changes the behavior of the model, also when the code stays the same.
// Replay tests use recorded replies, so they cannot show such a change. .github/CONTRIBUTING.md asks for a smoke run.
//
// Some failure reasons are not here. They come from the JSON Schema library: result.Error.String() in
// internal/gates/schema.go. A new version of that library can change them.
package modeltext

// Masking of old tool results (internal/endpoint/mask.go).
const (
	RemovedResult          = "[result removed: %s, %d lines]"       // The tool and the number of lines.
	RemovedResultOfSubject = "[result removed: %s of %s, %d lines]" // The tool, its file or command, and the number of lines.
	UnnamedTool            = "tool"                                 // The tool in the two lines above when its name is not known.
	ShortenedMark          = " [...]"                               // The end of a shortened name, file or command.
	RemovedLines           = "[%d lines removed by ATLAS]\n"        // The number of lines cut from the middle of a result.
)

// CutReasoningLine introduces the returned reasoning inside an output-limit user row (internal/endpoint/cut_reasoning.go).
// docs/reports/4.0/cut-reasoning-return.md registers this exact line.
const CutReasoningLine = "Reasoning of the cut reply (continue from where it stopped):"

// The private request to repair a failed form (internal/endpoint/form_request.go).
const (
	RepairInstruction = "Correct only the failed form. Preserve the other calls in order. Do not add a call, file or command. The failed reply follows.\n"
	RepairFailure     = "\nCall %d, check %s, field %q: %s." // The fields of gates.Failure.
	OutputLimitAdvice = " The output limit cut the call. Use a smaller step."
)

// The reasons of a repair that changed more than the failed form (internal/endpoint/form_scope.go).
const (
	KeepCallCount = "preserve the original number of calls"
	KeepText      = "preserve the original text"
	KeepOperation = "preserve the function, its operation and all valid sibling calls"
)

// The reasons of a failed form check (internal/gates).
const (
	EmptyReply          = "reply has no visible text or tool call"
	CutCall             = "the output limit interrupted the function call"
	CutArguments        = "the output limit interrupted the arguments"
	UnknownFunction     = "the request did not offer this function"
	ArgumentsNotObject  = "arguments must be a JSON object"
	IncompleteArguments = "expected one complete JSON object"
	InvalidJSON         = "invalid JSON at byte %d"
	ViolatedConstraint  = "arguments violate the %s constraint" // The JSON Schema keyword.
	MissingProperty     = "required property is missing"
	PatternMismatch     = "string must match pattern %s"
	ForbiddenValue      = "schema forbids this value"
	CallIndexGap        = "expected consecutive tool call indices from zero"
)
