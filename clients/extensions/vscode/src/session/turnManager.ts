// The state of the conversation: the history, the tools that the user allowed
// for the session, and the running task.
//
// Deliberately vscode-free so it is unit-testable under plain vitest.

import type { Harness } from '../client/harness';
import type { ChatEvent, HarnessTask, HistoryMessage, PermissionMode } from '../client/types';

/** The most recent messages that go with a task, so that a long conversation
 * does not grow the task line without a limit. */
export const HISTORY_LIMIT = 40;

export class TurnManager {
	private history: HistoryMessage[] = [];
	/** The tools that the user allowed for the session. Each later task sends them. */
	readonly sessionAllowedTools = new Set<string>();

	private abort: AbortController | undefined;

	/** True while a task runs. */
	get busy(): boolean {
		return this.abort !== undefined;
	}

	/** Runs one task and gives its events. The history gets the message and
	 * the text of the answer when the task ends in any way, so a stopped task
	 * keeps its partial answer. */
	async *runTurn(
		harness: Pick<Harness, 'run'>,
		message: string,
		mode: PermissionMode,
		workingDir: string,
	): AsyncGenerator<ChatEvent, void, undefined> {
		if (this.abort) {
			throw new Error('a turn is already in progress');
		}
		const abort = new AbortController();
		this.abort = abort;

		const task: HarnessTask = { message, working_dir: workingDir, mode, history: [...this.history] };
		if (this.sessionAllowedTools.size > 0) {
			task.session_allowed_tools = [...this.sessionAllowedTools];
		}

		let answer = '';
		try {
			for await (const event of harness.run(task, abort.signal)) {
				if (event.type === 'text') {
					const data = event.data as { content?: unknown };
					if (typeof data?.content === 'string') {
						answer += data.content;
					}
				}
				yield event;
			}
		} finally {
			this.history.push({ role: 'user', content: message });
			if (answer !== '') {
				this.history.push({ role: 'assistant', content: answer });
			}
			this.history = this.history.slice(-HISTORY_LIMIT);
			this.abort = undefined;
		}
	}

	/** Stops the running task. No-op when idle. */
	cancel(): void {
		this.abort?.abort();
	}

	/** Starts a new conversation: no history and no tool allowed for the
	 * session. A running task must end first, because it adds to the history. */
	reset(): void {
		this.history = [];
		this.sessionAllowedTools.clear();
	}
}
