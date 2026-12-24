// The chat view: a task with a stand-in for the harness program, and what the view
// makes of each event of a task.

import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

// The lines the view writes to its output channel.
const logged = vi.hoisted(() => ({ lines: [] as string[] }));
/** The open folders of the window. */
const workspace = vi.hoisted(() => ({ folders: undefined as unknown }));
/** The buttons of each native notification. */
const notifications = vi.hoisted(() => ({ buttons: [] as string[][] }));

vi.mock('vscode', () => ({
	window: {
		createOutputChannel: () => ({ appendLine: (line: string) => logged.lines.push(line) }),
		showInformationMessage: (_text: string, ...buttons: string[]) => {
			notifications.buttons.push(buttons);
			return Promise.resolve(undefined);
		},
	},
	workspace: {
		getConfiguration: () => ({ get: (_key: string, fallback: unknown) => fallback }),
		get workspaceFolders() {
			return workspace.folders;
		},
	},
}));

import type { Uri } from 'vscode';
import { doneOutcome } from '../src/session/doneOutcome';
import { predictEdit } from '../src/session/editPreview';
import { ChatViewProvider } from '../src/ui/chatView';
import { DiffProvider } from '../src/ui/diffProvider';

// What the chat view makes of each event of a turn's stream. dispatch and the
// parts it hands work to are private, so the tests reach them through this type.
interface ViewInternals {
	view: { webview: { postMessage(message: unknown): Promise<boolean> } };
	runTurn(text: string): Promise<void>;
	newConversation(): Promise<void>;
	transcript: unknown[];
	turns: { busy: boolean };
	dispatch(type: string, data: unknown, harness: unknown): Promise<void>;
	readLocalFile(target: string): Promise<string | undefined>;
	permissions: { handleRequest(harness: unknown, payload: unknown): void };
	promptPrediction: unknown;
	appliedDiffs: Map<number, unknown>;
}

/** A chat view whose webview is a list: each message the view posts lands in `posted`. */
function chatWithPosts(extensionFolder = ''): { chat: ViewInternals; posted: unknown[] } {
	const chat = new ChatViewProvider({ fsPath: extensionFolder } as Uri, new DiffProvider()) as unknown as ViewInternals;
	const posted: unknown[] = [];
	chat.view = {
		webview: {
			postMessage: (message) => {
				posted.push(message);
				return Promise.resolve(true);
			},
		},
	};
	return { chat, posted };
}

describe('a task', () => {
	let folder: string;

	beforeEach(() => {
		folder = mkdtempSync(join(tmpdir(), 'atlas-chat-'));
		mkdirSync(join(folder, 'bin'));
		vi.stubEnv('ATLAS_API_KEY', 'secret-key');
		logged.lines = [];
	});

	afterEach(() => {
		vi.unstubAllEnvs();
		workspace.folders = undefined;
		rmSync(folder, { recursive: true });
	});

	it('runs the program of the extension folder in the first folder of the window', async () => {
		workspace.folders = [{ uri: { scheme: 'file', fsPath: '/work/first' } }, { uri: { scheme: 'file', fsPath: '/work/second' } }];
		// The program answers with the task line that it got.
		writeFileSync(join(folder, 'bin', 'atlas-harness'), `#!/bin/sh
			read -r task
			echo '{"type":"future_event","data":'"$task"'}'
			echo '{"type":"done","data":{"status":"completed","summary":""}}'`, { mode: 0o755 });
		const { chat } = chatWithPosts(folder);

		await chat.runTurn('hello');

		expect(logged.lines[0]).toContain('/work/first');
		expect(chat.transcript).toEqual([
			{ type: 'userMessage', text: 'hello' },
			{ type: 'doneSummary', ...doneOutcome({ status: 'completed' }) },
			{ type: 'turnDone' },
		]);
		expect(JSON.stringify([chat.transcript, logged.lines])).not.toContain('secret-key');
		expect(chat.turns.busy).toBe(false);
	});

	it.each([
		['no folder', undefined],
		['a folder that is not on disk', [{ uri: { scheme: 'memfs', fsPath: '/work' } }]],
	])('starts no program in a window with %s', async (_name, folders) => {
		workspace.folders = folders;
		const { chat } = chatWithPosts(folder);

		await chat.runTurn('hello');

		expect(chat.transcript).toEqual([
			{ type: 'userMessage', text: 'hello' },
			{ type: 'turnError', message: 'The chat needs an open folder on disk. Open a folder, then send the message again.' },
		]);
		expect(chat.turns.busy).toBe(false);
	});

	it('leaves nothing in a new conversation that starts while the task runs', async () => {
		workspace.folders = [{ uri: { scheme: 'file', fsPath: '/work/first' } }];
		// The program sends its last text after the stop.
		writeFileSync(join(folder, 'bin', 'atlas-harness'), `#!/bin/sh
			while read -r line; do :; done
			echo '{"type":"text","data":{"content":"late text"}}'
			echo '{"type":"done","data":{"status":"stopped","summary":""}}'`, { mode: 0o755 });
		const { chat, posted } = chatWithPosts(folder);
		const oldTask = chat.runTurn('old message');

		await chat.newConversation();
		await oldTask;

		expect(chat.transcript).toEqual([]);
		expect(posted.at(-1)).toEqual({ type: 'reset' });

		writeFileSync(join(folder, 'bin', 'atlas-harness'), `#!/bin/sh
			read -r task
			echo '{"type":"future_event","data":'"$task"'}'
			echo '{"type":"done","data":{"status":"completed","summary":""}}'`, { mode: 0o755 });
		await chat.runTurn('new message');
		expect(logged.lines[0]).toContain('new message');
		expect(logged.lines[0]).not.toContain('old message');
		expect(logged.lines[0]).not.toContain('late text');
	});
});

