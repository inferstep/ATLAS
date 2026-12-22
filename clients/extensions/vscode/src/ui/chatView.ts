// Chat sidebar: a WebviewViewProvider that owns all turn state and treats
// the webview as a dumb renderer. Every message posted to the webview is
// also appended to a transcript so a re-created webview (sidebar closed and
// reopened, window reload of the view) can be replayed from scratch.

import { randomBytes } from 'node:crypto';
import { promises as fs } from 'node:fs';
import * as path from 'node:path';
import * as vscode from 'vscode';
import { AtlasClient } from '../client/atlasClient';
import type {
	DoneEventData,
	ErrorEventData,
	PermissionDeniedEventData,
	PermissionMode,
	PermissionRequestEventData,
	ReasoningTokenEventData,
	TextEventData,
	ToolCallEventData,
	ToolResultEventData,
} from '../client/types';
import { editTargetPath, predictEdit, type EditPrediction } from '../session/editPreview';
import { doneOutcome, type DoneOutcome } from '../session/doneOutcome';
import { summarizeToolResult } from '../session/toolSummary';
import {
	PendingPermission,
	PermissionFlow,
	type DismissReason,
	type PermissionChoice,
	type PermissionPoster,
	isOneTimeOnly,
} from '../session/permissionFlow';
import { NO_HARNESS_CLIENT, TurnManager } from '../session/turnManager';
import { describeForLog } from '../util/errors';
import { DiffProvider } from './diffProvider';
import type { StatusBar } from './statusBar';

/** Messages the extension posts INTO the webview (media/chat.js). */
type OutboundMessage =
	| { type: 'userMessage'; text: string }
	| { type: 'assistantDelta'; text: string }
	| { type: 'reasoningDelta'; text: string }
	| { type: 'toolCall'; name: string; detail: string }
	| { type: 'toolResult'; tool: string; success: boolean; error?: string; diffId?: number; summary?: string }
	| ({ type: 'doneSummary' } & DoneOutcome)
	| { type: 'note'; text: string }
	| { type: 'permissionPrompt'; id: number; tool: string; detail: string; message: string; canDiff: boolean; note?: string; oneTimeOnly: boolean }
	| { type: 'permissionResolved'; id: number; outcome: string }
	| { type: 'turnDone' }
	| { type: 'turnError'; message: string }
	| { type: 'reset' }
	| { type: 'busy'; value: boolean };

/** Messages the webview posts back to the extension. */
type InboundMessage =
	| { type: 'ready' }
	| { type: 'submit'; text: string }
	| { type: 'cancel' }
	| { type: 'permissionAnswer'; id: number; choice: PermissionChoice }
	| { type: 'viewPermissionDiff'; id: number }
	| { type: 'viewAppliedDiff'; id: number };

/** File state captured when a file-edit tool_call streams past, keyed by
 * tool name FIFO (tool_result carries only the tool name — same matching
 * scheme the webview uses for its chips). */
interface EditSnapshot {
	path: string;
	before: string | undefined;
}

/** What a resolved "View change" chip button opens: the file before the call
 * and the file on disk after it. */
interface AppliedDiff {
	tool: string;
	path: string;
	before: string | undefined;
	after: string;
}

/** Condense tool args to a single short line for the tool chip. */
function condenseArgs(args: unknown): string {
	if (args === null || args === undefined) {
		return '';
	}
	let text: string;
	try {
		text = typeof args === 'string' ? args : JSON.stringify(args);
	} catch {
		return '';
	}
	return text.length > 120 ? `${text.slice(0, 117)}...` : text;
}

export class ChatViewProvider implements vscode.WebviewViewProvider {
	static readonly viewType = 'atlas.chatView';

	private view: vscode.WebviewView | undefined;
	/** Replayed into any freshly created webview; `busy` is transient and
	 * excluded. */
	private transcript: OutboundMessage[] = [];
	private readonly turns = new TurnManager();
	private readonly permissions: PermissionFlow;
	private readonly output: vscode.OutputChannel;

