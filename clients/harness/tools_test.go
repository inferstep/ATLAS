package main

import (
	"fmt"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

// openWorkspace makes a workspace that holds note.txt.
func openWorkspace(t *testing.T, note string) (string, *os.Root) {
	t.Helper()
	folder := filepath.Join(t.TempDir(), "workspace")
	if err := os.Mkdir(folder, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(folder, "note.txt"), []byte(note), 0o600); err != nil {
		t.Fatal(err)
	}
	root, err := os.OpenRoot(folder)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { root.Close() })
	return folder, root
}

// must stops the test when a step of its setup failed.
func must(t *testing.T, err error) {
	t.Helper()
	if err != nil {
		t.Fatal(err)
	}
}

// call runs one tool with the arguments as the model writes them.
func call(t *testing.T, root *os.Root, tool, arguments string) (string, error) {
	t.Helper()
	args, err := parseArguments(arguments)
	if err != nil {
		t.Fatal(err)
	}
	result, err := runTool(root, tool, args)
	return result.text, err
}

func TestNoToolLeavesTheWorkspace(t *testing.T) {
	workspace, root := openWorkspace(t, "")
	outside := filepath.Join(filepath.Dir(workspace), "outside")
	must(t, os.Mkdir(outside, 0o755))
	must(t, os.WriteFile(filepath.Join(outside, "secret.txt"), []byte("secret"), 0o600))
	must(t, os.Symlink(outside, filepath.Join(workspace, "link")))
	must(t, os.Symlink(filepath.Join(outside, "secret.txt"), filepath.Join(workspace, "link.txt")))

	for _, path := range []string{"../outside/secret.txt", filepath.Join(outside, "secret.txt"), "link/secret.txt", "link.txt"} {
		for _, tool := range []string{readFile, writeFile, editFile, deleteFile} {
			if text, err := call(t, root, tool, fmt.Sprintf(`{"path":%q,"content":"x","old_str":"secret","new_str":"x"}`, path)); err == nil {
				t.Errorf("%s of %s succeeded: %s", tool, path, text)
			}
		}
	}
	for _, path := range []string{"..", outside, "link"} {
		if text, err := call(t, root, listFiles, fmt.Sprintf(`{"path":%q}`, path)); err == nil {
			t.Errorf("list_files of %s succeeded: %s", path, text)
		}
	}
	expectText(t, filepath.Join(outside, "secret.txt"), "secret")
}

func TestNoToolChangesAFileBehindASymlinkOrInGit(t *testing.T) {
	workspace, root := openWorkspace(t, "old")
	for _, folder := range []string{".git", ".GIT", "git~1", "GIT~1", "src/.git", "real"} {
		must(t, os.MkdirAll(filepath.Join(workspace, folder), 0o755))
		must(t, os.WriteFile(filepath.Join(workspace, folder, "file"), []byte("old"), 0o600))
	}
	must(t, os.Symlink("real", filepath.Join(workspace, "link")))
	must(t, os.Symlink("note.txt", filepath.Join(workspace, "link.txt")))

	paths := []string{".git/file", ".GIT/file", "git~1/file", "GIT~1/file", "src/.git/file", "real/../.git/file", "link/file", "link.txt"}
	for _, path := range paths {
		for _, tool := range []string{writeFile, editFile, deleteFile} {
			if _, err := call(t, root, tool, fmt.Sprintf(`{"path":%q,"content":"new","old_str":"old","new_str":"new"}`, path)); err == nil {
				t.Errorf("%s of %s succeeded", tool, path)
			}
		}
		expectText(t, filepath.Join(workspace, path), "old")
	}

	// Windows reads this name as .git. A test cannot make such a folder there, so the message shows the refusal.
	for _, tool := range []string{writeFile, editFile, deleteFile} {
		_, err := call(t, root, tool, `{"path":".git. /file","content":"new","old_str":"old","new_str":"new"}`)
		if err == nil || !strings.Contains(err.Error(), "is in the data of Git") {
			t.Errorf("%s of a second name of .git: %v", tool, err)
		}
	}

	// A name that only starts with .git is an ordinary name.
	if _, err := call(t, root, writeFile, `{"path":".github/new.yml","content":"x"}`); err != nil {
		t.Error(err)
	}
	// A symlink that stays in the workspace is readable.
	if text, err := call(t, root, readFile, `{"path":"link.txt"}`); text != "old" {
		t.Errorf("read_file of a symlink in the workspace: %q, %v", text, err)
	}
}