describe('the buttons of a permission prompt', () => {
	it.each([
		['write_file', false, ['View Diff', 'Allow Once', 'Allow for Session', 'Deny']],
		['delete_file', true, ['Allow Once', 'Deny']],
	])('for %s', async (tool, oneTimeOnly, buttons) => {
		const { chat, posted } = chatWithPosts();
		chat.readLocalFile = async () => 'old\n';
		notifications.buttons = [];
		const request = { tool_name: tool, args: { path: 'a.py', content: 'new\n' }, message: 'Allow it?', tool_call_id: 'permission-1' };

		await chat.dispatch('permission_request', request, undefined);

		expect(posted).toMatchObject([{ type: 'permissionPrompt', tool, oneTimeOnly }]);
		expect(notifications.buttons).toEqual([buttons]);
	});
});

/** An event's type and data, and the messages the view posts for it. */
type EventRow = [type: string, data: unknown, messages: unknown[]];

describe('what the chat view posts for each event of the stream', () => {
	it.each<EventRow>([
		['text', { content: 'hi' }, [{ type: 'assistantDelta', text: 'hi' }]],
		['text', {}, []],
		['reasoning_token', { text: 'r' }, [{ type: 'reasoningDelta', text: 'r' }]],
		['error', { error: 'boom' }, [{ type: 'turnError', message: 'boom' }]],
		['error', {}, [{ type: 'turnError', message: 'unknown stream error' }]],
		['done', { status: 'completed' }, [{ type: 'doneSummary', ...doneOutcome({ status: 'completed' }) }]],
	])('%s %j', async (type, data, messages) => {
		const { chat, posted } = chatWithPosts();
		logged.lines = [];
		await chat.dispatch(type, data, undefined);
		expect(posted).toEqual(messages);
		expect(logged.lines).toEqual([]);
	});

	it('logs an event type it does not know, and posts nothing', async () => {
		const { chat, posted } = chatWithPosts();
		logged.lines = [];
		await chat.dispatch('future_event', { x: 1 }, undefined);
		expect(posted).toEqual([]);
		expect(logged.lines).toHaveLength(1);
		expect(logged.lines[0]).toContain("unhandled event 'future_event'");
	});

	it('a successful call offers the exact change, also with no permission prompt', async () => {
		const { chat, posted } = chatWithPosts();
		const args = { path: 'a.py', content: 'after' };

		await chat.dispatch('tool_call', { name: 'write_file', args }, undefined);
		await chat.dispatch('tool_result', { tool: 'write_file', success: true, data: { summary: 'wrote a.py', before: 'before' } }, undefined);

		expect(posted).toEqual([
			{ type: 'toolCall', name: 'write_file', detail: JSON.stringify(args) },
			{ type: 'toolResult', tool: 'write_file', success: true, error: undefined, diffId: 1, summary: 'wrote a.py' },
		]);
		expect(chat.appliedDiffs.get(1)).toMatchObject({ tool: 'write_file', change: { path: 'a.py', left: 'before', right: 'after' } });
	});

	it('a new file has an empty old text', async () => {
		const { chat } = chatWithPosts();

		await chat.dispatch('tool_call', { name: 'write_file', args: { path: 'new.py', content: 'text' } }, undefined);
		await chat.dispatch('tool_result', { tool: 'write_file', success: true, data: { summary: 'wrote new.py', before: '' } }, undefined);

		expect(chat.appliedDiffs.get(1)).toMatchObject({ change: { path: 'new.py', left: '', right: 'text' } });
	});

	it('two edits of one file in one reply give two changes', async () => {
		const { chat } = chatWithPosts();

		await chat.dispatch('tool_call', { name: 'edit_file', args: { path: 'a.py', old_str: 'one', new_str: '1' } }, undefined);
		await chat.dispatch('tool_result', { tool: 'edit_file', success: true, data: { summary: 'changed', before: 'one two' } }, undefined);
		await chat.dispatch('tool_call', { name: 'edit_file', args: { path: 'a.py', old_str: 'two', new_str: '2' } }, undefined);
		await chat.dispatch('tool_result', { tool: 'edit_file', success: true, data: { summary: 'changed', before: '1 two' } }, undefined);

		expect(chat.appliedDiffs.get(1)).toMatchObject({ change: { left: 'one two', right: '1 two' } });
		expect(chat.appliedDiffs.get(2)).toMatchObject({ change: { left: '1 two', right: '1 2' } });
	});

	it('a result without the old text offers no change', async () => {
		const { chat, posted } = chatWithPosts();

		await chat.dispatch('tool_call', { name: 'write_file', args: { path: 'a.py', content: 'x' } }, undefined);
		await chat.dispatch('tool_result', { tool: 'write_file', success: true, data: { summary: 'wrote a.py' } }, undefined);

		expect(posted[1]).toEqual({ type: 'toolResult', tool: 'write_file', success: true, summary: 'wrote a.py' });
		expect(chat.appliedDiffs.size).toBe(0);
	});

	it('a permission prompt opens only once the file it would change has been read', async () => {
		const { chat } = chatWithPosts();
		let finishRead: (text: string) => void = () => {};
		chat.readLocalFile = () => new Promise((resolve) => { finishRead = resolve; });
		let prompted = 0;
		chat.permissions = { handleRequest: () => { prompted += 1; } };
		let handled = false;

		const dispatched = chat.dispatch('permission_request', { tool_name: 'write_file', args: { path: 'a.py', content: 'x' } }, 'the harness')
			.then(() => { handled = true; });
		await new Promise((resolve) => setTimeout(resolve, 0));
		expect(handled).toBe(false);
		expect(prompted).toBe(0);
		finishRead('old');
		await dispatched;

		expect(prompted).toBe(1);
	});

	it('a failed tool result offers no diff and no summary', async () => {
		const { chat, posted } = chatWithPosts();

		await chat.dispatch('tool_call', { name: 'write_file', args: { path: 'a.py', content: 'x' } }, undefined);
		const failed = { tool: 'write_file', success: false, error: 'refused', data: { summary: 'half written', before: 'before' } };
		await chat.dispatch('tool_result', failed, undefined);

		expect(posted[1]).toEqual({ type: 'toolResult', tool: 'write_file', success: false, error: 'refused' });
	});

	it('a permission prompt sees the predicted edit, which is cleared after', async () => {
		const { chat } = chatWithPosts();
		chat.readLocalFile = async () => 'old\n';
		const seen: unknown[] = [];
		chat.permissions = {
			handleRequest: (harness, payload) => { seen.push([harness, payload, chat.promptPrediction]); },
		};
		const payload = { tool_name: 'write_file', args: { path: 'a.py', content: 'new\n' } };

		await chat.dispatch('permission_request', payload, 'the harness');

		expect(seen).toEqual([['the harness', payload, predictEdit('write_file', payload.args, 'old\n')]]);
		expect(chat.promptPrediction).toBeUndefined();
	});

	it('a denied permission posts a note', async () => {
		const { chat, posted } = chatWithPosts();

		await chat.dispatch('permission_denied', { tool: 'write_file' }, undefined);

		expect(posted).toEqual([{ type: 'note', text: "Permission denied for 'write_file'." }]);
	});
});