	/** Pre-edit file states awaiting their tool_result, FIFO per tool name. */
	private snapshots = new Map<string, EditSnapshot[]>();
	/** Applied changes viewable from resolved tool chips, by diff id. */
	private appliedDiffs = new Map<number, AppliedDiff>();
	/** Permission-time predictions viewable while the prompt is open. */
	private permissionDiffs = new Map<number, { tool: string; prediction: EditPrediction }>();
	private nextDiffId = 1;
	/** Hand-off slot: dispatch() computes the prediction, then handleRequest
	 * synchronously calls back into showPermissionPrompt which claims it. */
	private promptPrediction: EditPrediction | undefined;

	/** Optional status bar — polling pauses while a turn streams. */
	private statusBar: StatusBar | undefined;

	constructor(
		private readonly extensionUri: vscode.Uri,
		private readonly diffs: DiffProvider,
	) {
		this.output = vscode.window.createOutputChannel('ATLAS');
		this.permissions = new PermissionFlow(this.turns.sessionAllowedTools, {
			onPrompt: (pending) => this.showPermissionPrompt(pending),
			onDismiss: (pending, reason) => this.resolvePermissionPrompt(pending, reason),
			onAutoAllow: (toolName) => this.post({ type: 'note', text: `'${toolName}' auto-allowed (approved for this session).` }),
			onPostError: (toolName, error) => this.log(`permission decision POST failed for '${toolName}'`, error),
		});
	}

	/** Late-bound (the status bar is created after the view provider). */
	attachStatusBar(statusBar: StatusBar): void {
		this.statusBar = statusBar;
	}

	/** Build a client from the current settings, for the status bar poller. */
	makeClient(): AtlasClient {
		const config = vscode.workspace.getConfiguration('atlas');
		// 127.0.0.1, not localhost: the proxy binds IPv4 only, and a
		// resolver that returns ::1 first makes every request hang for the
		// full connect timeout instead of failing fast. Observed as
		// UND_ERR_CONNECT_TIMEOUT against localhost:8090 on a healthy proxy.
		const baseUrl = config.get<string>('proxyUrl', 'http://127.0.0.1:8090');
		return new AtlasClient({ baseUrl });
	}

	resolveWebviewView(view: vscode.WebviewView): void {
		this.view = view;
		// A post to a disposed webview throws and would kill the stream
		// consumption loop mid-turn — drop the reference instead (post()
		// already tolerates an absent view; the transcript replays later).
		view.onDidDispose(() => {
			if (this.view === view) {
				this.view = undefined;
			}
		});
		view.webview.options = {
			enableScripts: true,
			localResourceRoots: [vscode.Uri.joinPath(this.extensionUri, 'media')],
		};
		view.webview.html = this.renderHtml(view.webview);
		view.webview.onDidReceiveMessage((message: InboundMessage) => {
			switch (message.type) {
				case 'ready':
					this.replay();
					break;
				case 'submit':
					void this.runTurn(message.text);
					break;
				case 'cancel':
					this.cancelTurn();
					break;
				case 'permissionAnswer':
					// Stale/settled ids are no-ops inside the flow (first answer wins).
					this.permissions.settleById(message.id, message.choice);
					break;
				case 'viewPermissionDiff':
					void this.openPermissionDiff(message.id);
					break;
				case 'viewAppliedDiff':
					void this.openAppliedDiff(message.id);
					break;
			}
		});
	}

	cancelTurn(): void {
		this.turns.cancel();
	}

	newConversation(): void {
		this.turns.cancel();
		this.turns.reset();
		this.transcript = [];
		this.snapshots.clear();
		this.appliedDiffs.clear();
		this.permissionDiffs.clear();
		this.postTransient({ type: 'reset' });
	}

	private async runTurn(text: string): Promise<void> {
		const message = text.trim();
		if (message === '') {
			return;
		}
		if (this.turns.busy) {
			this.post({ type: 'note', text: 'A turn is already in progress — cancel it first.' });
			return;
		}

		const config = vscode.workspace.getConfiguration('atlas');
		const mode = config.get<PermissionMode>('permissionMode', 'default');
		// Host workspace root — the proxy uses it for host-to-container path
		// translation on Docker and resolves file ops against it on bare
		// metal. "." only when there is no folder open (a chat-only session).
		const workingDir = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath ?? '.';

		this.post({ type: 'userMessage', text: message });
		this.postTransient({ type: 'busy', value: true });
		this.statusBar?.setStreaming(true);
		try {
			for await (const event of this.turns.runTurn(NO_HARNESS_CLIENT, message, mode, workingDir)) {
				await this.dispatch(event.type, event.data, NO_HARNESS_CLIENT);
			}
			this.post({ type: 'turnDone' });
		} catch (error) {
			this.handleTurnFailure(error);
		} finally {
			// Any prompt still open has nothing left to answer — the proxy
			// resolves pending requests when the turn ends.
			this.permissions.endTurn();
			this.snapshots.clear();
			this.postTransient({ type: 'busy', value: false });
			this.statusBar?.setStreaming(false);
		}
	}

