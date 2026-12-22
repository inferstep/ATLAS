// The chat view: a turn with the production client, and what the view makes of
// each event of a turn's stream.

import { describe, expect, it, vi } from 'vitest';

// The lines the view writes to its output channel.
const logged = vi.hoisted(() => ({ lines: [] as string[] }));

vi.mock('vscode', () => ({
	window: { createOutputChannel: () => ({ appendLine: (line: string) => logged.lines.push(line) }) },
	workspace: { getConfiguration: () => ({ get: (_key: string, fallback: unknown) => fallback }) },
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
	transcript: unknown[];
	turns: { busy: boolean };
	dispatch(type: string, data: unknown, client: unknown): Promise<void>;
	readLocalFile(target: string): Promise<string | undefined>;
	permissions: {
		handleRequest(client: unknown, sessionId: string, payload: unknown): void;
		handleDenied(tool: string): void;
	};
	promptPrediction: unknown;
	snapshots: Map<string, { path: string; before: string | undefined }[]>;
}

/** A chat view whose webview is a list: each message the view posts lands in `posted`. */
function chatWithPosts(): { chat: ViewInternals; posted: unknown[] } {
	const chat = new ChatViewProvider(undefined as unknown as Uri, new DiffProvider()) as unknown as ViewInternals;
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

describe('a turn with the production client', () => {
	it('ends at once with the text that the chat comes back with the new harness', async () => {
		const { chat } = chatWithPosts();

		await chat.runTurn('hello');

		expect(chat.transcript).toEqual([
			{ type: 'userMessage', text: 'hello' },
			{
				type: 'turnError',
				message:
					'This build has no chat, because ATLAS 4.0 removed the 3.x agent loop. The chat comes back with the new harness.',
			},
			{ type: 'turnDone' },
		]);
		expect(chat.turns.busy).toBe(false);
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

	it('snapshots an edit target at its tool call, and its result offers the applied diff', async () => {
		const { chat, posted } = chatWithPosts();
		const files: Record<string, string> = { 'a.py': 'before' };
		chat.readLocalFile = async (target) => files[target];
		const args = { path: 'a.py', content: 'after' };

		await chat.dispatch('tool_call', { name: 'write_file', args }, undefined);
		files['a.py'] = 'after';
		await chat.dispatch('tool_result', { tool: 'write_file', success: true, data: { summary: 'wrote a.py' } }, undefined);

		expect(posted).toEqual([
			{ type: 'toolCall', name: 'write_file', detail: JSON.stringify(args) },
			{ type: 'toolResult', tool: 'write_file', success: true, error: undefined, diffId: 1, summary: 'wrote a.py' },
		]);
	});

	// The turn loop awaits dispatch for each event, so the next event is read
	// only once this one is handled. A read of a local file the test holds
	// open shows whether dispatch waits for it.
	it('a tool call is handled only once its target has been read', async () => {
		const { chat } = chatWithPosts();
		let finishRead: (text: string) => void = () => {};
		chat.readLocalFile = () => new Promise((resolve) => { finishRead = resolve; });
		let handled = false;

		const dispatched = chat.dispatch('tool_call', { name: 'write_file', args: { path: 'a.py', content: 'x' } }, undefined)
			.then(() => { handled = true; });
		await new Promise((resolve) => setTimeout(resolve, 0));
		expect(handled).toBe(false);
		finishRead('before');
		await dispatched;

		expect(chat.snapshots.get('write_file')).toEqual([{ path: 'a.py', before: 'before' }]);
	});

	it('a permission prompt opens only once the file it would change has been read', async () => {
		const { chat } = chatWithPosts();
		let finishRead: (text: string) => void = () => {};
		chat.readLocalFile = () => new Promise((resolve) => { finishRead = resolve; });
		let prompted = 0;
		chat.permissions = { handleRequest: () => { prompted += 1; }, handleDenied: () => {} };
		let handled = false;

		const dispatched = chat.dispatch('permission_request', { tool_name: 'write_file', args: { path: 'a.py', content: 'x' } }, 'the client')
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
		chat.readLocalFile = async () => 'before';

		await chat.dispatch('tool_call', { name: 'write_file', args: { path: 'a.py', content: 'x' } }, undefined);
		const failed = { tool: 'write_file', success: false, error: 'refused', data: { summary: 'half written' } };
		await chat.dispatch('tool_result', failed, undefined);

		expect(posted[1]).toEqual({ type: 'toolResult', tool: 'write_file', success: false, error: 'refused' });
	});

	it('a permission prompt sees the predicted edit, which is cleared after', async () => {
		const { chat } = chatWithPosts();
		chat.readLocalFile = async () => 'old\n';
		const seen: unknown[] = [];
		chat.permissions = {
			handleRequest: (client, sessionId, payload) => { seen.push([client, typeof sessionId, payload, chat.promptPrediction]); },
			handleDenied: () => {},
		};
		const payload = { tool_name: 'write_file', args: { path: 'a.py', content: 'new\n' } };

		await chat.dispatch('permission_request', payload, 'the client');

		expect(seen).toEqual([['the client', 'string', payload, predictEdit('write_file', payload.args, 'old\n')]]);
		expect(chat.promptPrediction).toBeUndefined();
	});

	it('a permission the proxy denied dismisses the prompt and posts a note', async () => {
		const { chat, posted } = chatWithPosts();
		const denied: string[] = [];
		chat.permissions = { handleRequest: () => {}, handleDenied: (tool) => { denied.push(tool); } };

		await chat.dispatch('permission_denied', { tool: 'run_command' }, undefined);

		expect(denied).toEqual(['run_command']);
		expect(posted).toEqual([{ type: 'note', text: "Permission denied for 'run_command'." }]);
	});
});
