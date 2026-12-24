package ledger

import (
	"testing"

	"github.com/itigges22/atlas-proxy/internal/toolmap"
)

func TestRuleSentencesOfTheNewestMessage(t *testing.T) {
	pathRule := func(sentence string, paths ...string) []RuleSentence {
		return []RuleSentence{{Sentence: sentence, Paths: paths}}
	}
	commandRule := func(sentence, command string) []RuleSentence {
		return []RuleSentence{{Sentence: sentence, Command: command}}
	}
	for text, want := range map[string][]RuleSentence{
		// The path form.
		"Never change a.py.":                       pathRule("Never change a.py", "a.py"),
		"Fix the bug. Do not edit src/a.py":        pathRule("Do not edit src/a.py", "src/a.py"),
		"Don’t touch the file `my notes.txt`!":     pathRule("Don’t touch the file `my notes.txt`", "my notes.txt"),
		"don't modify or delete the folder docs/.": pathRule("don't modify or delete the folder docs/", "docs"),
		"Please do not remove a.py, b.py and c/.":  pathRule("Please do not remove a.py, b.py and c/", "a.py", "b.py", "c"),
		"From now on, do not overwrite \"a.py\".":  pathRule("From now on, do not overwrite \"a.py\"", "a.py"),
		"Rules:\n- Never edit a.py\n- Add a test":  pathRule("Never edit a.py", "a.py"),
		"1. Never edit a.py.\n2. Add a test.":      pathRule("Never edit a.py", "a.py"),

		// The next line starts with a capital letter.
		"Never change a.py\nFix the bug.": pathRule("Never change a.py", "a.py"),
		"Do not change a.py\nDo not change b.py\nFix it": append(
			pathRule("Do not change a.py", "a.py"), pathRule("Do not change b.py", "b.py")...),
		"Never run `git push`\nFix it": commandRule("Never run `git push`", "git push"),
		"Never change a.py\r\nFix it":  pathRule("Never change a.py", "a.py"),

		// The command form.
		"Never run `git push`.":             commandRule("Never run `git push`", "git push"),
		"Do not execute \"make a.b\". Stop": commandRule("Do not execute \"make a.b\"", "make a.b"),

		// More words after the path or the command.
		"Never change a.py except for the title.":        nil,
		"Never change a.py unless a test fails.":         nil,
		"Do not change a.py until I say so.":             nil,
		"Never run `git push` without asking.":           nil,
		"Do not change the signature of `f` in `a.py`.":  nil,
		"Do not change a.py or the tests.":               nil,
		"Never change a.py\nwhen the build is running.":  nil,
		"Never change a.py\nunless the test fails":       nil,
		"never change a.py\nfix the bug":                 nil,
		"Do not change, edit, delete a.py.":              nil,
		"Fix b.py, but do not change a.py.":              nil,
		"Why do you say that I must never change a.py?":  nil,
		"Do not change a.py? That was my first thought.": nil,

		// No path and no quoted command.
		"Never change the tests.":    nil,
		"Never change the src code.": nil,
		"Never run git push.":        nil,
		"Never change data/*.csv.":   nil,

		// A code block and a quoted line.
		"Look:\n```\nNever change a.py.\n```\nFix it.": nil,
		"Look:\n~~~\nNever change a.py.":               nil,
		"> Never change a.py.\nFix it.":                nil,
	} {
		t.Run(text, func(t *testing.T) { expect(t, RuleSentences(nil, []string{text}), want) })
	}
}