	private async dispatch(type: string, data: unknown, client: PermissionPoster): Promise<void> {
		switch (type) {
			case 'text':
				this.onText(data as TextEventData);
				break;
			case 'reasoning_token':
				this.onReasoningToken(data as ReasoningTokenEventData);
				break;
			case 'tool_call':
				await this.onToolCall(data as ToolCallEventData);
				break;
			case 'tool_result':
				await this.onToolResult(data as ToolResultEventData);
				break;
			case 'permission_request':
				await this.onPermissionRequest(data as PermissionRequestEventData, client);
				break;
			case 'permission_denied':
				this.onPermissionDenied(data as PermissionDeniedEventData);
				break;
			case 'error':
				this.onStreamError(data as ErrorEventData);
				break;
			case 'done':
				// Posted even with no summary: whether the run completed, stopped
				// or failed is the point (#236).
				this.post({ type: 'doneSummary', ...doneOutcome(data as DoneEventData) });
				break;
			default:
				// Forward compatibility: unknown event types are logged, never fatal.
				this.log(`unhandled event '${type}'`, data);
		}
	}

	private onText(payload: TextEventData): void {
		if (typeof payload?.content === 'string') {
			this.post({ type: 'assistantDelta', text: payload.content });
		}
	}

	private onReasoningToken(payload: ReasoningTokenEventData): void {
		if (typeof payload?.text === 'string') {
			this.post({ type: 'reasoningDelta', text: payload.text });
		}
	}

	private async onToolCall(payload: ToolCallEventData): Promise<void> {
		this.post({ type: 'toolCall', name: payload.name, detail: condenseArgs(payload.args) });
		// Snapshot the target now (before permission/execution) so a
		// successful result can show the exact applied change. At
		// tool_call time rather than permission time: accept-edits
		// and yolo turns never raise a permission_request.
		const target = editTargetPath(payload.name, payload.args);
		if (target !== undefined) {
			const before = await this.readLocalFile(target);
			const queue = this.snapshots.get(payload.name) ?? [];
			queue.push({ path: target, before });
			this.snapshots.set(payload.name, queue);
		}
	}

	private async onToolResult(payload: ToolResultEventData): Promise<void> {
		const diffId = await this.recordAppliedDiff(payload);
		this.post({
			type: 'toolResult',
			tool: payload.tool,
			success: payload.success,
			error: payload.error,
			diffId,
			// The result holds the tool's real output; without it a
			// read-only ask ("list the files") renders as a green check
			// and nothing else.
			summary: payload.success ? summarizeToolResult(payload.tool, payload) : undefined,
		});
	}

	private async onPermissionRequest(payload: PermissionRequestEventData, client: PermissionPoster): Promise<void> {
		// Predict the edit from the current local file so the prompt can
		// offer "View Diff" before the user decides.
		const target = editTargetPath(payload.tool_name, payload.args);
		const current = target === undefined ? undefined : await this.readLocalFile(target);
		this.promptPrediction = predictEdit(payload.tool_name, payload.args, current);
		try {
			this.permissions.handleRequest(client, this.turns.sessionId, payload);
		} finally {
			this.promptPrediction = undefined;
		}
	}

	private onPermissionDenied(payload: PermissionDeniedEventData): void {
		// Proxy-side resolution (timeout/cancel) — may arrive while our
		// prompt is still up; the flow dismisses it by tool name. The
		// denied row itself renders here (TUI convention: the local deny
		// path renders NO row to avoid duplicating this event).
		this.permissions.handleDenied(payload.tool);
		// The proxy answers a denial with permission_denied and then a
		// tool_result whose success is false (loop_checks.go of the 3.x proxy), so that
		// result consumes the snapshot, the pre-op state and the chip,
		// as for any failed call. A stream that ends before it leaves
		// nothing behind: the turn's end clears all three.
		this.post({ type: 'note', text: `Permission denied for '${payload.tool}'.` });
	}

