// Package ledger keeps the facts of a session that the client messages show.
// The fields, the rules and the limits are in docs/reports/4.0/ledger.md.
package ledger

import (
	"path/filepath"
	"slices"

	"github.com/itigges22/atlas-proxy/internal/candidates"
	"github.com/itigges22/atlas-proxy/internal/openai"
	"github.com/itigges22/atlas-proxy/internal/session"
	"github.com/itigges22/atlas-proxy/internal/shellcmd"
	"github.com/itigges22/atlas-proxy/internal/toolmap"
	"github.com/itigges22/atlas-proxy/internal/transcript"
	"github.com/itigges22/atlas-proxy/internal/verifier"
)

// errorLimit is the largest number of characters of Failure.Error.
const errorLimit = 2000

// Ledger holds the facts, each list in the order of the messages.
type Ledger struct {
	UserMessages []UserMessage
	Tasks        []Task // One task for each user message.
	Files        []File // The file with the newest action is the last.
	Commands     []Command
	Failures     []Failure
	Obligations  []Obligation
	Copies       map[string]string // The known text of each file, from candidates.KnownText. It can be old when the File is.
}

// Place tells where the messages show a fact. Message is the index of the user message or of the tool result.
type Place struct {
	Task    int
	Request int
	Message int
}

// UserMessage is a message that the user typed, word for word.
type UserMessage struct {
	Place
	Text string // The JSON of the content when the content has a part that is not text.
}

// Task is the work after one user message, until the next one. Place is the place of that message.
// A file is in Written or in OnlyRead, and not in both. The newest action of each list is the last.
type Task struct {
	Place
	Written    []string // Files with a successful write or edit.
	OnlyRead   []string
	LastChange int    // The index of the result of the newest write or edit, or 0 with no change.
	Reply      string // The text of the last message of the model. Empty when that message has a tool call or no text.
}

// File is a file or a folder with a successful read, write or edit.
type File struct {
	Place
	Path     string
	Action   toolmap.Class // The newest action.
	Changed  bool          // A write or an edit in any task changed the file, also when the newest action is a read.
	CanBeOld bool          // A later call could change the file, or the copy comes from an older text.
}

// Command is a shell command with a result.
type Command struct {
	Place
	Text       string
	ExitLine   string // Empty when the client shows no exit line.
	WriteAfter bool   // A write or an edit came later.
}

// Failure is the newest run of a command when the client shows an error for that run.
type Failure struct {
	Place
	Command string
	Error   string // The end of the result, word for word.
	Cut     bool   // The result has more text before Error.
}

// ObligationKind tells what the user wrote.
type ObligationKind string

const (
	NamedFile   ObligationKind = "named file"
	TestRequest ObligationKind = "test request"
)

// Status tells what the messages after the user message show. No status says that a test passed.
type Status string

const (
	NoChange    Status = "no change shown" // No write or edit of the named file.
	NotVerified Status = "not verified"    // No test command after the newest write or edit.
	TestRan     Status = "test command ran"
)

// Obligation is a file that the user names, or a request for a test.
type Obligation struct {
	Place
	Kind     ObligationKind
	File     string // Empty for a test request.
	Status   Status
	Evidence *Place // The result that shows the status, or nil when no result shows it.
}

// Read makes the ledger from the client messages, the tool map and the texts that the client writes itself.
func Read(messages []openai.Message, tools toolmap.Map, clientTexts session.CompactionRules) Ledger {
	history := History(messages, clientTexts)
	ledger := Ledger{Copies: candidates.KnownText(messages, verifier.Tools{Map: tools})}
	for _, fact := range history.Facts {
		place := Place{Task: fact.Task, Request: fact.Request, Message: fact.Message}
		switch fact.Kind {
		case transcript.TypedUser:
			ledger.addUserMessage(place, fact)
		case transcript.AssistantText:
			ledger.setReply(*fact.Text)
		case transcript.AssistantContent, transcript.ToolCall: // The calls of a message come after its text.
			ledger.setReply("")
		case transcript.ToolResult:
			if call, ok := history.CallForResult(fact); ok {
				ledger.addResult(place, call, fact.Text, tools)
			}
		}
	}
	return ledger
}

