package gates

import (
	"errors"
	"slices"
	"strings"

	"github.com/santhosh-tekuri/jsonschema/v6"
	"github.com/santhosh-tekuri/jsonschema/v6/kind"
)

func schemaFailure(err error) (*Failure, error) {
	var issue *jsonschema.ValidationError
	if !errors.As(err, &issue) {
		return nil, err
	}
	if schemaFault(issue) {
		return nil, errors.New("cannot evaluate the tool schema")
	}
	for len(issue.Causes) > 0 {
		switch issue.ErrorKind.(type) {
		case *kind.Schema, *kind.Group, *kind.Reference, *kind.AllOf:
			issue = issue.Causes[0]
			continue
		}
		break
	}
	result := issue.BasicOutput()
	check := "schema"
	if keyword := issue.ErrorKind.KeywordPath(); len(keyword) > 0 {
		check = keyword[0]
	}
	failure := &Failure{Check: check, Path: result.InstanceLocation, Reason: "arguments violate the " + check + " constraint"}
	switch k := issue.ErrorKind.(type) {
	case *kind.Required:
		field := k.Missing[0]
		failure.Path += "/" + strings.ReplaceAll(strings.ReplaceAll(field, "~", "~0"), "/", "~1")
		failure.Reason = "required property is missing"
	case *kind.AdditionalProperties:
		// The validator collects the names in map order.
		slices.Sort(k.Properties)
		failure.Reason = result.Error.String()
	case *kind.Pattern:
		failure.Reason = "string must match pattern " + k.Want
	case *kind.FalseSchema:
		failure.Check, failure.Reason = "false", "schema forbids this value"
	default:
		if result.Error != nil {
			failure.Reason = result.Error.String()
		}
	}
	return failure, nil
}

// A validator fault in a subschema also prevents a verdict on the candidate.
func schemaFault(issue *jsonschema.ValidationError) bool {
	switch issue.ErrorKind.(type) {
	case *kind.InvalidJsonValue, *kind.RefCycle:
		return true
	}
	for _, cause := range issue.Causes {
		if schemaFault(cause) {
			return true
		}
	}
	return false
}