	private onStreamError(payload: ErrorEventData): void {
		this.post({ type: 'turnError', message: payload.error || 'unknown stream error' });
	}

	/** Consume the pending snapshot for a tool_result and, when there is
	 * something to show, capture the on-disk "after" state and register a
	 * viewable applied diff. Returns its id, or undefined. */
	private async recordAppliedDiff(payload: ToolResultEventData): Promise<number | undefined> {
		const queue = this.snapshots.get(payload.tool);
		const snapshot = queue && queue.length > 0 ? queue.shift() : undefined;
		if (!snapshot || !payload.success) {
			return undefined;
		}
		// Read immediately: the tool writes before the result arrives, and a
		// later read could already include the next edit to the same file.
		const after = await this.readLocalFile(snapshot.path);
		if (after === undefined) {
			return undefined; // not readable as text
		}
		const diffId = this.nextDiffId++;
		this.appliedDiffs.set(diffId, { tool: payload.tool, path: snapshot.path, before: snapshot.before, after });
		return diffId;
	}

	private async openAppliedDiff(id: number): Promise<void> {
		const applied = this.appliedDiffs.get(id);
		if (!applied) {
			return;
		}
		await this.diffs.openDiff(
			`ATLAS: ${applied.tool} ${applied.path} (applied)`,
			applied.path,
			applied.before ?? '',
			applied.after,
		);
	}

	private async openPermissionDiff(id: number): Promise<void> {
		const entry = this.permissionDiffs.get(id);
		if (!entry) {
			return;
		}
		const { tool, prediction } = entry;
		const qualifier = prediction.kind === 'snippet' ? 'snippet' : prediction.approximate ? 'proposed · approximate' : 'proposed';
		await this.diffs.openDiff(
			`ATLAS: ${tool} ${prediction.path} (${qualifier})`,
			prediction.path,
			prediction.left,
			prediction.right,
		);
	}

	private handleTurnFailure(error: unknown): void {
		this.log('turn failed', error);
		this.post({ type: 'turnError', message: `The task failed: ${describeForLog(error)}` });
	}

	/** Show a permission prompt on both surfaces: an inline webview card
	 * (buttons post permissionAnswer back) and a native notification. First
	 * answer wins — PendingPermission.settle() ignores the loser. */
	private showPermissionPrompt(pending: PendingPermission): void {
		const prediction = this.promptPrediction;
		if (prediction) {
			this.permissionDiffs.set(pending.id, { tool: pending.request.tool_name, prediction });
		}
		this.post({
			type: 'permissionPrompt',
			id: pending.id,
			tool: pending.request.tool_name,
			detail: condenseArgs(pending.request.args),
			message: pending.request.message || '',
			canDiff: prediction !== undefined,
			note: prediction?.note,
			oneTimeOnly: isOneTimeOnly(pending.request),
		});
		this.showPermissionNotification(pending, prediction !== undefined);
	}

	/** Native notification arm of the prompt. "View Diff" opens the diff and
	 * re-raises the notification (a notification consumes itself on any
	 * click) so the user can still answer from it. */
	private showPermissionNotification(pending: PendingPermission, canDiff: boolean): void {
		const label = pending.request.message || `ATLAS wants to run '${pending.request.tool_name}'.`;
		const answers = isOneTimeOnly(pending.request)
			? ['Allow Once', 'Deny'] // a deletion is approved one file at a time
			: ['Allow Once', 'Allow for Session', 'Deny'];
		const buttons = canDiff ? ['View Diff', ...answers] : answers;
		void vscode.window.showInformationMessage(label, ...buttons).then((choice) => {
			if (choice === undefined) {
				return; // dismissed — the card (or the timeout) decides
			}
			if (choice === 'View Diff') {
				void this.openPermissionDiff(pending.id);
				if (!pending.isSettled) {
					this.showPermissionNotification(pending, canDiff);
				}
				return;
			}
			const map: Record<string, PermissionChoice> = {
				'Allow Once': 'allow-once',
				'Allow for Session': 'allow-session',
				Deny: 'deny',
			};
			pending.settle(map[choice]);
		});
	}