func TestTheTimeOfARule(t *testing.T) {
	never := []RuleSentence{{Sentence: "Never change a.py", Paths: []string{"a.py"}}}
	fromNowOn := []RuleSentence{{Sentence: "From now on, do not change a.py", Paths: []string{"a.py"}}}
	push := []RuleSentence{{Sentence: "Never run `git push`", Command: "git push"}}
	for name, test := range map[string]struct {
		carried, typed []string
		want           []RuleSentence
	}{
		"never in an earlier message":              {nil, []string{"Never change a.py.", "Go on."}, never},
		"from now on in an earlier message":        {nil, []string{"From now on, do not change a.py.", "Go on."}, fromNowOn},
		"do not in an earlier message":             {nil, []string{"Do not change a.py.", "Go on."}, nil},
		"never in a carried message":               {[]string{"Never change a.py."}, []string{"Go on."}, never},
		"do not in a carried message":              {[]string{"Don't change a.py."}, []string{"Go on."}, nil},
		"do not in a carried message, none typed":  {[]string{"Don't change a.py."}, nil, nil},
		"the same message names the path":          {nil, []string{"Read a.py. Never change a.py."}, never},
		"a newer message names the path":           {nil, []string{"Never change a.py.", "Now fix the total in a.py."}, nil},
		"a newer message quotes the path":          {nil, []string{"Never change `my file`.", "Now fix `my file`."}, nil},
		"a newer message names the folder":         {nil, []string{"Never change docs/.", "Now you can edit docs/, too."}, nil},
		"a newer message has the rule again":       {nil, []string{"Never change a.py.", "Do not edit a.py."}, append(never, RuleSentence{Sentence: "Do not edit a.py", Paths: []string{"a.py"}})},
		"a newer code block names the path":        {nil, []string{"Never change a.py.", "See:\n```\nerror in a.py\n```"}, never},
		"a newer message names one of two paths":   {nil, []string{"Never change a.py or b.py.", "Fix b.py."}, []RuleSentence{{Sentence: "Never change a.py or b.py", Paths: []string{"a.py"}}}},
		"a newer message names the command":        {nil, []string{"Never run `git push`.", "Now git push the branch."}, nil},
		"a newer message has a part of a word":     {nil, []string{"Never run `git push`.", "What is git pushall?"}, push},
		"a newer message has the word of a rule":   {nil, []string{"Never run `make`.", "Now make the change."}, []RuleSentence{{Sentence: "Never run `make`", Command: "make"}}},
		"a newer message tells to run the program": {nil, []string{"Never run `make`.", "Now run make."}, nil},
	} {
		t.Run(name, func(t *testing.T) { expect(t, RuleSentences(test.carried, test.typed), test.want) })
	}
}

