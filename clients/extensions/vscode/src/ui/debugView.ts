// The debug view: the saved turns of the endpoint, and a test chat of one
// message. Each one runs the installed `atlas` command and shows its result in
// the output channel "ATLAS Debug". The view has no reader of the saved format.

import { setTimeout as sleep } from 'node:timers/promises';
import * as vscode from 'vscode';
import { runAtlas } from '../client/atlasCommand';

const RECORD_LIMIT_MS = 10_000;
const CHAT_LIMIT_MS = 10 * 60_000;

/** The endpoint saves the turn after it sends the reply, so the view looks for the turn again. */
const SAVED_TURN_WAIT_MS = 10_000;
const SAVED_TURN_RETRY_MS = 500;

/** The number of characters of a tool call or a tool result line. */
const TOOL_LINE_LIMIT = 200;

/** The part of the output of `atlas chat --json` that the view shows. */
interface ChatOutput {
	reply: string;
	turn_id: string | null;
	messages: {
		role: string;
		content: string | null;
		tool_calls?: { function: { name: string; arguments: string } }[] | null;
	}[];
}

/** ATLAS: Show Saved Turns. */
export async function showSavedTurns(channel: vscode.OutputChannel): Promise<void> {
	channel.show(true);
	const result = await runAtlas({
		args: ['record'],
		installationFolder: installationFolder(),
		timeLimitMs: RECORD_LIMIT_MS,
	});
	channel.append('output' in result ? result.output : `${result.problem}\n`);
}

/** ATLAS: Send Test Message. A test makes the wait for the saved turn shorter. */
export async function sendTestMessage(channel: vscode.OutputChannel, savedTurnWaitMs = SAVED_TURN_WAIT_MS): Promise<void> {
	const message = (await vscode.window.showInputBox({ prompt: 'Test message for the ATLAS endpoint' }))?.trim();
	if (!message) {
		return;
	}
	channel.show(true);
	channel.appendLine('The message went to the endpoint. The reply and the saved turn come here.');
	const result = await runAtlas({
		args: ['chat', '--json'],
		installationFolder: installationFolder(),
		timeLimitMs: CHAT_LIMIT_MS,
		input: message,
		env: { ATLAS_PROXY_URL: vscode.workspace.getConfiguration('atlas').get('proxyUrl', 'http://127.0.0.1:8090') },
	});
	if ('problem' in result) {
		channel.appendLine(result.problem);
		return;
	}
	const chat = readChat(message, result.output);
	if (!chat) {
		channel.appendLine('The output of atlas chat is not the JSON of atlas chat --json.');
		return;
	}
	channel.appendLine(chat.text);
	if (!chat.turnId) {
		channel.appendLine('The endpoint gave no turn ID, so the saved turn cannot be shown.');
		return;
	}
	channel.append(await savedTurnText(chat.turnId, savedTurnWaitMs));
}

function installationFolder(): string {
	return vscode.workspace.getConfiguration('atlas').get('installationFolder', '');
}

/** The lines of the chat in its order, or undefined when `output` is not the JSON of `atlas chat --json`. */
function readChat(message: string, output: string): { text: string; turnId: string | null } | undefined {
	try {
		const chat = JSON.parse(output) as ChatOutput;
		if (typeof chat.reply !== 'string') {
			return undefined;
		}
		const lines = [`Message: ${message}`];
		for (const sent of chat.messages) {
			for (const call of sent.tool_calls ?? []) {
				lines.push(toolLine(`Tool call: ${call.function.name} ${call.function.arguments}`));
			}
			if (sent.role === 'tool') {
				lines.push(toolLine(`Tool result: ${sent.content}`));
			}
		}
		lines.push(`Reply: ${chat.reply}`);
		return { text: lines.join('\n'), turnId: chat.turn_id };
	} catch {
		// Not JSON, or JSON of another form.
		return undefined;
	}
}

/** Cuts a long line between characters, never inside one. */
function toolLine(text: string): string {
	const characters = [...text];
	return characters.length <= TOOL_LINE_LIMIT ? text : `${characters.slice(0, TOOL_LINE_LIMIT - 1).join('')}…`;
}

/** Runs `atlas record` for the turn until it finds the turn or the wait ends. */
async function savedTurnText(turnId: string, waitMs: number): Promise<string> {
	const deadline = Date.now() + waitMs;
	for (;;) {
		const result = await runAtlas({
			// The form with "=" keeps a turn ID that starts with "-" from being read as an option.
			args: ['record', `--turn=${turnId}`],
			installationFolder: installationFolder(),
			timeLimitMs: RECORD_LIMIT_MS,
		});
		if ('output' in result) {
			return result.output;
		}
		if (Date.now() + SAVED_TURN_RETRY_MS > deadline) {
			return `Turn ${turnId} is not saved after ${waitMs / 1000} s. ${result.problem}\n`;
		}
		await sleep(SAVED_TURN_RETRY_MS);
	}
}
