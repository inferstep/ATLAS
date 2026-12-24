// How the extension runs one task with the harness program. A shell script in a
// temporary folder stands in for the program.

import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { Harness } from '../src/client/harness';
import type { ChatEvent, HarnessTask } from '../src/client/types';

const task: HarnessTask = { message: 'hello', working_dir: '/work/demo', mode: 'default', history: [] };
const done = '{"type":"done","data":{"status":"completed","summary":""}}';

let folder: string;
let program: string;

beforeEach(() => {
	folder = mkdtempSync(join(tmpdir(), 'atlas-harness-'));
	program = join(folder, 'atlas-harness');
	vi.stubEnv('ATLAS_API_KEY', 'key-of-the-environment');
});

afterEach(() => {
	vi.useRealTimers();
	vi.unstubAllEnvs();
	rmSync(folder, { recursive: true });
});

/** Writes the shell script `script` as the program or the command at `path`. */
function writeScript(path: string, script: string): void {
	writeFileSync(path, `#!/bin/sh\n${script}\n`, { mode: 0o755 });
}

function makeHarness(): Harness {
	return new Harness({ program, address: 'http://127.0.0.1:8090', installationFolder: folder });
}

async function collect(events: AsyncIterable<ChatEvent>): Promise<ChatEvent[]> {
	const all: ChatEvent[] = [];
	for await (const event of events) {
		all.push(event);
	}
	return all;
}

describe('the start of the program', () => {
	it('gives the task on the first line, and the address and the key only in the environment', async () => {
		writeScript(program, `
			read -r line
			printf '%s' "$line" > ${folder}/task
			printf '%s' "$#" > ${folder}/argument-count
			printf '%s %s' "$ATLAS_PROXY_URL" "$ATLAS_API_KEY" > ${folder}/environment
			echo '${done}'`);

		const events = await collect(makeHarness().run(
			{ ...task, history: [{ role: 'user', content: 'earlier' }], session_allowed_tools: ['write_file'] },
			new AbortController().signal,
		));

		expect(events).toEqual([JSON.parse(done)]);
		expect(readFileSync(join(folder, 'task'), 'utf8')).toBe(
			'{"message":"hello","working_dir":"/work/demo","mode":"default",'
			+ '"history":[{"role":"user","content":"earlier"}],"session_allowed_tools":["write_file"]}',
		);
		expect(readFileSync(join(folder, 'argument-count'), 'utf8')).toBe('0');
		expect(readFileSync(join(folder, 'environment'), 'utf8')).toBe('http://127.0.0.1:8090 key-of-the-environment');
	});

	it('takes the key from `atlas key` when the environment has none', async () => {
		vi.stubEnv('ATLAS_API_KEY', '');
		vi.stubEnv('PATH', `${folder}:/usr/bin:/bin`);
		writeScript(join(folder, 'atlas'), '[ "$1" = key ] && echo key-of-the-installation');
		writeScript(program, `printf '%s' "$ATLAS_API_KEY" > ${folder}/key; echo '${done}'`);

		await collect(makeHarness().run(task, new AbortController().signal));

		expect(readFileSync(join(folder, 'key'), 'utf8')).toBe('key-of-the-installation');
	});

	it('does not happen when `atlas key` fails, and the event tells the problem', async () => {
		vi.stubEnv('ATLAS_API_KEY', '');
		vi.stubEnv('PATH', `${folder}:/usr/bin:/bin`);
		writeScript(join(folder, 'atlas'), 'echo "No endpoint key." >&2; exit 1');
		writeScript(program, `touch ${folder}/started; echo '${done}'`);

		const events = await collect(makeHarness().run(task, new AbortController().signal));

		expect(events).toEqual([{ type: 'error', data: { error: 'No endpoint key.' } }]);
		expect(existsSync(join(folder, 'started'))).toBe(false);
	});

	it('does not happen when the user stops the task before it', async () => {
		writeScript(program, `touch ${folder}/started; echo '${done}'`);

		const events = await collect(makeHarness().run(task, AbortSignal.abort()));

		expect(events).toEqual([{ type: 'done', data: { status: 'stopped', summary: '' } }]);
		expect(existsSync(join(folder, 'started'))).toBe(false);
	});
});

