// The result of a file-writing tool call, computed from the old text of the file
// and the arguments of the call. At a permission prompt the old text comes from
// the local file, so that the user sees the diff before the answer. After the
// call it comes from the result of the harness program.
//
//   - write_file: exact (the file or empty vs `content`).
//   - edit_file: exact when old_str occurs once, or with replace_all.
//     Otherwise approximate, with a note, because the call will fail.
//
// Deliberately vscode-free so it runs under plain vitest.

/** The tools whose permission prompts and tool chips get diffs. */
export const FILE_EDIT_TOOLS = new Set(['write_file', 'edit_file']);

export interface EditPrediction {
	/** Target path exactly as the model sent it (relative to the workspace). */
	path: string;
	/** 'file': left/right are whole-file states. 'snippet': left/right are
	 * just old_str/new_str (edit_file whose old_str is absent). */
	kind: 'file' | 'snippet';
	left: string;
	right: string;
	/** True when the prediction is a best-effort guess rather than the exact
	 * post-state (an edit_file call that will fail). */
	approximate: boolean;
	note?: string;
}

function stringField(args: unknown, key: string): string | undefined {
	if (typeof args !== 'object' || args === null) {
		return undefined;
	}
	const value = (args as Record<string, unknown>)[key];
	return typeof value === 'string' ? value : undefined;
}

/** Path a file-edit tool call targets, or undefined for other tools /
 * malformed args. Used to read the local file for a permission prompt. */
export function editTargetPath(tool: string, args: unknown): string | undefined {
	if (!FILE_EDIT_TOOLS.has(tool)) {
		return undefined;
	}
	return stringField(args, 'path');
}

/** Predict the post-edit file state. `current` is the old text of the file, or
 * undefined when the file does not exist in this workspace. Returns undefined
 * for non-edit tools or args missing required fields. */
export function predictEdit(tool: string, args: unknown, current: string | undefined): EditPrediction | undefined {
	const path = editTargetPath(tool, args);
	if (path === undefined) {
		return undefined;
	}
	switch (tool) {
		case 'write_file': {
			const content = stringField(args, 'content');
			if (content === undefined) {
				return undefined;
			}
			return {
				path,
				kind: 'file',
				left: current ?? '',
				right: content,
				approximate: false,
				note: current === undefined ? 'new file' : undefined,
			};
		}
		case 'edit_file': {
			const oldStr = stringField(args, 'old_str');
			const newStr = stringField(args, 'new_str');
			if (oldStr === undefined || newStr === undefined) {
				return undefined;
			}
			return predictEditFile(path, current, oldStr, newStr, isReplaceAll(args));
		}
		default:
			return undefined;
	}
}

function isReplaceAll(args: unknown): boolean {
	if (typeof args !== 'object' || args === null) {
		return false;
	}
	return (args as Record<string, unknown>)['replace_all'] === true;
}

function predictEditFile(
	path: string,
	current: string | undefined,
	oldStr: string,
	newStr: string,
	replaceAll: boolean,
): EditPrediction {
	if (current === undefined) {
		return {
			path,
			kind: 'snippet',
			left: oldStr,
			right: newStr,
			approximate: true,
			note: 'target file not found in this workspace — showing old_str vs new_str',
		};
	}
	const index = current.indexOf(oldStr);
	if (oldStr === '' || index === -1) {
		return {
			path,
			kind: 'snippet',
			left: oldStr,
			right: newStr,
			approximate: true,
			note: 'old_str not found in the file — showing old_str vs new_str (this edit will likely fail)',
		};
	}
	// split/join instead of String.replace: the replacement string must be
	// spliced literally ($& and friends have no meaning here).
	if (replaceAll) {
		return { path, kind: 'file', left: current, right: current.split(oldStr).join(newStr), approximate: false };
	}
	// Without replace_all the tool requires a unique match, so a splice of the
	// first occurrence labeled exact would show a diff that can never apply.
	const count = current.split(oldStr).length - 1;
	if (count > 1) {
		return {
			path,
			kind: 'file',
			left: current,
			right: current.slice(0, index) + newStr + current.slice(index + oldStr.length),
			approximate: true,
			note: `old_str matches ${count} locations — the tool needs a unique match, so this edit will fail (showing the first occurrence)`,
		};
	}
	const right = current.slice(0, index) + newStr + current.slice(index + oldStr.length);
	return { path, kind: 'file', left: current, right, approximate: false };
}
