package main

import (
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestPermissionRule(t *testing.T) {
	asks := map[string]map[string]bool{
		"default":      {listFiles: false, readFile: false, writeFile: true, editFile: true, deleteFile: true},
		"accept-edits": {listFiles: false, readFile: false, writeFile: false, editFile: false, deleteFile: true},
		"yolo":         {listFiles: false, readFile: false, writeFile: false, editFile: false, deleteFile: false},
		"unknown":      {listFiles: false, readFile: false, writeFile: true, editFile: true, deleteFile: true},
	}
	for mode, tools := range asks {
		for tool, want := range tools {
			if got := needsAnswer(mode, tool, nil); got != want {
				t.Errorf("mode %s, tool %s: asks = %v, want %v", mode, tool, got, want)
			}
		}
	}
}

const (
	writeCall    = `{"type":"tool_call","data":{"args":{"path":"a.txt","content":"new"},"name":"write_file","turn":%d}}`
	writeRequest = `{"type":"permission_request","data":{"args":{"path":"a.txt","content":"new"},"message":"Allow write_file for a.txt?","tool_call_id":"permission-%d","tool_name":"write_file"}}`
	newResult    = `{"type":"tool_result","data":{"data":{"before":"","summary":"Wrote a.txt (3 bytes)."},"success":true,"tool":"write_file"}}`
	secondResult = `{"type":"tool_result","data":{"data":{"before":"new","summary":"Wrote a.txt (3 bytes)."},"success":true,"tool":"write_file"}}`
	deniedEvent  = `{"type":"permission_denied","data":{"tool":"write_file"}}`
	deniedResult = `{"type":"tool_result","data":{"error":"the user denied this call","success":false,"tool":"write_file"}}`
	doneText     = `{"type":"text","data":{"content":"Done."}}`
	doneEvent    = `{"type":"done","data":{"status":"completed","summary":""}}`
)

func TestAnswerForOneCallPermitsOneCall(t *testing.T) {
	workspace := t.TempDir()
	write := callReply("write_file", `{"path":"a.txt","content":"new"}`)
	address, _ := startEndpoint(t, write, write, doneReply)

	p := startProgram(t, address, taskLine(workspace, "default"))
	p.expect(fmt.Sprintf(writeCall, 1), fmt.Sprintf(writeRequest, 1))
	expectNoFile(t, filepath.Join(workspace, "a.txt"))
	p.write(`{"tool_call_id":"permission-1","decision":"allow","scope":"once"}`)
	p.expect(newResult, fmt.Sprintf(writeCall, 2), fmt.Sprintf(writeRequest, 2))
	expectText(t, filepath.Join(workspace, "a.txt"), "new")
	p.write(`{"tool_call_id":"permission-2","decision":"allow","scope":"once"}`)
	p.expect(secondResult, doneText, doneEvent)
}

func TestAnswerForTheSessionPermitsTheToolUntilTheEnd(t *testing.T) {
	write := callReply("write_file", `{"path":"a.txt","content":"new"}`)
	address, _ := startEndpoint(t, write, write, doneReply)

	p := startProgram(t, address, taskLine(t.TempDir(), "default"))
	p.expect(fmt.Sprintf(writeCall, 1), fmt.Sprintf(writeRequest, 1))
	p.write(`{"tool_call_id":"permission-1","decision":"allow","scope":"session"}`)
	p.expect(newResult, fmt.Sprintf(writeCall, 2), secondResult, doneText, doneEvent)
}

func TestToolOfTheSessionDoesNotAsk(t *testing.T) {
	address, _ := startEndpoint(t, callReply("write_file", `{"path":"a.txt","content":"new"}`), doneReply)

	p := startProgram(t, address, fmt.Sprintf(
		`{"message":"Go.","working_dir":%q,"mode":"default","session_allowed_tools":["write_file"]}`, t.TempDir()))
	p.expect(fmt.Sprintf(writeCall, 1), newResult, doneText, doneEvent)
}

func TestDeletionAsksEachTime(t *testing.T) {
	for _, mode := range []string{"default", "accept-edits"} {
		t.Run(mode, func(t *testing.T) {
			workspace, err := filepath.EvalSymlinks(t.TempDir())
			if err != nil {
				t.Fatal(err)
			}
			os.WriteFile(filepath.Join(workspace, "a.txt"), nil, 0o600)
			os.WriteFile(filepath.Join(workspace, "b.txt"), nil, 0o600)
			address, _ := startEndpoint(t, callReply("delete_file", `{"path":"a.txt"}`), callReply("delete_file", `{"path":"b.txt"}`), doneReply)

			p := startProgram(t, address, fmt.Sprintf(
				`{"message":"Go.","working_dir":%q,"mode":%q,"session_allowed_tools":["delete_file"]}`, workspace, mode))
			p.expect(
				`{"type":"tool_call","data":{"args":{"path":"a.txt"},"name":"delete_file","turn":1}}`,
				fmt.Sprintf(`{"type":"permission_request","data":{"args":{"path":"a.txt"},"canonical_path":%q,"message":"Allow delete_file for a.txt?",`+
					`"one_time_only":true,"tool_call_id":"permission-1","tool_name":"delete_file"}}`, filepath.Join(workspace, "a.txt")),
			)
			p.write(`{"tool_call_id":"permission-1","decision":"allow","scope":"session"}`)
			p.expect(
				`{"type":"tool_result","data":{"data":{"summary":"Deleted a.txt."},"success":true,"tool":"delete_file"}}`,
				`{"type":"tool_call","data":{"args":{"path":"b.txt"},"name":"delete_file","turn":2}}`,
				fmt.Sprintf(`{"type":"permission_request","data":{"args":{"path":"b.txt"},"canonical_path":%q,"message":"Allow delete_file for b.txt?",`+
					`"one_time_only":true,"tool_call_id":"permission-2","tool_name":"delete_file"}}`, filepath.Join(workspace, "b.txt")),
			)
			expectNoFile(t, filepath.Join(workspace, "a.txt"))
			expectText(t, filepath.Join(workspace, "b.txt"), "")
		})
	}
}

func TestDeniedCallChangesNothingAndTheTaskContinues(t *testing.T) {
	workspace := t.TempDir()
	address, requests := startEndpoint(t, callReply("write_file", `{"path":"a.txt","content":"new"}`), doneReply)

	p := startProgram(t, address, taskLine(workspace, "default"))
	p.expect(fmt.Sprintf(writeCall, 1), fmt.Sprintf(writeRequest, 1))
	p.write(`{"tool_call_id":"permission-1","decision":"deny","scope":"once"}`)
	p.expect(deniedEvent, deniedResult, doneText, doneEvent)

	expectNoFile(t, filepath.Join(workspace, "a.txt"))
	<-requests
	if second := <-requests; !strings.Contains(second, `{"role":"tool","content":"Error: the user denied this call","tool_call_id":"call-1"}`) {
		t.Errorf("the model does not get the denial: %s", second)
	}
}

func TestAnswerWithADifferentIDPermitsNothing(t *testing.T) {
	workspace := t.TempDir()
	address, _ := startEndpoint(t, callReply("write_file", `{"path":"a.txt","content":"new"}`), doneReply)

	p := startProgram(t, address, taskLine(workspace, "default"))
	p.expect(fmt.Sprintf(writeCall, 1), fmt.Sprintf(writeRequest, 1))
	p.write(`{"tool_call_id":"call-1","decision":"allow","scope":"session"}`)
	p.write(`{"tool_call_id":"permission-1","decision":"deny","scope":"once"}`)
	p.expect(deniedEvent, deniedResult, doneText, doneEvent)
	expectNoFile(t, filepath.Join(workspace, "a.txt"))
}

func TestCallThatNoModePermitsAsksNothing(t *testing.T) {
	for _, mode := range []string{"default", "accept-edits", "yolo"} {
		address, _ := startEndpoint(t, callReply("write_file", `{"path":".git/config","content":"new"}`), doneReply)

		p := startProgram(t, address, taskLine(t.TempDir(), mode))
		p.expect(
			`{"type":"tool_call","data":{"args":{"path":".git/config","content":"new"},"name":"write_file","turn":1}}`,
			`{"type":"tool_result","data":{"error":".git/config is in the data of Git, and no tool changes that data","success":false,"tool":"write_file"}}`,
			doneText, doneEvent,
		)
	}
}
