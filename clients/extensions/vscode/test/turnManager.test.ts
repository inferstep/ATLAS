// The task that TurnManager sends for a message, the history it keeps, and stop.

import { describe, expect, it } from 'vitest';
import type { ChatEvent, HarnessTask } from '../src/client/types';
import { HISTORY_LIMIT, TurnManager } from '../src/session/turnManager';

const text = (content: string): ChatEvent => ({ type: 'text', data: { content } });
const done: ChatEvent = { type: 'done', data: { status: 'completed', summary: '' } };

/** A stand-in for Harness that records each task and gives `events`. */
function fakeHarness(events: ChatEvent[]) {
	const tasks: HarnessTask[] = [];
	return {
		tasks,
		async *run(task: HarnessTask): AsyncGenerator<ChatEvent, void, undefined> {
			tasks.push(task);
			yield* events;
		},
	};
}

/** A stand-in for Harness that gives one piece of text and then waits for the stop. */
const waitingHarness = {
	async *run(_task: HarnessTask, signal: AbortSignal): AsyncGenerator<ChatEvent, void, undefined> {
		yield text('half an ans');
		if (!signal.aborted) {
			await new Promise((resolve) => signal.addEventListener('abort', resolve));
		}
		yield { type: 'done', data: { status: 'stopped', summary: '' } };
	},
};

async function collect(events: AsyncIterable<ChatEvent>): Promise<ChatEvent[]> {
	const all: ChatEvent[] = [];
	for await (const event of events) {
		all.push(event);
	}
	return all;
}

describe('TurnManager', () => {
	it('sends the message, the folder and the mode, and gives each event', async () => {
		const harness = fakeHarness([text('hi'), done]);
		const turns = new TurnManager();

		const events = await collect(turns.runTurn(harness, 'hello', 'accept-edits', '/work/demo'));

		expect(events).toEqual([text('hi'), done]);
		expect(harness.tasks).toEqual([
			{ message: 'hello', working_dir: '/work/demo', mode: 'accept-edits', history: [] },
		]);
	});

	it('sends the earlier messages as plain text', async () => {
		const harness = fakeHarness([text('Hello '), text('world'), done]);
		const turns = new TurnManager();

		await collect(turns.runTurn(harness, 'first', 'default', '/work/demo'));
		await collect(turns.runTurn(harness, 'next', 'default', '/work/demo'));

		expect(harness.tasks[1].history).toEqual([
			{ role: 'user', content: 'first' },
			{ role: 'assistant', content: 'Hello world' },
		]);
	});

	it('keeps no answer for a task that gave no text', async () => {
		const harness = fakeHarness([{ type: 'error', data: { error: 'boom' } }]);
		const turns = new TurnManager();

		await collect(turns.runTurn(harness, 'first', 'default', '/work/demo'));
		await collect(turns.runTurn(harness, 'next', 'default', '/work/demo'));

		expect(harness.tasks[1].history).toEqual([{ role: 'user', content: 'first' }]);
	});

	it(`sends at most the last ${HISTORY_LIMIT} messages`, async () => {
		const harness = fakeHarness([text('reply'), done]);
		const turns = new TurnManager();

		// 25 tasks leave 50 messages.
		for (let i = 0; i < 25; i++) {
			await collect(turns.runTurn(harness, `message ${i}`, 'default', '/work/demo'));
		}
		await collect(turns.runTurn(harness, 'last', 'default', '/work/demo'));

		const history = harness.tasks[25].history;
		expect(history).toHaveLength(HISTORY_LIMIT);
		expect(history[0]).toEqual({ role: 'user', content: 'message 5' });
		expect(history[39]).toEqual({ role: 'assistant', content: 'reply' });
	});

	it('sends the tools that the user allowed for the session with each later task', async () => {
		const harness = fakeHarness([done]);
		const turns = new TurnManager();
		turns.sessionAllowedTools.add('edit_file');

		await collect(turns.runTurn(harness, 'one', 'default', '/work/demo'));
		await collect(turns.runTurn(harness, 'two', 'default', '/work/demo'));

		expect(harness.tasks[0].session_allowed_tools).toEqual(['edit_file']);
		expect(harness.tasks[1].session_allowed_tools).toEqual(['edit_file']);
	});

	it('refuses a second task while one runs', async () => {
		const turns = new TurnManager();
		const running = collect(turns.runTurn(waitingHarness, 'slow', 'default', '/work/demo'));
		expect(turns.busy).toBe(true);

		await expect(collect(turns.runTurn(waitingHarness, 'second', 'default', '/work/demo')))
			.rejects.toThrow('already in progress');

		turns.cancel();
		await running;
		expect(turns.busy).toBe(false);
	});

	it('cancel stops the task, and the history keeps the partial answer', async () => {
		const turns = new TurnManager();
		const running = collect(turns.runTurn(waitingHarness, 'go', 'default', '/work/demo'));

		turns.cancel();
		const events = await running;

		expect(events[1].data).toEqual({ status: 'stopped', summary: '' });
		const harness = fakeHarness([done]);
		await collect(turns.runTurn(harness, 'next', 'default', '/work/demo'));
		expect(harness.tasks[0].history).toEqual([
			{ role: 'user', content: 'go' },
			{ role: 'assistant', content: 'half an ans' },
		]);
	});

	it('cancel does nothing when no task runs', () => {
		const turns = new TurnManager();

		turns.cancel();

		expect(turns.busy).toBe(false);
	});

	it('reset removes the history and the tools allowed for the session', async () => {
		const harness = fakeHarness([text('a'), done]);
		const turns = new TurnManager();
		turns.sessionAllowedTools.add('edit_file');
		await collect(turns.runTurn(harness, 'one', 'default', '/work/demo'));

		turns.reset();
		await collect(turns.runTurn(harness, 'two', 'default', '/work/demo'));

		expect(harness.tasks[1]).toEqual({ message: 'two', working_dir: '/work/demo', mode: 'default', history: [] });
	});
});
