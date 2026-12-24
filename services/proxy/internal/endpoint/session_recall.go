package endpoint

import (
	"regexp"
	"slices"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/compiler"
	"github.com/itigges22/atlas-proxy/internal/ledger"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/relevance"
)

// missingFrom gives what the session speaks of now, what the request with the chosen regions does not show, and what an old region has.
// docs/reports/4.0/session-recall.md has the rules.
func missingFrom(choice regionChoice, regions []relevance.Region, messages []openai.Message, calls []relevance.Call) relevance.Missing {
	packet := choice.request.packet
	output, known := newestOutput(messages, calls, choice.request)
	var shown []relevance.Call // The calls that the request shows, complete or as a region.
	for _, region := range packet.Regions {
		shown = append(shown, region.Call)
	}
	for _, call := range calls {
		if call.Message >= packet.KeptFrom {
			shown = append(shown, call)
		}
	}
	return relevance.Missing{
		Names: relevance.MissingNames(output, known, regions),
		Files: relevance.MissingFiles(linkedFiles(packet), shown, regions),
	}
}

// newestOutput gives what the model wrote in its newest message, and all other text of the request with the packet.
// The newest output is not known text, because the model can write a wrong name.
func newestOutput(messages []openai.Message, calls []relevance.Call, compiled packetRequest) (output, known string) {
	newest := len(messages) - 1
	for newest > 0 && messages[newest].Role != "assistant" {
		newest--
	}
	written := []string{textOf(messages[newest].Content)}
	other := []string{withoutReply(compiled.packet, newest).Text(compiled.copies)}
	for i, message := range messages {
		stays := i >= compiled.packet.KeptFrom || message.Role == "system" || message.Role == "developer"
		if stays && i != newest {
			other = append(other, textOf(message.Content))
		}
	}
	for _, call := range calls {
		if call.Message > newest {
			written = append(written, call.Written)
		} else if call.Message >= compiled.packet.KeptFrom {
			other = append(other, call.Written)
		}
	}
	return strings.Join(written, "\n"), strings.Join(other, "\n")
}

var wordCharacter = regexp.MustCompile(`\w`)

// withoutReply gives a copy of the packet in which the task card of the newest model message shows no name of its reply.
// The reply keeps its length, so the size limit of the cards leaves out the same cards.
func withoutReply(packet compiler.Packet, newest int) compiler.Packet {
	packet.Ledger.Tasks = slices.Clone(packet.Ledger.Tasks)
	for i, task := range slices.Backward(packet.Ledger.Tasks) {
		if task.Message < newest {
			packet.Ledger.Tasks[i].Reply = wordCharacter.ReplaceAllString(task.Reply, "-")
			break
		}
	}
	return packet
}

// linkedFiles gives the files that a request without a name, such as "fix it", can mean: the files that the newest earlier
// task changed. It gives nothing when the request has a name, and when the current task changed a file.
func linkedFiles(packet compiler.Packet) []string {
	tasks := packet.Ledger.Tasks
	changed := func(task ledger.Task) bool { return len(task.Written) > 0 }
	if len(tasks) == 0 || changed(tasks[len(tasks)-1]) || len(relevance.Names(packet.Request())) > 0 {
		return nil
	}
	for _, task := range slices.Backward(tasks) {
		if changed(task) {
			return task.Written
		}
	}
	return nil
}
