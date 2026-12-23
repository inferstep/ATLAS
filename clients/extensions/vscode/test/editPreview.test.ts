// Unit tests for the permission-time edit predictions of write_file and
// edit_file.

import { describe, expect, it } from 'vitest';
import { editTargetPath, predictEdit } from '../src/session/editPreview';

describe('editTargetPath', () => {
	it.each([
		['write_file', { path: 'a.py', content: 'x' }, 'a.py'],
		['edit_file', { path: 'a.py' }, 'a.py'],
		// Not a file-edit tool.
		['delete_file', { path: 'a.py' }, undefined],
		// Malformed args.
		['write_file', null, undefined],
		['write_file', { path: 42 }, undefined],
	])('%s %j targets %s', (tool, args, path) => {
		expect(editTargetPath(tool, args)).toBe(path);
	});
});

describe('predictEdit: write_file', () => {
	it('new file: empty left, content right, exact', () => {
		const p = predictEdit('write_file', { path: 'new.py', content: 'x = 1\n' }, undefined)!;
		expect(p).toMatchObject({ kind: 'file', left: '', right: 'x = 1\n', approximate: false });
		expect(p.note).toBe('new file');
	});

	it('existing file: current left, content right', () => {
		const p = predictEdit('write_file', { path: 'a.py', content: 'new' }, 'old')!;
		expect(p).toMatchObject({ kind: 'file', left: 'old', right: 'new', approximate: false });
		expect(p.note).toBeUndefined();
	});

	it('missing content field is not previewable', () => {
		expect(predictEdit('write_file', { path: 'a.py' }, 'old')).toBeUndefined();
	});
});

describe('predictEdit: edit_file', () => {
	it('unique old_str: exact single-occurrence replacement', () => {
		const p = predictEdit('edit_file', { path: 'a.txt', old_str: 'aa', new_str: 'bb' }, 'aa x cc')!;
		expect(p).toMatchObject({ kind: 'file', approximate: false, right: 'bb x cc' });
	});

	it('multi-match without replace_all is approximate, because the edit will fail', () => {
		const p = predictEdit('edit_file', { path: 'a.txt', old_str: 'aa', new_str: 'bb' }, 'aa x aa')!;
		expect(p).toMatchObject({ kind: 'file', approximate: true, right: 'bb x aa' });
		expect(p.note).toContain('matches 2 locations');
		expect(p.note).toContain('will fail');
	});

	it('replace_all replaces every occurrence', () => {
		const p = predictEdit('edit_file', { path: 'a.txt', old_str: 'aa', new_str: 'bb', replace_all: true }, 'aa x aa')!;
		expect(p.right).toBe('bb x bb');
		expect(p.approximate).toBe(false);
	});

	it('splices new_str literally (no $-pattern semantics)', () => {
		const p = predictEdit('edit_file', { path: 'a.txt', old_str: 'X', new_str: "$& $' $1", replace_all: false }, 'a X b')!;
		expect(p.right).toBe("a $& $' $1 b");
	});

	it('old_str not found: snippet diff plus note', () => {
		const p = predictEdit('edit_file', { path: 'a.txt', old_str: 'zz', new_str: 'bb' }, 'aa x aa')!;
		expect(p).toMatchObject({ kind: 'snippet', left: 'zz', right: 'bb', approximate: true });
		expect(p.note).toContain('old_str not found');
	});

	it('file missing locally: snippet diff plus workspace note', () => {
		const p = predictEdit('edit_file', { path: 'a.txt', old_str: 'zz', new_str: 'bb' }, undefined)!;
		expect(p.kind).toBe('snippet');
		expect(p.note).toContain('not found in this workspace');
	});
});
