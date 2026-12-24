// Each permission request opens a prompt, and only the user's answer goes to the program.

import { beforeEach, describe, expect, it } from 'vitest';
import type { PermissionAnswer, PermissionRequestEventData } from '../src/client/types';
import { PermissionFlow, type PendingPermission, type PermissionChoice } from '../src/session/permissionFlow';

const write: PermissionRequestEventData = {
	tool_name: 'write_file',
	args: { path: 'a.py' },
	message: 'Allow write_file for a.py?',
	tool_call_id: 'permission-1',
};
const edit: PermissionRequestEventData = { ...write, tool_name: 'edit_file', tool_call_id: 'permission-2' };

let answers: PermissionAnswer[];
let prompts: PendingPermission[];
let dismissed: PendingPermission[];
let allowedTools: Set<string>;
let flow: PermissionFlow;
const harness = { answer: (answer: PermissionAnswer) => { answers.push(answer); } };

beforeEach(() => {
	answers = [];
	prompts = [];
	dismissed = [];
	allowedTools = new Set();
	flow = new PermissionFlow(allowedTools, {
		onPrompt: (pending) => { prompts.push(pending); },
		onDismiss: (pending) => { dismissed.push(pending); },
	});
});

describe('PermissionFlow', () => {
	it.each<[PermissionChoice, PermissionAnswer['decision'], PermissionAnswer['scope'], string[]]>([
		['allow-once', 'allow', 'once', []],
		['allow-session', 'allow', 'session', ['write_file']],
		['deny', 'deny', 'once', []],
	])('sends the answer %s as %s with the scope %s', (choice, decision, scope, toolsAfter) => {
		flow.handleRequest(harness, write);

		prompts[0].settle(choice);

		expect(answers).toEqual([{ tool_call_id: 'permission-1', decision, scope }]);
		expect([...allowedTools]).toEqual(toolsAfter);
		expect(dismissed).toEqual([prompts[0]]);
		expect(prompts[0].choice).toBe(choice);
	});

	it('asks the user also for a tool that is allowed for the session', () => {
		allowedTools.add('write_file');

		flow.handleRequest(harness, write);

		expect(prompts).toHaveLength(1);
		expect(answers).toEqual([]);
	});

	// The program sets one_time_only on a deletion. The name alone is enough.
	it.each([{ one_time_only: true }, {}])('allows a deletion one time only, with %j', (mark) => {
		flow.handleRequest(harness, { ...write, tool_name: 'delete_file', ...mark });

		prompts[0].settle('allow-session');

		expect(answers).toEqual([{ tool_call_id: 'permission-1', decision: 'allow', scope: 'once' }]);
		expect([...allowedTools]).toEqual([]);
	});

	it('takes the first answer and ignores the second', () => {
		flow.handleRequest(harness, write);

		expect(prompts[0].settle('allow-once')).toBe(true);
		expect(prompts[0].settle('deny')).toBe(false);

		expect(answers).toEqual([{ tool_call_id: 'permission-1', decision: 'allow', scope: 'once' }]);
	});

	it('closes each open prompt at the end of the task, and sends no late answer', () => {
		flow.handleRequest(harness, write);
		flow.handleRequest(harness, edit);

		flow.endTurn();

		expect(dismissed).toEqual(prompts);
		expect(prompts[0].settle('allow-once')).toBe(false);
		expect(prompts[0].choice).toBeUndefined();
		expect(answers).toEqual([]);
	});

	it('gives the answer of a card to the prompt with its number', () => {
		flow.handleRequest(harness, write);
		flow.handleRequest(harness, edit);

		expect(flow.settleById(9999, 'deny')).toBe(false);
		expect(flow.settleById(prompts[1].id, 'allow-once')).toBe(true);

		expect(answers).toEqual([{ tool_call_id: 'permission-2', decision: 'allow', scope: 'once' }]);
	});
});