func TestAbsoluteSymlinkInTheWorkspaceIsRefused(t *testing.T) {
	workspace, root := openWorkspace(t, "note.txt")
	real := filepath.Join(workspace, "real")
	if err := os.Mkdir(real, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(real, "file.txt"), []byte("text"), 0o600); err != nil {
		t.Fatal(err)
	}
	if err := os.Symlink(filepath.Join(workspace, "note.txt"), filepath.Join(workspace, "abs.txt")); err != nil {
		t.Fatal(err)
	}
	if err := os.Symlink(real, filepath.Join(workspace, "abs")); err != nil {
		t.Fatal(err)
	}

	for _, path := range []string{"abs.txt", "abs/file.txt"} {
		if text, err := call(t, root, readFile, fmt.Sprintf(`{"path":%q}`, path)); err == nil {
			t.Errorf("read_file of %s succeeded: %s", path, text)
		}
	}
	if text, err := call(t, root, listFiles, `{"path":"abs"}`); err == nil {
		t.Errorf("list_files of abs succeeded: %s", text)
	}
}

func TestListFilesThroughARelativeSymlink(t *testing.T) {
	workspace, root := openWorkspace(t, "")
	os.Mkdir(filepath.Join(workspace, "real"), 0o755)
	os.WriteFile(filepath.Join(workspace, "real", "file.txt"), []byte("text"), 0o600)
	os.Symlink("real", filepath.Join(workspace, "link"))

	text, err := call(t, root, listFiles, `{"path":"link"}`)
	if err != nil || text != "file.txt\n" {
		t.Errorf("list_files through a relative symlink: %q, %v", text, err)
	}
}

func TestEditFile(t *testing.T) {
	tests := []struct {
		name, arguments, wantError, wantText string
	}{
		{"one occurrence", `{"path":"note.txt","old_str":"red","new_str":"$1"}`, "", "$1 blue blue"},
		{"each occurrence", `{"path":"note.txt","old_str":"blue","new_str":"green","replace_all":true}`, "", "red green green"},
		{"deletion of a text", `{"path":"note.txt","old_str":"red ","new_str":""}`, "", "blue blue"},
		{"absent", `{"path":"note.txt","old_str":"pink","new_str":"x"}`, "old_str is not in note.txt, so the file did not change", "red blue blue"},
		{"two occurrences", `{"path":"note.txt","old_str":"blue","new_str":"x"}`, "old_str occurs 2 times in note.txt, so the file did not change", "red blue blue"},
		{"empty old_str", `{"path":"note.txt","old_str":"","new_str":"x"}`, "the argument old_str or new_str is missing", "red blue blue"},
		{"no new_str", `{"path":"note.txt","old_str":"red"}`, "the argument old_str or new_str is missing", "red blue blue"},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			workspace, root := openWorkspace(t, "red blue blue")

			_, err := call(t, root, editFile, test.arguments)

			if gotError := fmt.Sprint(err); err != nil && gotError != test.wantError || err == nil && test.wantError != "" {
				t.Errorf("wrong error: %s", gotError)
			}
			expectText(t, filepath.Join(workspace, "note.txt"), test.wantText)
		})
	}
}

func TestEditKeepsTheFileMode(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("Windows does not have the Unix file mode")
	}
	workspace, root := openWorkspace(t, "old")
	script := filepath.Join(workspace, "note.txt")
	if err := os.Chmod(script, 0o750); err != nil {
		t.Fatal(err)
	}

	if _, err := call(t, root, editFile, `{"path":"note.txt","old_str":"old","new_str":"new"}`); err != nil {
		t.Fatal(err)
	}

	expectText(t, script, "new")
	info, err := os.Stat(script)
	if err != nil || info.Mode().Perm() != 0o750 {
		t.Errorf("wrong mode: %v, %v", info.Mode(), err)
	}
}

func TestWriteFile(t *testing.T) {
	workspace, root := openWorkspace(t, "a long old text")

	if _, err := call(t, root, writeFile, `{"path":"note.txt","content":"new"}`); err != nil {
		t.Error(err)
	}
	if _, err := call(t, root, writeFile, `{"path":"new/folder/a.txt","content":"text"}`); err != nil {
		t.Error(err)
	}
	if _, err := call(t, root, writeFile, `{"path":"note.txt"}`); err == nil {
		t.Error("a write without content succeeded")
	}

	expectText(t, filepath.Join(workspace, "note.txt"), "new")
	expectText(t, filepath.Join(workspace, "new/folder/a.txt"), "text")
}

