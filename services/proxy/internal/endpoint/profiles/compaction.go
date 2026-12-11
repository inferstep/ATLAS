package profiles

import "github.com/itigges22/atlas-proxy/internal/session"

// Compaction holds the texts that the version 2.2.7 client writes when it compacts a session.
// The source is docs/reports/4.0/client-compaction.md. The client sends the third prompt after a reply that
// did not fill in its summary template. The reply to that prompt is the summary in the next checkpoint.
// The texts of the part after the summary come from the section "The recent-context part of the checkpoint" of that report.
var Compaction = session.CompactionRules{
	SummaryPrompts: []string{
		"You MUST summarize the conversation",
		"Update the existing checkpoint in the conversation above",
		"The previous response did not fill in the required summary template",
	},
	Checkpoint:   "<conversation-checkpoint>",
	SummaryStart: "<summary>",
	SummaryEnd:   "</summary>",
	RecentStart:  "<recent-context>",
	RecentEnd:    "</recent-context>",
	UserEntry:    "[User]: ",
	EntryMarkers: []string{
		"[User]: ", "[Assistant]: ", "[Assistant tool call]: ", "[Tool result]: ", "[Tool error]: ",
		"[Synthetic context]: ", "[Shell]: ", "[Skill activated: ", "[Attached ",
	},
}
