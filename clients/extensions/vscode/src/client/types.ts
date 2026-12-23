// The lines that the extension and the harness program exchange.
// clients/harness/README.md describes each field.

/** One earlier message of the conversation, as plain text. */
export interface HistoryMessage {
	role: 'user' | 'assistant';
	content: string;
}

/** The setting atlas.permissionMode. */
export type PermissionMode = 'default' | 'accept-edits' | 'yolo';

/** The first input line of the program. */
export interface HarnessTask {
	message: string;
	/** The absolute path of the workspace. */
	working_dir: string;
	mode: PermissionMode;
	history: HistoryMessage[];
	/** The tools that the user allowed for the session. Absent when there is none. */
	session_allowed_tools?: string[];
}

/** Each later input line: the answer to a permission request. */
export interface PermissionAnswer {
	/** The tool_call_id of the request. */
	tool_call_id: string;
	decision: 'allow' | 'deny';
	scope: 'once' | 'session';
}

/** One output line of the program. `data` has one of the forms below; an
 * event with an unknown `type` is only logged. */
export interface ChatEvent {
	type: string;
	data: unknown;
}

export interface TextEventData {
	content: string;
}

export interface ReasoningTokenEventData {
	text: string;
}

export interface ToolCallEventData {
	name: string;
	args: unknown;
	turn: number;
}

export interface ToolResultEventData {
	tool: string;
	success: boolean;
	data?: unknown;
	error?: string;
}

export interface PermissionRequestEventData {
	tool_name: string;
	args: unknown;
	/** The question to the user. */
	message: string;
	tool_call_id: string;
	/** The answer covers this request only. The program sets it on a deletion. */
	one_time_only?: boolean;
	/** For a deletion: the absolute path of the file. */
	canonical_path?: string;
}

export interface PermissionDeniedEventData {
	tool: string;
}

export interface DoneEventData {
	summary: string;
	/** completed, incomplete, failed or stopped. */
	status?: string;
	/** Why the task ended with that status. */
	reason?: string;
}

export interface ErrorEventData {
	error: string;
}
