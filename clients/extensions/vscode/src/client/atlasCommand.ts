// Runs the installed `atlas` command. The command does all the work with the
// endpoint, its key and its saved turns; this file only starts it and gives its
// output, or the text for the user when it fails.

import { execFile } from 'node:child_process';
import { statSync } from 'node:fs';
import { homedir } from 'node:os';
import { delimiter, join } from 'node:path';
import { promisify } from 'node:util';

export interface AtlasCommand {
	/** The arguments, such as ['record']. The first one names the command in the messages. */
	args: string[];
	/** The setting atlas.installationFolder. When it is empty, the command runs in the home folder. */
	installationFolder: string;
	timeLimitMs: number;
	/** The text for the standard input. */
	input?: string;
	/** Variables to add to the environment of the extension. */
	env?: Record<string, string>;
	/** An abort ends the command at once. */
	signal?: AbortSignal;
}

/** The standard output, or the problem as text for the user. */
export type AtlasResult = { output: string } | { problem: string };

/** What a failed execFile throws. `code` is the exit status, or a name such as ENOENT when the command did not start. */
type ExecFailure = Error & { code?: number | string | null; killed?: boolean; signal?: string | null; stderr?: string };

export async function runAtlas(command: AtlasCommand): Promise<AtlasResult> {
	const folder = command.installationFolder || homedir();
	// A missing working folder gives the same error as a missing command, so look at it first.
	if (!isFolder(folder)) {
		return { problem: `There is no folder ${folder}. Correct the setting atlas.installationFolder.` };
	}
	const searchPath = [process.env.PATH, join(homedir(), '.local', 'bin')].filter(Boolean).join(delimiter);
	try {
		const running = promisify(execFile)('atlas', command.args, {
			cwd: folder,
			env: { ...process.env, ...command.env, PATH: searchPath },
			timeout: command.timeLimitMs,
			maxBuffer: Infinity,
			signal: command.signal,
		});
		// A command that exits before it reads its input breaks the pipe. Its exit status tells the result.
		running.child.stdin?.on('error', () => undefined);
		running.child.stdin?.end(command.input ?? '');
		return { output: (await running).stdout };
	} catch (error) {
		return { problem: problemText(command, error as ExecFailure) };
	}
}

function isFolder(path: string): boolean {
	try {
		return statSync(path).isDirectory();
	} catch {
		return false;
	}
}

function problemText(command: AtlasCommand, failure: ExecFailure): string {
	const name = `atlas ${command.args[0]}`;
	if (failure.killed) {
		return `${name} gave no answer in ${command.timeLimitMs / 1000} s.`;
	}
	if (failure.code === 'ENOENT') {
		return 'The atlas command is not on PATH and not in ~/.local/bin. Install the ATLAS command, then try again.';
	}
	if (typeof failure.code === 'string') {
		return `Cannot run ${name}: ${failure.message}`;
	}
	const lastLine = failure.stderr?.trim().split('\n').pop()?.trim();
	const problem = lastLine || `${name} exited with status ${failure.code ?? failure.signal}.`;
	if (command.installationFolder) {
		return problem;
	}
	return `${problem}\nThe setting atlas.installationFolder is empty, so atlas ran in your home folder. Set it to the folder where ATLAS is installed.`;
}
