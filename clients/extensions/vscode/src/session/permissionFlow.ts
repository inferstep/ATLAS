// The open permission requests of the running task. Pure logic, no vscode
// imports: the UI (native notification + webview card) is injected via
// PermissionUi so the flow runs under plain vitest.
//
//   - Only the user answers a request. A request for a tool that is already
//     allowed for the session also opens a prompt: the program decides when
//     it must ask.
//   - "Allow for Session" also allows the tool in each later task.
//   - A deletion is allowed one file at a time, never for the session.

import type { Harness } from '../client/harness';
import type { PermissionRequestEventData } from '../client/types';

/** What the user picked on a prompt. */
export type PermissionChoice = 'allow-once' | 'allow-session' | 'deny';

/** UI surface driven by the flow. */
export interface PermissionUi {
	/** Show the prompt (notification and/or inline card). */
	onPrompt(pending: PendingPermission): void;
	/** Resolve the prompt. `pending.choice` holds the answer of the user. It is
	 * undefined when the task ended before the answer. */
	onDismiss(pending: PendingPermission): void;
}

/** One live permission prompt. Multiple UI surfaces may call settle();
 * the first answer wins and later calls are no-ops. */
export class PendingPermission {
	private settled = false;
	private settledChoice: PermissionChoice | undefined;

	constructor(
		/** Stable id for routing webview button clicks back to this prompt. */
		readonly id: number,
		readonly request: PermissionRequestEventData,
		private readonly onSettle: (pending: PendingPermission, choice: PermissionChoice) => void,
	) {}

	get isSettled(): boolean {
		return this.settled;
	}

	/** The answer of the user, if there is one. */
	get choice(): PermissionChoice | undefined {
		return this.settledChoice;
	}

	/** Record the user's answer. Returns true when this call decided the
	 * request, false when it was already settled. */
	settle(choice: PermissionChoice): boolean {
		if (this.settled) {
			return false;
		}
		this.settled = true;
		this.settledChoice = choice;
		this.onSettle(this, choice);
		return true;
	}

	/** Mark settled without an answer (the task ended) so a late button click
	 * becomes a no-op. */
	dismiss(): void {
		this.settled = true;
	}
}

/** A request whose answer covers only itself. One "Allow for Session" on a
 * deletion would permit each later deletion without the user seeing the file. */
export function isOneTimeOnly(request: PermissionRequestEventData): boolean {
	return request.one_time_only === true || request.tool_name === 'delete_file';
}

export class PermissionFlow {
	private pending: PendingPermission[] = [];
	private nextId = 1;

	constructor(
		/** Shared with TurnManager, which sends it with each later task. */
		private readonly sessionAllowedTools: Set<string>,
		private readonly ui: PermissionUi,
	) {}

	/** Open a prompt for a permission_request event. The answer goes to `harness`. */
	handleRequest(harness: Pick<Harness, 'answer'>, request: PermissionRequestEventData): void {
		const pending = new PendingPermission(this.nextId++, request, (settled, choice) => {
			this.pending = this.pending.filter((p) => p !== settled);
			const forSession = choice === 'allow-session' && !isOneTimeOnly(request);
			if (forSession) {
				this.sessionAllowedTools.add(request.tool_name);
			}
			harness.answer({
				tool_call_id: request.tool_call_id,
				decision: choice === 'deny' ? 'deny' : 'allow',
				scope: forSession ? 'session' : 'once',
			});
			this.ui.onDismiss(settled);
		});
		this.pending.push(pending);
		this.ui.onPrompt(pending);
	}

	/** The task ended, so there is nothing left to answer. */
	endTurn(): void {
		const open = this.pending;
		this.pending = [];
		for (const pending of open) {
			pending.dismiss();
			this.ui.onDismiss(pending);
		}
	}

	/** Route a webview answer by prompt id. Unknown/settled ids are no-ops
	 * (stale card after a reload, or another surface answered first). */
	settleById(id: number, choice: PermissionChoice): boolean {
		const pending = this.pending.find((p) => p.id === id);
		return pending ? pending.settle(choice) : false;
	}
}
