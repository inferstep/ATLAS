// Runs one task with the harness program, atlas-harness. The two exchange JSON
// lines on the standard input and output. clients/harness/README.md describes
// each line.

import { spawn, type ChildProcessByStdio } from 'node:child_process';
import { once } from 'node:events';
import { existsSync } from 'node:fs';
import { createInterface } from 'node:readline';
import type { Readable, Writable } from 'node:stream';
import { runAtlas } from './atlasCommand';
import type { ChatEvent, HarnessTask, PermissionAnswer } from './types';

const KEY_TIMEOUT_MS = 10_000;
/** How long the program may take to end after its input closes. */
const STOP_TIMEOUT_MS = 5_000;

const STOPPED: ChatEvent = { type: 'done', data: { status: 'stopped', summary: '' } };

export interface HarnessOptions {
	/** The path of the program. */
	program: string;
	/** The address of the endpoint, from the setting atlas.proxyUrl. */
	address: string;
	/** The setting atlas.installationFolder, where `atlas key` runs. */
	installationFolder: string;
}

export class Harness {
	private input: Writable | undefined;

	constructor(private readonly options: HarnessOptions) {}

	/** Runs the task and gives its events. Each failure is an `error` event. An abort stops the task. */
	async *run(task: HarnessTask, signal: AbortSignal): AsyncGenerator<ChatEvent, void, undefined> {
		if (!existsSync(this.options.program)) {
			yield errorEvent('This build does not contain the harness program. The README of the extension tells how to build it.');
			return;
		}
		const key = await this.readKey(signal);
		if (signal.aborted) {
			yield STOPPED;
			return;
		}
		if ('problem' in key) {
			yield errorEvent(key.problem);
			return;
		}

		let program: ChildProcessByStdio<Writable, Readable, null>;
		try {
			program = spawn(this.options.program, [], {
				env: { ...process.env, ATLAS_PROXY_URL: this.options.address, ATLAS_API_KEY: key.output.trim() },
				stdio: ['pipe', 'pipe', 'ignore'],
				windowsHide: true,
			});
			await once(program, 'spawn');
		} catch (error) {
			yield errorEvent(`The harness program does not start: ${(error as Error).message}`);
			return;
		}

		const stop = () => {
			program.stdin.end();
			setTimeout(() => program.kill('SIGKILL'), STOP_TIMEOUT_MS).unref();
		};
		signal.addEventListener('abort', stop);
		try {
			// A write to a program that already ended breaks the pipe. The end of the output tells the result.
			program.stdin.on('error', () => undefined);
			this.input = program.stdin;
			this.writeLine(task);
			if (signal.aborted) {
				stop();
			}
			for await (const line of createInterface({ input: program.stdout })) {
				const event = parseEvent(line);
				if (event) {
					yield event;
				}
				if (event?.type === 'done') {
					return;
				}
			}
			yield signal.aborted ? STOPPED : errorEvent('The harness program ended without a result.');
		} finally {
			signal.removeEventListener('abort', stop);
			stop();
		}
	}

	/** Sends the user's answer to a permission request of the running task. */
	answer(answer: PermissionAnswer): void {
		this.writeLine(answer);
	}

	private async readKey(signal: AbortSignal): Promise<{ output: string } | { problem: string }> {
		if (process.env.ATLAS_API_KEY) {
			return { output: process.env.ATLAS_API_KEY };
		}
		return runAtlas({
			args: ['key'],
			installationFolder: this.options.installationFolder,
			timeLimitMs: KEY_TIMEOUT_MS,
			signal,
		});
	}

	private writeLine(value: HarnessTask | PermissionAnswer): void {
		this.input?.write(`${JSON.stringify(value)}\n`);
	}
}

/** The event of one output line, or undefined for a line that a killed program did not complete. */
function parseEvent(line: string): ChatEvent | undefined {
	try {
		return JSON.parse(line) as ChatEvent;
	} catch {
		return undefined;
	}
}

function errorEvent(error: string): ChatEvent {
	return { type: 'error', data: { error } };
}
