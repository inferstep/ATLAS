package ledger

import (
	"path/filepath"
	"regexp"
	"slices"
	"strings"
)

var (
	// pythonNoCode is a string or a comment. A definition in it defines no name.
	// shortcut: a quotation mark inside a prefix such as r"\" can move the end of a string. Use a parser when a replay shows that it matters.
	pythonNoCode = regexp.MustCompile(`(?s)""".*?(?:"""|\z)|'''.*?(?:'''|\z)|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|#[^\n]*`)
	// pythonDefinition starts in the first column, so a method and an inner function do not match.
	pythonDefinition = regexp.MustCompile(`(?m)^(?:async[ \t]+)?(?:def|class)[ \t]+([\pL_][\pL\pN_]*)`)
)

// DefinedNames gives the top-level functions and classes of a Python text, each one time.
// It gives nothing for another language.
func DefinedNames(path, text string) []string {
	if filepath.Ext(path) != ".py" {
		return nil
	}
	var names []string
	for _, match := range pythonDefinition.FindAllStringSubmatch(pythonNoCode.ReplaceAllString(text, `""`), -1) {
		if !slices.Contains(names, match[1]) {
			names = append(names, match[1])
		}
	}
	return names
}

// AddedNames gives the top-level names that a change adds to a Python file.
// It leaves out names that many files have for a good reason: main, private names and names in a test.
func AddedNames(path, before, after string) []string {
	if isPythonTest(path) {
		return nil
	}
	old := DefinedNames(path, before)
	return slices.DeleteFunc(DefinedNames(path, after), func(name string) bool {
		return slices.Contains(old, name) || name == "main" || strings.HasPrefix(name, "test") || strings.HasPrefix(name, "_")
	})
}

// DefinedElsewhere gives the path of another file that the session changed and that defines the name.
// text gives the known text of a file.
func (l Ledger) DefinedElsewhere(name, path string, text func(path string) (string, bool)) (string, bool) {
	for _, file := range l.Files {
		if !file.Changed || file.CanBeOld || sameFile(file.Path, path) || isPythonTest(file.Path) {
			continue
		}
		if known, ok := text(file.Path); ok && slices.Contains(DefinedNames(file.Path, known), name) {
			return file.Path, true
		}
	}
	return "", false
}

func isPythonTest(path string) bool {
	name := filepath.Base(path)
	return strings.HasPrefix(name, "test_") || strings.HasSuffix(name, "_test.py") || name == "conftest.py"
}