// History gives the facts of the messages with their task and request numbers.
// A user row that the client wrote itself starts no task.
func History(messages []openai.Message, clientTexts session.CompactionRules) transcript.Transcript {
	summaryRequest := clientTexts.IsSummaryRequest(messages)
	origins := map[int]transcript.UserOrigin{}
	for i, message := range messages {
		origins[i] = transcript.Typed
		// In a summary request, the client can send the conversation as one user row that starts with an entry marker.
		conversation := summaryRequest && transcript.ClientWritten(message, clientTexts.EntryMarkers)
		if conversation || clientTexts.WrittenByClient(message) {
			origins[i] = transcript.Client
		}
	}
	return transcript.Derive(messages, transcript.AgentTurn, origins)
}

func (l *Ledger) addUserMessage(place Place, fact transcript.Fact) {
	l.Tasks = append(l.Tasks, Task{Place: place})
	if fact.Text == nil {
		l.UserMessages = append(l.UserMessages, UserMessage{place, string(fact.RawContent)})
		return
	}
	l.UserMessages = append(l.UserMessages, UserMessage{place, *fact.Text})
	for _, file := range namedFiles(*fact.Text) {
		l.Obligations = append(l.Obligations, Obligation{Place: place, Kind: NamedFile, File: file, Status: NoChange})
	}
	if asksForTest(*fact.Text) {
		l.Obligations = append(l.Obligations, Obligation{Place: place, Kind: TestRequest, Status: NotVerified})
	}
}

// newestTask is nil before the first user message.
func (l *Ledger) newestTask() *Task {
	if len(l.Tasks) == 0 {
		return nil
	}
	return &l.Tasks[len(l.Tasks)-1]
}

func (l *Ledger) setReply(text string) {
	if task := l.newestTask(); task != nil {
		task.Reply = text
	}
}

// addResult reads one call with its result. The result is nil when it is not text.
func (l *Ledger) addResult(place Place, call transcript.Fact, result *string, tools toolmap.Map) {
	args, err := tools.CallArguments(call.Name, call.Arguments)
	if err != nil {
		args = toolmap.CallArguments{}
	}
	class := tools.Class(call.Name)
	switch {
	case class == toolmap.Shell:
		if canChangeFiles(args.Command) {
			l.markFilesOld("")
		}
		if args.Command != "" {
			l.addCommand(place, args.Command, result)
		}
	case class == toolmap.Read || class.ChangesFile():
		l.addFile(place, call.Name, args, result, tools)
	case !tools.KeepsFiles(call.Name):
		l.markFilesOld("")
	}
}

// addFile adds a read, a write or an edit of a file. Only the full text of a file ends the mark
// while the ledger keeps a copy of it. A read of a part and an edit keep the mark.
func (l *Ledger) addFile(place Place, tool string, args toolmap.CallArguments, result *string, tools toolmap.Map) {
	if result != nil && !verifier.Succeeded(*result, false) {
		return
	}
	class := tools.Class(tool)
	oldCopy := l.hasOldCopy(args.Path) // Before addChange, because a change also marks its own file.
	if class.ChangesFile() {
		l.addChange(place, args.Path)
	}
	if args.Path == "" || result == nil || !tools.KnownResult(tool, *result) {
		return
	}
	fullText := args.Content != nil
	if class == toolmap.Read {
		_, fullText = candidates.CompleteText(args, *result, tools[tool].CompleteRead)
	}
	l.setFile(File{Place: place, Path: filepath.Clean(args.Path), Action: class, CanBeOld: oldCopy && !fullText})
	if task := l.newestTask(); task != nil {
		task.addFile(filepath.Clean(args.Path), class)
	}
}

