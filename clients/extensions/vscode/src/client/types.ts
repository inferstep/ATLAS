// Request/response and SSE event shapes for the atlas-proxy public client
// API. Mirrors docs/reference/API.md and the Go structs in services/proxy/internal/wire/ —
// field tags there are the source of truth.

/** One prior-turn message replayed to the proxy on each turn.
 * The proxy caps history at the most recent 40 entries. */
export interface HistoryMessage {
	role: 'user' | 'assistant';
	content: string;
}

/** Permission mode for a turn (docs/reference/API.md, `mode`). */
export type PermissionMode = 'default' | 'accept-edits' | 'yolo';

/** The body of a turn request. Field names MUST match the anonymous
 * struct in handleAgent in server_agent.go of the 3.x proxy. */
export interface AgentRequest {
	message: string;
	working_dir: string;
	mode: PermissionMode;
	/** Required to cancel a turn and to answer a permission request — the
	 * proxy keys the cancel handle and pending permission requests by this id. */
	session_id: string;
	history?: HistoryMessage[];
	/** Tools the user approved for the whole session; re-sent every turn. */
	session_allowed_tools?: string[];
}

/** The answer to a permission request. */
export interface PermissionDecisionRequest {
	session_id: string;
	tool_call_id: string;
	decision: 'allow' | 'deny';
	scope: 'once' | 'session';
}

/** One SSE event on the stream of a turn: {"type":"<name>","data":{...}}.
 * `data` stays loosely typed at the envelope level — narrow via the
 * payload interfaces below after switching on `type`. Unknown types must
 * be tolerated (forward compatibility). */
export interface ChatEvent {
	type: string;
	data: unknown;
}

// --- Payloads for the events the extension renders (docs/reference/API.md table). ---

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
	data: unknown;
	error?: string;
}

export interface PermissionRequestEventData {
	tool_name: string;
	args: unknown;
	/** Human-readable description of the pending call. */
	message: string;
	/** Echo back in the PermissionDecisionRequest. */
	tool_call_id: string;
	/** The answer covers this request only (the proxy sets it on deletions):
	 * no session-wide answer may be offered or applied. */
	one_time_only?: boolean;
	/** For a deletion: the exact path that would be removed. */
	canonical_path?: string;
}

export interface PermissionDeniedEventData {
	tool: string;
}

export interface DoneEventData {
	/** Empty for a text-shaped turn. */
	summary: string;
	/** completed, incomplete, stopped, timed_out or failed. An older proxy
	 * omits it; read that as incomplete (docs/reference/API.md). */
	status?: string;
	/** Why the run ended with that status, for example repair_unfinished. */
	reason?: string;
}

export interface ErrorEventData {
	error: string;
}
