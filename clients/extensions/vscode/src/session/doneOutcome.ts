// A run's outcome, from the done event (#236): without it, a stopped or failed
// run looks like a finished one. A missing status reads as incomplete.

import type { DoneEventData } from '../client/types';

/** The statuses with a style of their own in media/chat.css. */
const KNOWN_STATUSES = new Set(['completed', 'incomplete', 'stopped', 'timed_out', 'failed']);

export interface DoneOutcome {
	/** done.summary; the program sends an empty one. */
	text: string;
	/** done.status, or 'incomplete' when absent. */
	status: string;
	/** The status in words. */
	label: string;
	/** done.reason; may be empty. */
	reason: string;
	/** The CSS class suffix: the status when known, 'other' otherwise, so a
	 * value from the wire never becomes an arbitrary class name. */
	cls: string;
}

export function doneOutcome(payload: Partial<DoneEventData> | undefined): DoneOutcome {
	const status =
		typeof payload?.status === 'string' && payload.status !== '' ? payload.status : 'incomplete';
	return {
		text: typeof payload?.summary === 'string' ? payload.summary : '',
		status,
		label: status === 'timed_out' ? 'timed out' : status,
		reason: typeof payload?.reason === 'string' ? payload.reason : '',
		cls: KNOWN_STATUSES.has(status) ? status : 'other',
	};
}
