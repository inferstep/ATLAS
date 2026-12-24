// What the output channel shows for the saved turns and for the test chat. A
// shell script in a temporary folder stands in for the `atlas` command.

import { existsSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

// The settings of the extension, and the text that the user types in the input box.
const editor = vi.hoisted(() => ({ settings: {} as Record<string, string>, typed: undefined as string | undefined }));

vi.mock('vscode', () => ({
	window: { showInputBox: () => Promise.resolve(editor.typed) },
	workspace: { getConfiguration: () => ({ get: (key: string, fallback: string) => editor.settings[key] ?? fallback }) },
}));

import type { OutputChannel } from 'vscode';
import { sendTestMessage, showSavedTurns } from '../src/ui/debugView';

let folder: string;
let shown: string;

const channel = {
	show: () => undefined,
	append: (text: string) => { shown += text; },
	appendLine: (line: string) => { shown += `${line}\n`; },
} as unknown as OutputChannel;

beforeEach(() => {
	folder = realpathSync(mkdtempSync(join(tmpdir(), 'atlas-debug-view-')));
	shown = '';
	editor.settings = { installationFolder: folder, proxyUrl: 'http://127.0.0.1:1234' };
	editor.typed = undefined;
	vi.stubEnv('PATH', `${folder}:/usr/bin:/bin`);
});

afterEach(() => {
	vi.unstubAllEnvs();
	rmSync(folder, { recursive: true });
});

/** Writes the shell script `script` as the `atlas` command. It runs in `folder`. */
function writeAtlas(script: string): void {
	writeFileSync(join(folder, 'atlas'), `#!/bin/sh\n${script}\n`, { mode: 0o755 });
}

describe('the saved turns', () => {
	it('are the output of atlas record with no change', async () => {
		writeAtlas('echo "arguments: $*"; echo; echo "  stage  route  ok, 3 ms"');

		await showSavedTurns(channel);

		expect(shown).toBe('arguments: record\n\n  stage  route  ok, 3 ms\n');
	});

	it('are one line of standard error for an unknown format version', async () => {
		writeAtlas('echo "atlas record: record:1: the line is not in format version 1." >&2; exit 1');

		await showSavedTurns(channel);

		expect(shown).toBe('atlas record: record:1: the line is not in format version 1.\n');
	});
});

describe('the test chat', () => {
	it('shows the message, the tool calls, the tool results, the reply and the saved turn', async () => {
		editor.typed = 'List the files';
		writeAtlas(`
			if [ "$1" = record ]; then echo "saved turn for $*"; exit; fi
			echo "$*|$ATLAS_PROXY_URL|$(cat)" > started
			cat <<'JSON'
{"reply": "There is one file.", "turn_id": "-t1", "messages": [
	{"role": "user", "content": "List the files"},
	{"role": "assistant", "content": null, "tool_calls": [
		{"function": {"name": "list_directory", "arguments": "{}"}},
		{"function": {"name": "read_file", "arguments": "{\\"path\\": \\"a\\"}"}}]},
	{"role": "tool", "content": "[a]"},
	{"role": "tool", "content": "text of a"},
	{"role": "assistant", "content": "There is one file."}]}
JSON`);

		await sendTestMessage(channel);

		expect(readFileSync(join(folder, 'started'), 'utf8')).toBe('chat --json|http://127.0.0.1:1234|List the files\n');
		expect(shown).toBe(
			'The message went to the endpoint. The reply and the saved turn come here.\n' +
			'Message: List the files\n' +
			'Tool call: list_directory {}\n' +
			'Tool call: read_file {"path": "a"}\n' +
			'Tool result: [a]\n' +
			'Tool result: text of a\n' +
			'Reply: There is one file.\n' +
			'saved turn for record --turn=-t1\n',
		);
	});

	it('says at once that the message went to the endpoint', async () => {
		editor.typed = 'hello';
		writeAtlas('while [ ! -e go ]; do sleep 0.05; done; echo "atlas chat: stopped" >&2; exit 1');

		const chat = sendTestMessage(channel);
		await vi.waitFor(() => expect(shown).toBe('The message went to the endpoint. The reply and the saved turn come here.\n'));
		writeFileSync(join(folder, 'go'), '');
		await chat;

		expect(shown).toBe('The message went to the endpoint. The reply and the saved turn come here.\natlas chat: stopped\n');
	});

	it.each([undefined, '', '  '])('starts nothing for the input %j', async (typed) => {
		editor.typed = typed;
		writeAtlas('touch started');

		await sendTestMessage(channel);

		expect(shown).toBe('');
		expect(existsSync(join(folder, 'started'))).toBe(false);
	});

	it('cuts a tool line to 200 characters and keeps the reply whole', async () => {
		editor.typed = 'hello';
		const long = '😀'.repeat(300);
		writeAtlas(`cat <<'JSON'
{"reply": "${long}", "turn_id": null, "messages": [
	{"role": "assistant", "tool_calls": [{"function": {"name": "f", "arguments": "${long}"}}]},
	{"role": "tool", "content": "${long}"}]}
JSON`);

		await sendTestMessage(channel);

		// "Tool call: f " has 13 characters, "Tool result: " has 13, and the last character is the mark of the cut.
		expect(shown).toContain(`\nTool call: f ${'😀'.repeat(186)}…\nTool result: ${'😀'.repeat(186)}…\nReply: ${long}\n`);
	});

	it('looks for the saved turn again until the endpoint has saved it', async () => {
		editor.typed = 'hello';
		writeAtlas(`
			if [ "$1" = chat ]; then echo '{"reply": "Hi", "turn_id": "t1", "messages": []}'; exit; fi
			if [ -e tried ]; then echo "the saved turn"; exit; fi
			touch tried; echo "There is no saved turn." >&2; exit 1`);

		await sendTestMessage(channel);

		expect(shown).toMatch(/Reply: Hi\nthe saved turn\n$/);
	});

	it('says that the turn is not saved when the wait ends', async () => {
		editor.typed = 'hello';
		writeAtlas(`
			if [ "$1" = chat ]; then echo '{"reply": "Hi", "turn_id": "t1", "messages": []}'; exit; fi
			echo "There is no saved turn." >&2; exit 1`);

		await sendTestMessage(channel, 100);

		expect(shown).toMatch(/Reply: Hi\nTurn t1 is not saved after 0.1 s. There is no saved turn.\n$/);
	});

	it('says that the endpoint gave no turn ID', async () => {
		editor.typed = 'hello';
		writeAtlas(`echo '{"reply": "Hi", "turn_id": null, "messages": []}'`);

		await sendTestMessage(channel);

		expect(shown).toMatch(/Reply: Hi\nThe endpoint gave no turn ID, so the saved turn cannot be shown.\n$/);
	});

	it.each(['not JSON', 'null', '[]', '{"reply": "Hi"}', '{"reply": null, "messages": []}'])('gives one line for the output %s', async (output) => {
		editor.typed = 'hello';
		writeAtlas(`echo '${output}'`);

		await sendTestMessage(channel);

		expect(shown).toBe(
			'The message went to the endpoint. The reply and the saved turn come here.\n' +
			'The output of atlas chat is not the JSON of atlas chat --json.\n',
		);
	});
});
