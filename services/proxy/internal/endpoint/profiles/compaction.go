package profiles

// CompactionPrompts are the starts of the summary instructions that the version 2.2.7 client sends
// as the last user message of a compaction call.
var CompactionPrompts = []string{
	"You MUST summarize the conversation",
	"Update the existing checkpoint in the conversation above",
	"The previous response did not fill in the required summary template",
}
