package endpoint

import (
	"context"
	"time"

	"github.com/itigges22/atlas-proxy/internal/endpoint/profiles"
	"github.com/itigges22/atlas-proxy/internal/gates"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
	"github.com/itigges22/atlas-proxy/internal/turnpolicy"
	"github.com/itigges22/atlas-proxy/internal/v3client"
)

const syntaxCheck = "syntax"

// parseLimit is the time limit for all parse calls of one check of a reply. A test replaces it.
var parseLimit = 10 * time.Second

// checkBodies gives a failure for each written code file that does not parse. The V3 service parses it and decides its language.
// A body that V3 does not parse, also because V3 fails or is too slow, is not checked.
func (run *formRun) checkBodies(ctx context.Context, calls []openai.ToolCall) applyResult {
	result := applyResult{check: syntaxCheck}
	ctx, cancel := context.WithTimeout(ctx, parseLimit)
	defer cancel()
	written := 0
	for i, call := range calls {
		path, body, ok := writtenCode(call)
		if !ok {
			continue
		}
		written++
		answer := run.parse(ctx, path, body)
		if answer.Status == v3client.ParseNotChecked {
			continue
		}
		result.checked = append(result.checked, i+1)
		if answer.Status == v3client.ParseFailed {
			run.Logger.Info("body does not parse", "request_id", run.id, "check", syntaxCheck, "call", i+1)
			content := profiles.Tools[call.Function.Name].Arguments[toolmap.Content]
			result.failures = append(result.failures,
				gates.Failure{Call: i + 1, Check: syntaxCheck, Path: "/" + content, Reason: "the text does not parse: " + answer.Error})
		}
	}
	if written > 0 {
		result.unchecked = len(result.checked) < written
		run.Logger.Info("syntax check", "request_id", run.id, "check", syntaxCheck,
			"written", written, "parsed", len(result.checked), "failed", len(result.failures))
	}
	return result
}

// writtenCode gives the path and the text of a call that writes a complete code file.
func writtenCode(call openai.ToolCall) (path, body string, ok bool) {
	if profiles.Tools.Class(call.Function.Name) != toolmap.Write {
		return "", "", false
	}
	args, err := profiles.Tools.CallArguments(call.Function.Name, call.Function.Arguments)
	if err != nil || args.Path == "" || args.Content == nil || turnpolicy.ClassifyFileTier(args.Path, *args.Content) < turnpolicy.Tier2Medium {
		return "", "", false
	}
	return args.Path, *args.Content, true
}

func (run *formRun) parse(ctx context.Context, path, body string) v3client.ParseResult {
	notChecked := v3client.ParseResult{Status: v3client.ParseNotChecked}
	if run.V3URL == "" {
		return notChecked
	}
	answer, err := v3client.Client{Token: run.V3Key}.ParseCheck(ctx, run.V3URL, run.id, path, body)
	if err != nil {
		run.Logger.Warn("parse request failed", "request_id", run.id, "error", err.Error())
		return notChecked
	}
	return answer
}
