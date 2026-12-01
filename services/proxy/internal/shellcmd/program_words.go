package shellcmd

import (
	"regexp"
	"strings"
)

// isShellSpace reports whether c separates unquoted words in a shell segment.
func isShellSpace(c byte) bool {
	return c == ' ' || c == '\t' || c == '\n' || c == '\r'
}

// ShellFields splits one segment into words, honouring quotes and dropping
// them. Redirections stay as their own words.
func ShellFields(seg string) []string {
	var out []string
	var cur strings.Builder
	inSingle, inDouble, have := false, false, false
	for i := 0; i < len(seg); i++ {
		c := seg[i]
		switch {
		case c == '\\' && !inSingle && i+1 < len(seg):
			cur.WriteByte(seg[i+1])
			i++
			have = true
		case c == '\'' && !inDouble:
			inSingle = !inSingle
			have = true
		case c == '"' && !inSingle:
			inDouble = !inDouble
			have = true
		case isShellSpace(c) && !inSingle && !inDouble:
			if have {
				out = append(out, cur.String())
				cur.Reset()
				have = false
			}
		default:
			cur.WriteByte(c)
			have = true
		}
	}
	if have {
		out = append(out, cur.String())
	}
	return out
}

var envAssignmentRe = regexp.MustCompile(`^[A-Za-z_][A-Za-z0-9_]*=`)

// bareWrappers are command wrappers that take no arguments before the program.
var bareWrappers = map[string]bool{
	"time": true, "command": true, "exec": true, "nohup": true,
}

// envRunners are tools that run a command inside a project environment with `<tool> run`.
var envRunners = map[string]bool{
	"uv": true, "poetry": true, "pipenv": true, "pdm": true, "rye": true,
}

// runnerValueFlags are `uv run` / `poetry run` options that take a value.
var runnerValueFlags = map[string]bool{
	"--with": true, "--with-requirements": true, "--python": true, "-p": true,
	"--env-file": true, "--directory": true, "--project": true, "--group": true,
	"--extra": true, "--package": true, "--index": true,
}

// timeoutValueFlags are timeout options that take a value.
var timeoutValueFlags = map[string]bool{
	"-s": true, "-k": true, "--signal": true, "--kill-after": true,
}

// ProgramWords strips what runs a program without being it: leading
// environment assignments, the wrappers timeout, env, nice, nohup, time,
// command, exec and stdbuf, and environment runners (`uv run`, `poetry run`,
// `bundle exec`). `timeout 30 python app.py` is a run of app.py.
func ProgramWords(words []string) []string {
	for len(words) > 0 {
		w := words[0]
		switch {
		case envAssignmentRe.MatchString(w), bareWrappers[w]:
			words = words[1:]
		case w == "env":
			words = dropEnvOptions(words[1:])
		case w == "nice":
			words = dropNice(words[1:])
		case w == "stdbuf":
			words = dropOptions(words[1:], nil)
		case w == "timeout":
			words = dropTimeout(words[1:])
		case isEnvRunnerRun(words):
			words = runnerProgramWords(words[2:])
		case w == "bundle" && len(words) > 1 && words[1] == "exec":
			words = words[2:]
		default:
			return words
		}
	}
	return words
}

// isEnvRunnerRun reports `<runner> run ...` for a project environment runner.
func isEnvRunnerRun(words []string) bool {
	return len(words) > 1 && envRunners[words[0]] && words[1] == "run"
}

// dropNice removes an optional `-n N` niceness argument after `nice`.
func dropNice(words []string) []string {
	if len(words) > 1 && words[0] == "-n" {
		return words[2:]
	}
	return words
}

// dropTimeout removes `timeout` options and the duration argument that follows.
func dropTimeout(words []string) []string {
	words = dropOptions(words, timeoutValueFlags)
	if len(words) > 0 {
		return words[1:] // the duration
	}
	return words
}

// dropOptions removes the options words start with, and the value that
// follows each option named in withValue.
func dropOptions(words []string, withValue map[string]bool) []string {
	for len(words) > 0 && strings.HasPrefix(words[0], "-") {
		if withValue[words[0]] && len(words) > 1 {
			words = words[1:]
		}
		words = words[1:]
	}
	return words
}

// dropEnvOptions removes the options and variable assignments env reads
// before the command it runs.
func dropEnvOptions(words []string) []string {
	for len(words) > 0 && (strings.HasPrefix(words[0], "-") || envAssignmentRe.MatchString(words[0])) {
		words = words[1:]
	}
	return words
}

// runnerProgramWords are the words of what an environment runner runs, past
// its options. A Python script it is given runs under python.
func runnerProgramWords(words []string) []string {
	words = dropOptions(words, runnerValueFlags)
	if len(words) > 0 && strings.HasSuffix(words[0], ".py") {
		return append([]string{"python"}, words...) // `uv run app.py`
	}
	return words
}
