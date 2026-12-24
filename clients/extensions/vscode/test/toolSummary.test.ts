// The one-line summary of a tool result, which the tool chip shows.

import { describe, expect, it } from 'vitest';
import { summarizeToolResult } from '../src/session/toolSummary';

/** tool_result as the program sends it: the tool's own output nested in `data`. */
function payload(data: unknown) {
	return { tool: 'list_files', success: true, data };
}

describe('summarizeToolResult', () => {
	it('answers a directory listing with the entries', () => {
		const s = summarizeToolResult('list_files', payload({
			entries: [
				{ name: 'app.py', type: 'file' },
				{ name: 'src', type: 'dir' },
			],
		}))!;
		expect(s).toContain('2 entries');
		expect(s).toContain('app.py');
		expect(s).toContain('src/'); // directories marked
	});

	it('caps a large listing instead of flooding the chip', () => {
		const entries = Array.from({ length: 40 }, (_, i) => ({ name: `f${i}.py`, type: 'file' }));
		const s = summarizeToolResult('list_files', payload({ entries }))!;
		expect(s).toContain('40 entries');
		expect(s).toContain('+28 more');
		expect(s.split('\n')).toHaveLength(1);
	});

	it.each([
		// Says so rather than rendering nothing.
		['an empty directory', 'empty directory', 'list_files', payload({ entries: [] })],
		['file content', '3 lines', 'read_file', payload({ content: 'a\nb\nc' })],
		['file content that ends with a line break', '3 lines', 'read_file', payload({ content: 'a\nb\nc\n' })],
		['the summary of a change', 'wrote a.py', 'write_file', payload({ summary: 'wrote a.py' })],
		// No summary rather than an invented one.
		['a shape it does not know', undefined, 'future_tool', payload({ weird: true })],
		['no payload', undefined, 'x', undefined],
		['blank output', undefined, 'x', payload({ content: '   ' })],
	])('summarizes %s as %j', (_case, summary, tool, result) => {
		expect(summarizeToolResult(tool, result)).toBe(summary);
	});
});