describe('the lines of a running task', () => {
	it('gives one event for a line that arrives in two pieces, split in a character', async () => {
		// \\303\\251 are the two bytes of the letter é.
		writeScript(program, `
			printf '{"type":"text","data":{"content":"caf\\303'
			sleep 0.2
			printf '\\251"}}\\n'
			echo '${done}'`);

		const events = await collect(makeHarness().run(task, new AbortController().signal));

		expect(events).toEqual([{ type: 'text', data: { content: 'café' } }, JSON.parse(done)]);
	});

	it('sends the answer to a permission request while the task runs', async () => {
		writeScript(program, `
			read -r task
			echo '{"type":"permission_request","data":{"tool_call_id":"permission-1"}}'
			read -r answer
			printf '%s' "$answer" > ${folder}/answer
			echo '${done}'`);
		const harness = makeHarness();

		for await (const event of harness.run(task, new AbortController().signal)) {
			if (event.type === 'permission_request') {
				harness.answer({ tool_call_id: 'permission-1', decision: 'allow', scope: 'once' });
			}
		}

		expect(readFileSync(join(folder, 'answer'), 'utf8')).toBe(
			'{"tool_call_id":"permission-1","decision":"allow","scope":"once"}',
		);
	});
});

describe('stop', () => {
	it('ends the wait for `atlas key` at once, and the program does not start', async () => {
		vi.stubEnv('ATLAS_API_KEY', '');
		vi.stubEnv('PATH', `${folder}:/usr/bin:/bin`);
		writeScript(join(folder, 'atlas'), `touch ${folder}/key-command-started; exec sleep 60`);
		writeScript(program, `touch ${folder}/started; echo '${done}'`);
		const stop = new AbortController();

		const events = collect(makeHarness().run(task, stop.signal));
		await vi.waitFor(() => expect(existsSync(join(folder, 'key-command-started'))).toBe(true));
		stop.abort();

		expect(await events).toEqual([{ type: 'done', data: { status: 'stopped', summary: '' } }]);
		expect(existsSync(join(folder, 'started'))).toBe(false);
	});

	it('closes the input, and the program tells that it stopped', async () => {
		writeScript(program, `
			read -r task
			echo '{"type":"text","data":{"content":"working"}}'
			while read -r line; do :; done
			echo '{"type":"done","data":{"status":"stopped","summary":"","reason":"The input closed."}}'`);
		const stop = new AbortController();

		const events: ChatEvent[] = [];
		for await (const event of makeHarness().run(task, stop.signal)) {
			events.push(event);
			stop.abort();
		}

		expect(events.map((event) => event.type)).toEqual(['text', 'done']);
		expect(events[1].data).toEqual({ status: 'stopped', summary: '', reason: 'The input closed.' });
	});

	it('ends a program that does not end in 5 seconds', async () => {
		vi.useFakeTimers({ toFake: ['setTimeout'] });
		// The first event holds the process ID. exec keeps that ID for the sleep.
		writeScript(program, `echo '{"type":"text","data":{"content":"'$$'"}}'; exec sleep 60`);
		const stop = new AbortController();
		const events = makeHarness().run(task, stop.signal);
		const first = (await events.next()).value as { data: { content: string } };
		const processId = Number(first.data.content);

		stop.abort();
		vi.advanceTimersByTime(5_000);

		expect(await collect(events)).toEqual([{ type: 'done', data: { status: 'stopped', summary: '' } }]);
		// The signal 0 only looks if the process exists.
		await vi.waitFor(() => expect(() => process.kill(processId, 0)).toThrow('ESRCH'));
	});
});

describe('failures', () => {
	it('tells that the build has no program', async () => {
		const events = await collect(makeHarness().run(task, new AbortController().signal));

		expect(events).toEqual([{
			type: 'error',
			data: { error: 'This build does not contain the harness program. The README of the extension tells how to build it.' },
		}]);
	});

	it('tells that the program does not start', async () => {
		writeFileSync(program, 'not a program', { mode: 0o644 });

		const events = await collect(makeHarness().run(task, new AbortController().signal));

		expect(events).toEqual([{
			type: 'error',
			data: { error: expect.stringMatching(/^The harness program does not start: .*EACCES/) },
		}]);
	});

	it('tells that the program ended without a done event', async () => {
		writeScript(program, 'printf \'{"type":"te\'; exit 3');

		const events = await collect(makeHarness().run(task, new AbortController().signal));

		expect(events).toEqual([{ type: 'error', data: { error: 'The harness program ended without a result.' } }]);
	});

	it('causes no unhandled error when an answer goes to a program that already ended', async () => {
		writeScript(program, `echo '${done}'`);
		const onUnhandledError = vi.fn();
		process.on('uncaughtException', onUnhandledError);
		const harness = makeHarness();
		await collect(harness.run(task, new AbortController().signal));

		harness.answer({ tool_call_id: 'permission-1', decision: 'allow', scope: 'once' });
		// Give the write the time to fail.
		await new Promise((resolve) => setTimeout(resolve, 100));

		process.off('uncaughtException', onUnhandledError);
		expect(onUnhandledError).not.toHaveBeenCalled();
	});
});
