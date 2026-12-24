// Package modulerules holds the rules that bind every Go file of services/proxy.
package modulerules

import (
	"go/ast"
	"go/parser"
	"go/token"
	"io/fs"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"testing"

	"github.com/itigges22/atlas-proxy/internal/toolmap"
	"github.com/itigges22/atlas-proxy/profiles/clients"
)

// productionFiles names every .go file of services/proxy that is not a test,
// as a path from services/proxy, in the order of the walk.
func productionFiles(t *testing.T) []string {
	t.Helper()
	var names []string
	err := filepath.WalkDir("../..", func(path string, entry fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if entry.IsDir() && entry.Name() == "testdata" {
			return filepath.SkipDir
		}
		if !entry.IsDir() && strings.HasSuffix(path, ".go") && !strings.HasSuffix(path, "_test.go") {
			names = append(names, strings.TrimPrefix(path, "../../"))
		}
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	return names
}

// logsafe.Writer is the one place every log line is filtered and escaped, so
// nothing in the proxy may reach stdout or stderr around it.
func TestNothingWritesBesideTheLogFilter(t *testing.T) {
	output := regexp.MustCompile(`.*(os\.Std(out|err)|fmt\.Print|log\.New\(|\.SetOutput\().*`)
	// These test fixture programs are not the proxy. They print their address
	// or their usage for the person or the script that starts them.
	fixturePrograms := []string{
		"internal/conformance/observe/",
		"internal/endpoint/chatclient/",
		"internal/endpoint/clientsmoke/smokeserve/",
		"internal/endpoint/maskingscreen/",
		"internal/endpoint/streamfault/serve/",
	}
	isFixtureProgram := func(path string) bool {
		return slices.ContainsFunc(fixturePrograms, func(folder string) bool { return strings.HasPrefix(path, folder) })
	}
	var found []string
	for _, path := range productionFiles(t) {
		if isFixtureProgram(path) {
			continue
		}
		src, err := os.ReadFile(filepath.Join("../..", path))
		if err != nil {
			t.Fatal(err)
		}
		for _, line := range output.FindAllString(string(src), -1) {
			found = append(found, path+": "+strings.TrimSpace(line))
		}
	}
	want := []string{
		"cmd/atlas-endpoint/main.go: log.SetOutput(logsafe.Writer{W: os.Stderr})",
	}
	if !slices.Equal(found, want) {
		t.Errorf("a log output beside logsafe.Writer:\n got %q\nwant %q", found, want)
	}
}

// The endpoint, the candidate step, the compiler, the ledger, the relevance package and the verifier ask the tool map for the class of a tool.
// The names of the client tools are only in profiles/clients (ADR 0021).
func TestNoCodeNamesAClientTool(t *testing.T) {
	profiles, err := toolmap.Load(clients.Files)
	if err != nil {
		t.Fatal(err)
	}
	guarded := regexp.MustCompile(`^internal/(endpoint|candidates|compiler|ledger|relevance|verifier)/`)
	for _, path := range productionFiles(t) {
		if !guarded.MatchString(path) {
			continue
		}
		for _, text := range stringLiterals(t, path) {
			if slices.ContainsFunc(profiles, func(client toolmap.Client) bool { _, named := client.Tools[text]; return named }) {
				t.Errorf("%s names the client tool %q. Ask the tool map for its class.", path, text)
			}
		}
	}
}

// stringLiterals gives the text of each string literal of a file. Its only exception is readPrograms in
// internal/candidates/known.go: it holds shell programs, and the program grep has the name of a client tool.
func stringLiterals(t *testing.T, path string) []string {
	t.Helper()
	file, err := parser.ParseFile(token.NewFileSet(), filepath.Join("../..", path), nil, 0)
	if err != nil {
		t.Fatal(err)
	}
	var texts []string
	ast.Inspect(file, func(node ast.Node) bool {
		switch node := node.(type) {
		case *ast.ValueSpec:
			return path != "internal/candidates/known.go" || node.Names[0].Name != "readPrograms"
		case *ast.BasicLit:
			if node.Kind == token.STRING {
				text, err := strconv.Unquote(node.Value)
				if err != nil {
					t.Fatal(err)
				}
				texts = append(texts, text)
			}
		}
		return true
	})
	return texts
}

// Every production process spawn is registered. Untrusted execution belongs in
// the executor's bounded runner in the sandbox, so no file of this module
// starts a process now.
func TestEveryProcessSpawnIsRegistered(t *testing.T) {
	allowed := map[string]string{}
	found := processSpawnSites(t, productionFiles(t))
	for site := range found {
		if _, ok := allowed[site]; !ok {
			t.Errorf("%s spawns a process and is not a registered execution owner. "+
				"Untrusted execution belongs in the sandbox's bounded runner; if this "+
				"is genuinely a new owner it needs its own resource contract and a "+
				"line here saying why.", site)
		}
	}
	for site := range allowed {
		if !found[site] {
			t.Errorf("%s is registered as an execution owner and no longer spawns "+
				"anything: remove it from the registry rather than leaving a hole", site)
		}
	}
}

// processSpawnSites names, as file:function, every function in the named files
// whose body refers to a way to start a process.
func processSpawnSites(t *testing.T, names []string) map[string]bool {
	t.Helper()
	fset := token.NewFileSet()
	found := map[string]bool{}
	for _, name := range names {
		file, err := parser.ParseFile(fset, filepath.Join("../..", name), nil, 0)
		if err != nil {
			t.Fatalf("parse %s: %v", name, err)
		}
		ast.Inspect(file, func(n ast.Node) bool {
			fd, ok := n.(*ast.FuncDecl)
			if !ok || fd.Body == nil {
				return true
			}
			ast.Inspect(fd.Body, func(inner ast.Node) bool {
				if sel, ok := inner.(*ast.SelectorExpr); ok && startsAProcess(sel) {
					found[name+":"+fd.Name.Name] = true
				}
				return true
			})
			return true
		})
	}
	return found
}

// startsAProcess reports whether sel names a way to start a process:
// exec.Command and its variants, os.StartProcess or syscall.Exec.
func startsAProcess(sel *ast.SelectorExpr) bool {
	pkg, ok := sel.X.(*ast.Ident)
	if !ok {
		return false
	}
	return (pkg.Name == "exec" && strings.HasPrefix(sel.Sel.Name, "Command")) ||
		(pkg.Name == "os" && sel.Sel.Name == "StartProcess") ||
		(pkg.Name == "syscall" && sel.Sel.Name == "Exec")
}
