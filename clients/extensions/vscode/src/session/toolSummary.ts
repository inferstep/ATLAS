// One-line summary of a tool_result payload, for the tool chip. The answer to
// a read-only request IS the tool output, so a chip that shows only that the
// call succeeded answers nothing. A result with no known field has no summary.

/** Entry as list_files returns it. */
interface DirEntry {
	name: string;
	type?: string;
}

function asRecord(value: unknown): Record<string, unknown> | undefined {
	return typeof value === 'object' && value !== null
		? (value as Record<string, unknown>)
		: undefined;
}

/** Join names, capped, with a "+N more" tail so a big directory stays one line. */
function names(entries: DirEntry[], limit: number): string {
	const shown = entries.slice(0, limit).map((e) => (e.type === 'dir' ? `${e.name}/` : e.name));
	const rest = entries.length - shown.length;
	return rest > 0 ? `${shown.join(', ')} (+${rest} more)` : shown.join(', ');
}

export function summarizeToolResult(tool: string, data: unknown): string | undefined {
	const d = asRecord(data);
	if (!d) {
		return undefined;
	}
	// The program puts the tool's own output under `data`.
	const inner = asRecord(d.data) ?? d;

	if (Array.isArray(inner.entries)) {
		return summarizeEntries(inner.entries as DirEntry[]);
	}
	return summarizeText(inner);
}

function summarizeEntries(entries: DirEntry[]): string {
	return entries.length === 0
		? 'empty directory'
		: `${entries.length} entries: ${names(entries, 12)}`;
}

/** The first text field that is not empty: itself when it is one line, else its line count. */
function summarizeText(inner: Record<string, unknown>): string | undefined {
	for (const key of ['summary', 'content'] as const) {
		const v = inner[key];
		if (typeof v === 'string' && v.trim() !== '') {
			// A line break at the end ends the last line. It does not start a new one.
			const lines = v.replace(/\n$/, '').split('\n').length;
			return lines > 1 ? `${lines} lines` : v.trim();
		}
	}
	return undefined;
}