func TestResultHoldsTheTextBeforeTheChange(t *testing.T) {
	atLimit := strings.Repeat("x", maxBeforeBytes)
	tests := []struct {
		name, note, tool, arguments, wantText string
		wantBefore                            any // nil when the result has no old text.
	}{
		{"write", "old\r\n", writeFile, `{"path":"note.txt","content":"new"}`, "new", "old\r\n"},
		{"write of a new file", "old", writeFile, `{"path":"folder/new.txt","content":"new"}`, "new", ""},
		{"edit", "red blue", editFile, `{"path":"note.txt","old_str":"red","new_str":"green"}`, "green blue", "red blue"},
		{"file at the limit", atLimit, writeFile, `{"path":"note.txt","content":"new"}`, "new", atLimit},
		{"file above the limit", atLimit + "x", writeFile, `{"path":"note.txt","content":"new"}`, "new", nil},
		{"file that is not UTF-8", "caf\xe9", writeFile, `{"path":"note.txt","content":"new"}`, "new", nil},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			_, root := openWorkspace(t, test.note)
			args, err := parseArguments(test.arguments)
			if err != nil {
				t.Fatal(err)
			}

			result, err := runTool(root, test.tool, args)

			if err != nil {
				t.Fatal(err)
			}
			if result.data["before"] != test.wantBefore {
				t.Errorf("wrong old text: %.40q, want %.40q", result.data["before"], test.wantBefore)
			}
			changed, err := root.ReadFile(args.Path)
			if err != nil || string(changed) != test.wantText {
				t.Errorf("wrong new text: %.40q, %v", changed, err)
			}
		})
	}
}

// This test needs a normal user, because root can read each file.
func TestWriteChangesAFileThatItCannotRead(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("os.Chmod cannot take away the read permission on Windows")
	}
	workspace, root := openWorkspace(t, "old")
	note := filepath.Join(workspace, "note.txt")
	if err := os.Chmod(note, 0o200); err != nil {
		t.Fatal(err)
	}
	content := "new"

	result, err := runTool(root, writeFile, arguments{Path: "note.txt", Content: &content})

	if before, isPresent := result.data["before"]; err != nil || isPresent {
		t.Errorf("wrong result: old text %v, error %v", before, err)
	}
	if err := os.Chmod(note, 0o600); err != nil {
		t.Fatal(err)
	}
	expectText(t, note, "new")
}

func TestDeleteFileDeletesNoFolder(t *testing.T) {
	workspace, root := openWorkspace(t, "")
	os.Mkdir(filepath.Join(workspace, "empty"), 0o755)

	if _, err := call(t, root, deleteFile, `{"path":"empty"}`); fmt.Sprint(err) != "empty is not a file" {
		t.Errorf("wrong error: %v", err)
	}
	if _, err := call(t, root, deleteFile, `{"path":"note.txt"}`); err != nil {
		t.Error(err)
	}
	expectNoFile(t, filepath.Join(workspace, "note.txt"))
}

func TestReadFileTellsWhenItCutsTheText(t *testing.T) {
	_, root := openWorkspace(t, strings.Repeat("x", maxReadBytes)+"yz")

	text, err := call(t, root, readFile, `{"path":"note.txt"}`)

	want := strings.Repeat("x", maxReadBytes) + "\n[The text is cut after 65536 bytes. The file has 65538 bytes.]"
	if err != nil || text != want {
		t.Errorf("wrong end of the text: %q, %v", text[len(text)-80:], err)
	}
}

func TestListFiles(t *testing.T) {
	workspace, root := openWorkspace(t, "")
	os.Mkdir(filepath.Join(workspace, "src"), 0o755)

	if text, err := call(t, root, listFiles, `{}`); text != "note.txt\nsrc/\n" {
		t.Errorf("wrong list of the workspace: %q, %v", text, err)
	}
	if text, err := call(t, root, listFiles, `{"path":"src"}`); text != "The folder is empty.\n" {
		t.Errorf("wrong list of an empty folder: %q, %v", text, err)
	}
	if _, err := call(t, root, listFiles, `{"path":"note.txt"}`); fmt.Sprint(err) != "note.txt is not a folder" {
		t.Errorf("wrong error for a file: %v", err)
	}

	for i := range maxListEntries + 1 {
		os.WriteFile(filepath.Join(workspace, "src", fmt.Sprintf("%04d", i)), nil, 0o600)
	}
	text, err := call(t, root, listFiles, `{"path":"src"}`)
	if err != nil || !strings.HasSuffix(text, "0499\n[The list is cut after 500 entries. The folder has 501 entries.]\n") {
		t.Errorf("wrong end of a cut list: %q, %v", text[len(text)-80:], err)
	}
}

func TestUnknownTool(t *testing.T) {
	_, root := openWorkspace(t, "")
	if _, err := call(t, root, "run_command", `{"path":"note.txt"}`); fmt.Sprint(err) != `there is no tool with the name "run_command"` {
		t.Errorf("wrong error: %v", err)
	}
}
