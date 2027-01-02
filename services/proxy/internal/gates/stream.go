package gates

import (
	"github.com/itigges22/atlas-proxy/internal/modeltext"
	"github.com/itigges22/atlas-proxy/internal/openai"
)

// CheckStream joins fragments for validation. The writer retains the original fragments for delivery.
func (f Form) CheckStream(reply openai.SelectedReply) ([]Failure, error) {
	if len(f.schemas) == 0 {
		return nil, nil
	}
	message, missing := reply.Message()
	if missing != 0 {
		return []Failure{{Call: missing, Check: "index", Reason: modeltext.CallIndexGap}}, nil
	}
	return f.Check(message, reply.FinishReason)
}
