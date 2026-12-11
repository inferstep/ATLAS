// Package gates checks an engine candidate before the endpoint selects it.
package gates

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/santhosh-tekuri/jsonschema/v6"
)

// Form holds the compiled tool definitions of one request.
type Form struct {
	schemas map[string]*jsonschema.Schema
}

// NewForm skips definition checks when the form gate is off.
func NewForm(enabled bool, tools []openai.Tool) (Form, error) {
	if !enabled || len(tools) == 0 {
		return Form{}, nil
	}
	form := Form{schemas: make(map[string]*jsonschema.Schema, len(tools))}
	for i, tool := range tools {
		name := tool.Function.Name
		if tool.Type != "function" || strings.TrimSpace(name) == "" {
			return Form{}, fmt.Errorf("tool %d: expected a named function", i+1)
		}
		if _, exists := form.schemas[name]; exists {
			return Form{}, fmt.Errorf("tool %d: duplicate function name", i+1)
		}
		schema, err := compileParameters(tool.Function.Parameters)
		if err != nil {
			return Form{}, fmt.Errorf("tool %d: invalid parameters schema: %w", i+1, err)
		}
		form.schemas[name] = schema
	}
	return form, nil
}

func compileParameters(raw json.RawMessage) (*jsonschema.Schema, error) {
	if len(raw) == 0 {
		// An omitted parameters schema declares a function with no parameters.
		raw = json.RawMessage(`{"type":"object","maxProperties":0}`)
	}
	doc, err := jsonschema.UnmarshalJSON(bytes.NewReader(raw))
	if err != nil {
		return nil, err
	}
	const resource = "urn:atlas:tool-parameters"
	compiler := jsonschema.NewCompiler()
	compiler.DefaultDraft(jsonschema.Draft2020)
	compiler.UseLoader(nil) // Resolve references only inside this definition or the embedded metaschemas.
	if err := compiler.AddResource(resource, doc); err != nil {
		return nil, err
	}
	return compiler.Compile(resource)
}

// Failure identifies one invalid call. Call counts from one. Zero denotes the whole reply.
// Path is a JSON Pointer relative to the argument object. Path and Reason can hold private text,
// such as an unexpected key name, so only the private repair reads them.
// Only Call and Check belong in ordinary logs and client responses.
type Failure struct {
	Call   int
	Check  string
	Path   string
	Reason string
}

// Check returns one failure per invalid call, in wire order. An error means the gate could not decide.
// It reads the candidate without changing the content, call identifiers or argument bytes.
func (f Form) Check(reply openai.AssistantReply, finish string) ([]Failure, error) {
	if len(f.schemas) == 0 {
		return nil, nil
	}
	if len(reply.ToolCalls) == 0 && (reply.Content == nil || strings.TrimSpace(*reply.Content) == "") {
		return []Failure{{Check: "empty", Reason: "reply has no visible text or tool call"}}, nil
	}
	var failures []Failure
	var fault error
	for i, call := range reply.ToolCalls {
		failure, err := f.checkCall(call.Function, finish)
		if err != nil {
			fault = err
			continue
		}
		if failure != nil {
			failure.Call = i + 1
			failures = append(failures, *failure)
		}
	}
	// A known bad sibling is enough to reject the reply, even if another schema cannot be evaluated.
	if len(failures) != 0 {
		return failures, nil
	}
	return nil, fault
}

func (f Form) checkCall(call openai.FunctionCall, finish string) (*Failure, error) {
	schema := f.schemas[call.Name]
	if schema == nil {
		if finish == "length" && call.Arguments == "" {
			return &Failure{Check: "length", Reason: "the output limit interrupted the function call"}, nil
		}
		return &Failure{Check: "unknown", Reason: "the request did not offer this function"}, nil
	}
	args, err := jsonschema.UnmarshalJSON(strings.NewReader(call.Arguments))
	if err != nil {
		return argumentError(err, finish), nil
	}
	if _, ok := args.(map[string]any); !ok {
		return &Failure{Check: "object", Reason: "arguments must be a JSON object"}, nil
	}
	if err := schema.Validate(args); err != nil {
		return schemaFailure(err)
	}
	return nil, nil
}

func argumentError(err error, finish string) *Failure {
	if finish == "length" && (errors.Is(err, io.ErrUnexpectedEOF) || errors.Is(err, io.EOF)) {
		return &Failure{Check: "length", Reason: "the output limit interrupted the arguments"}
	}
	reason := "expected one complete JSON object"
	var syntax *json.SyntaxError
	if errors.As(err, &syntax) {
		reason = fmt.Sprintf("invalid JSON at byte %d", syntax.Offset)
	}
	return &Failure{Check: "json", Reason: reason}
}