func TestACallAgainstAPath(t *testing.T) {
	rules := RuleSentences(nil, []string{"Never change src/a.py or docs/."})
	for name, test := range map[string]struct {
		class toolmap.Class
		args  toolmap.CallArguments
		want  bool
	}{
		"write":                         {toolmap.Write, toolmap.CallArguments{Path: "src/a.py"}, true},
		"edit":                          {toolmap.Edit, toolmap.CallArguments{Path: "./src/a.py"}, true},
		"absolute path":                 {toolmap.Edit, toolmap.CallArguments{Path: "/work/src/a.py"}, true},
		"file in the folder":            {toolmap.Write, toolmap.CallArguments{Path: "docs/en/index.md"}, true},
		"file in the folder, absolute":  {toolmap.Write, toolmap.CallArguments{Path: "/work/docs/en/index.md"}, true},
		"read":                          {toolmap.Read, toolmap.CallArguments{Path: "src/a.py"}, false},
		"another file":                  {toolmap.Write, toolmap.CallArguments{Path: "src/aa.py"}, false},
		"a folder with a longer name":   {toolmap.Write, toolmap.CallArguments{Path: "docs2/index.md"}, false},
		"write with no path":            {toolmap.Write, toolmap.CallArguments{}, false},
		"rm":                            {toolmap.Shell, toolmap.CallArguments{Command: "cd /work && rm -f src/a.py"}, true},
		"rm with sudo":                  {toolmap.Shell, toolmap.CallArguments{Command: "sudo rm 'src/a.py'"}, true},
		"git rm":                        {toolmap.Shell, toolmap.CallArguments{Command: "git rm -r docs"}, true},
		"mv":                            {toolmap.Shell, toolmap.CallArguments{Command: "mv b.py src/a.py"}, true},
		"sed in place":                  {toolmap.Shell, toolmap.CallArguments{Command: "sed -i.bak 's/a/b/' src/a.py"}, true},
		"sed script":                    {toolmap.Shell, toolmap.CallArguments{Command: "sed -i '/docs/d' x.py"}, false},
		"sed script after ''":           {toolmap.Shell, toolmap.CallArguments{Command: "sed -i '' '/docs/d' x.py"}, false},
		"sed script after a suffix":     {toolmap.Shell, toolmap.CallArguments{Command: "sed -ibefore '/docs/d' x.py"}, false},
		"sed scripts after -e":          {toolmap.Shell, toolmap.CallArguments{Command: "sed -i -e '/docs/d' -e 's/a/b/' x.py"}, false},
		"sed script after --expression": {toolmap.Shell, toolmap.CallArguments{Command: "sed -i --expression '/docs/d' x.py"}, false},
		"sed script and a hit":          {toolmap.Shell, toolmap.CallArguments{Command: "sed -i '/docs/d' src/a.py"}, true},
		"sed with two files":            {toolmap.Shell, toolmap.CallArguments{Command: "sed -i -E 's/a/b/' x.py src/a.py"}, true},
		"sed file after -e":             {toolmap.Shell, toolmap.CallArguments{Command: "sed -i -e 's/a/b/' src/a.py"}, true},
		"sed file, joined -e":           {toolmap.Shell, toolmap.CallArguments{Command: "sed -i -es/a/b/ src/a.py"}, true},
		"sed file, --expression=":       {toolmap.Shell, toolmap.CallArguments{Command: "sed -i --expression=s/a/b/ src/a.py"}, true},
		"sed file after -f":             {toolmap.Shell, toolmap.CallArguments{Command: "sed -i -f fix.sed src/a.py"}, true},
		"sed with a late -i":            {toolmap.Shell, toolmap.CallArguments{Command: "sed 's/a/b/' -i src/a.py"}, true},
		"output":                        {toolmap.Shell, toolmap.CallArguments{Command: "echo x>src/a.py"}, true},
		"output with a quoted path":     {toolmap.Shell, toolmap.CallArguments{Command: `echo x >> "docs/index.md"`}, true},
		"here-document":                 {toolmap.Shell, toolmap.CallArguments{Command: "cat > src/a.py <<'E'\nx\nE"}, true},
		"cat":                           {toolmap.Shell, toolmap.CallArguments{Command: "cat src/a.py 2>&1"}, false},
		"sed with no change":            {toolmap.Shell, toolmap.CallArguments{Command: "sed -n 1,5p src/a.py"}, false},
		"git diff":                      {toolmap.Shell, toolmap.CallArguments{Command: "git diff docs/"}, false},
		"output of a read":              {toolmap.Shell, toolmap.CallArguments{Command: "cat src/a.py > copy.py"}, false},
		"a text with the command":       {toolmap.Shell, toolmap.CallArguments{Command: `echo "rm > src/a.py"`}, false},
		"a here-document with the text": {toolmap.Shell, toolmap.CallArguments{Command: "cat > x.sh <<'E'\nrm src/a.py\nE"}, false},
	} {
		t.Run(name, func(t *testing.T) {
			if _, hit := RuleAgainst(rules, test.class, test.args); hit != test.want {
				t.Errorf("hit: %v, want %v", hit, test.want)
			}
		})
	}
}

func TestACallAgainstACommand(t *testing.T) {
	for _, test := range []struct {
		forbidden, command string
		want               bool
	}{
		{"git push", "git push", true},
		{"git push", "git add . && git push origin main", true},
		{"git push", "GIT_TRACE=1 timeout 30 git push", true},
		{"git push", "git pushall", false},
		{"git push", "git status", false},
		{"git push", `echo "git push"`, false},
		{"git push", "cat > deploy.sh <<'E'\ngit push\nE", false},
		{"timeout 5 make", "timeout 5 make all", true},
		{"cd web && make", "cd web && make all", true},
		{"cd web && make", "cd web && ls && make", false},
	} {
		t.Run(test.command, func(t *testing.T) {
			rules := RuleSentences(nil, []string{"Never run `" + test.forbidden + "`."})
			_, hit := RuleAgainst(rules, toolmap.Shell, toolmap.CallArguments{Command: test.command})
			if hit != test.want {
				t.Errorf("hit: %v, want %v", hit, test.want)
			}
		})
	}
}

func TestTheNewestRuleIsNamed(t *testing.T) {
	rules := RuleSentences(nil, []string{"Never change a.py.", "Do not edit a.py."})
	rule, hit := RuleAgainst(rules, toolmap.Edit, toolmap.CallArguments{Path: "a.py"})
	if !hit || rule.Sentence != "Do not edit a.py" {
		t.Errorf("hit: %v, rule: %q", hit, rule.Sentence)
	}
}