	/** Collapse the prompt card into its outcome line. A user deny renders no
	 * extra row — the proxy's permission_denied event carries that (TUI
	 * convention, avoids the duplicate). */
	private resolvePermissionPrompt(pending: PendingPermission, reason: DismissReason): void {
		this.permissionDiffs.delete(pending.id);
		let outcome: string;
		switch (reason) {
			case 'answered':
				outcome =
					pending.choice === 'allow-session'
						? 'allowed for session'
						: pending.choice === 'allow-once'
							? 'allowed once'
							: 'denied';
				break;
			case 'denied-remote':
				outcome = 'resolved by proxy';
				break;
			case 'turn-ended':
				outcome = 'turn ended';
				break;
		}
		this.post({ type: 'permissionResolved', id: pending.id, outcome });
	}

	/** Read a proxy-workspace-relative path from the local workspace folder.
	 * undefined when there is no folder, the file does not exist, or it is
	 * not readable as UTF-8 text. */
	private async readLocalFile(target: string): Promise<string | undefined> {
		const absolute = this.resolveLocalPath(target);
		if (absolute === undefined) {
			return undefined;
		}
		try {
			return await fs.readFile(absolute, 'utf8');
		} catch {
			return undefined;
		}
	}

	private resolveLocalPath(target: string): string | undefined {
		// target comes from model-controlled tool args — never read outside
		// the workspace folder. Absolute paths and `..` escapes are refused
		// (the callers degrade gracefully: no diff / inconclusive verdict).
		if (path.isAbsolute(target)) {
			return undefined;
		}
		const folder = vscode.workspace.workspaceFolders?.[0];
		if (folder === undefined) {
			return undefined;
		}
		const root = folder.uri.fsPath;
		const absolute = path.resolve(root, target);
		if (absolute !== root && !absolute.startsWith(root + path.sep)) {
			return undefined;
		}
		return absolute;
	}

	private post(message: OutboundMessage): void {
		this.transcript.push(message);
		void this.view?.webview.postMessage(message);
	}

	/** Post without recording (busy toggles, reset marker). */
	private postTransient(message: OutboundMessage): void {
		void this.view?.webview.postMessage(message);
	}

	private replay(): void {
		for (const message of this.transcript) {
			void this.view?.webview.postMessage(message);
		}
		this.postTransient({ type: 'busy', value: this.turns.busy });
	}

	/** Append to the ATLAS output channel. Errors are unpacked by hand:
	 * JSON.stringify(new Error('fetch failed')) is '{}', so serializing one
	 * throws away the only part worth reading. undici hangs the real reason
	 * (ECONNREFUSED, ENOTFOUND, a TLS failure) off `cause`, which is what
	 * turns "fetch failed" into something actionable. */
	private log(context: string, detail: unknown): void {
		this.output.appendLine(`[${new Date().toISOString()}] ${context}: ${describeForLog(detail)}`);
	}

	private renderHtml(webview: vscode.Webview): string {
		const scriptUri = webview.asWebviewUri(vscode.Uri.joinPath(this.extensionUri, 'media', 'chat.js'));
		const styleUri = webview.asWebviewUri(vscode.Uri.joinPath(this.extensionUri, 'media', 'chat.css'));
		const nonce = getNonce();
		return `<!DOCTYPE html>
<html lang="en">
<head>
	<meta charset="UTF-8">
	<meta http-equiv="Content-Security-Policy"
		content="default-src 'none'; style-src ${webview.cspSource}; script-src 'nonce-${nonce}';">
	<meta name="viewport" content="width=device-width, initial-scale=1.0">
	<link href="${styleUri}" rel="stylesheet">
	<title>ATLAS Chat</title>
</head>
<body>
	<main id="messages" aria-live="polite"></main>
	<footer id="composer">
		<textarea id="input" rows="2" placeholder="Ask ATLAS..."></textarea>
		<div id="actions">
			<button id="send" type="button">Send</button>
			<button id="stop" type="button" hidden>Stop</button>
		</div>
	</footer>
	<script nonce="${nonce}" src="${scriptUri}"></script>
</body>
</html>`;
	}
}

function getNonce(): string {
	// A CSP nonce is a security token: it must be unguessable, so it comes
	// from the CSPRNG rather than Math.random(). 16 bytes of hex keeps the
	// 32-character shape and stays inside the CSP base64-value grammar.
	return randomBytes(16).toString('hex');
}