func (t *Task) addFile(path string, action toolmap.Class) {
	samePath := func(other string) bool { return other == path }
	canBeSame := func(other string) bool { return SameFile(other, path) }
	switch {
	case action.ChangesFile():
		t.OnlyRead = slices.DeleteFunc(t.OnlyRead, canBeSame)
		t.Written = append(slices.DeleteFunc(t.Written, samePath), path)
	case !slices.ContainsFunc(t.Written, canBeSame):
		t.OnlyRead = append(slices.DeleteFunc(t.OnlyRead, samePath), path)
	}
}

// hasOldCopy tells if the ledger keeps a copy of the path and the file entry of that path has the mark.
func (l *Ledger) hasOldCopy(path string) bool {
	if path == "" {
		return false
	}
	clean := filepath.Clean(path)
	if _, ok := l.Copies[clean]; !ok {
		return false
	}
	return slices.ContainsFunc(l.Files, func(file File) bool { return file.Path == clean && file.CanBeOld })
}

// canChangeFiles tells if a shell command can change a file. candidates.KeepsFiles keeps the files after each run of a
// program. But a program can write its output files again, so only the run of a test runner keeps them here.
func canChangeFiles(command string) bool {
	parts, _, _ := shellcmd.SplitTopLevelShell(command)
	return !candidates.KeepsFiles(command) || slices.ContainsFunc(parts, func(part string) bool {
		return shellcmd.SegmentEvidenceKind(part).Verifies() && shellcmd.TestSign(shellcmd.WithoutVariables(part), "") == ""
	})
}

// addChange records what a write or an edit makes old, also when the form of its result is not known.
func (l *Ledger) addChange(place Place, path string) {
	l.markFilesOld(path)
	if task := l.newestTask(); task != nil {
		task.LastChange = place.Message
	}
	for i := range l.Commands {
		l.Commands[i].WriteAfter = true
	}
	for i := range l.Obligations {
		obligation := &l.Obligations[i]
		if obligation.Kind == TestRequest || (path != "" && SameFile(obligation.File, path)) {
			obligation.Status, obligation.Evidence = NotVerified, &place
		}
	}
}

// markFilesOld marks each file that the path can name. With no path, it can be each file.
func (l *Ledger) markFilesOld(path string) {
	for i := range l.Files {
		if path == "" || SameFile(l.Files[i].Path, path) {
			l.Files[i].CanBeOld = true
		}
	}
}

func (l *Ledger) setFile(file File) {
	file.Changed = file.Action.ChangesFile() ||
		slices.ContainsFunc(l.Files, func(other File) bool { return other.Path == file.Path && other.Changed })
	l.Files = slices.DeleteFunc(l.Files, func(other File) bool { return other.Path == file.Path })
	l.Files = append(l.Files, file)
}

func (l *Ledger) addCommand(place Place, command string, result *string) {
	if result == nil {
		l.Commands = append(l.Commands, Command{Place: place, Text: command})
		return
	}
	exitLine := verifier.ExitLine(*result)
	l.Commands = append(l.Commands, Command{Place: place, Text: command, ExitLine: exitLine})

	// The newest run of a command closes or replaces its failure.
	l.Failures = slices.DeleteFunc(l.Failures, func(failure Failure) bool { return failure.Command == command })
	clientError := !verifier.Succeeded(*result, false)
	if clientError || (exitLine != "" && exitLine != "Exit code: 0") {
		text := []rune(*result)
		start := max(0, len(text)-errorLimit)
		l.Failures = append(l.Failures, Failure{Place: place, Command: command, Error: string(text[start:]), Cut: start > 0})
	}

	if run, isTest := verifier.ReadTestRun(command, *result); isTest && run.Collected && !clientError {
		for i := range l.Obligations {
			if l.Obligations[i].Status != NoChange {
				l.Obligations[i].Status, l.Obligations[i].Evidence = TestRan, &place
			}
		}
	}
}

// SameFile compares two paths. The messages do not tell the folder of the client, so an absolute path is the same
// file as each relative path that it ends with.
func SameFile(a, b string) bool {
	a, b = filepath.Clean(a), filepath.Clean(b)
	return a == b || candidates.CanNameOneFile(a, b)
}
