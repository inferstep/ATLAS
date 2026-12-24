// How the extension starts the `atlas` command, and the text for each way it can
// fail. A shell script in a temporary folder stands in for the command.

import { mkdirSync, mkdtempSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { runAtlas } from '../src/client/atlasCommand';

let root: string;
let home: string;
let pathFolder: string;
let userFolder: string;

beforeEach(() => {
	root = realpathSync(mkdtempSync(join(tmpdir(), 'atlas-command-')));
	home = join(root, 'home');
	pathFolder = join(root, 'bin');
	userFolder = join(home, '.local', 'bin');
	mkdirSync(pathFolder);
	mkdirSync(userFolder, { recursive: true });
	vi.stubEnv('HOME', home);
	vi.stubEnv('PATH', `${pathFolder}:/usr/bin:/bin`);
});

afterEach(() => {
	vi.unstubAllEnvs();
	rmSync(root, { recursive: true });
});

/** Writes the shell script `script` as the `atlas` command of `folder`. */
function writeAtlas(folder: string, script: string): void {
	writeFileSync(join(folder, 'atlas'), `#!/bin/sh\n${script}\n`, { mode: 0o755 });
}

describe('where the command comes from', () => {
	it('is PATH', async () => {
		writeAtlas(pathFolder, 'echo from PATH');

		const result = await runAtlas({ args: ['record'], installationFolder: root, timeLimitMs: 10_000 });

		expect(result).toEqual({ output: 'from PATH\n' });
	});

	it('is ~/.local/bin when PATH has no atlas', async () => {
		writeAtlas(userFolder, 'echo from the home folder');

		const result = await runAtlas({ args: ['record'], installationFolder: root, timeLimitMs: 10_000 });

		expect(result).toEqual({ output: 'from the home folder\n' });
	});

	it('is PATH when both have atlas', async () => {
		writeAtlas(pathFolder, 'echo from PATH');
		writeAtlas(userFolder, 'echo from the home folder');

		const result = await runAtlas({ args: ['record'], installationFolder: root, timeLimitMs: 10_000 });

		expect(result).toEqual({ output: 'from PATH\n' });
	});
});

describe('how the command runs', () => {
	it('runs in the installation folder', async () => {
		writeAtlas(pathFolder, 'pwd');

		const result = await runAtlas({ args: ['record'], installationFolder: root, timeLimitMs: 10_000 });

		expect(result).toEqual({ output: `${root}\n` });
	});

	it('runs in the home folder when the setting is empty', async () => {
		writeAtlas(pathFolder, 'pwd');

		const result = await runAtlas({ args: ['record'], installationFolder: '', timeLimitMs: 10_000 });

		expect(result).toEqual({ output: `${home}\n` });
	});

	it('gets the arguments with no shell, the input and the added variable', async () => {
		writeAtlas(pathFolder, 'echo "$1|$2|$ATLAS_PROXY_URL"; cat');

		const result = await runAtlas({
			args: ['chat', '$(echo expanded); *'],
			installationFolder: root,
			timeLimitMs: 10_000,
			input: 'hello',
			env: { ATLAS_PROXY_URL: 'http://127.0.0.1:1234' },
		});

		expect(result).toEqual({ output: 'chat|$(echo expanded); *|http://127.0.0.1:1234\nhello' });
	});

	it('gives an output of more than 1 MiB whole', async () => {
		writeAtlas(pathFolder, "head -c 3000000 /dev/zero | tr '\\0' x");

		const result = await runAtlas({ args: ['record'], installationFolder: root, timeLimitMs: 10_000 });

		expect(result).toEqual({ output: 'x'.repeat(3_000_000) });
	});

	it('accepts a command that exits before it reads a large input', async () => {
		writeAtlas(pathFolder, 'echo done');

		const result = await runAtlas({
			args: ['chat'],
			installationFolder: root,
			timeLimitMs: 10_000,
			input: 'x'.repeat(5_000_000),
		});

		expect(result).toEqual({ output: 'done\n' });
	});
});

describe('the text for a failure', () => {
	it('is the last line of standard error that is not empty', async () => {
		writeAtlas(pathFolder, 'echo output; echo first >&2; echo "atlas record: the cause" >&2; echo >&2; exit 1');

		const result = await runAtlas({ args: ['record'], installationFolder: root, timeLimitMs: 10_000 });

		expect(result).toEqual({ problem: 'atlas record: the cause' });
	});

	it('gives the status when standard error is empty', async () => {
		writeAtlas(pathFolder, 'exit 3');

		const result = await runAtlas({ args: ['record'], installationFolder: root, timeLimitMs: 10_000 });

		expect(result).toEqual({ problem: 'atlas record exited with status 3.' });
	});

	it('has one more line that names the setting when the setting is empty', async () => {
		writeAtlas(pathFolder, 'echo "atlas record: the cause" >&2; exit 1');

		const result = await runAtlas({ args: ['record'], installationFolder: '', timeLimitMs: 10_000 });

		expect(result).toEqual({
			problem:
				'atlas record: the cause\n' +
				'The setting atlas.installationFolder is empty, so atlas ran in your home folder. Set it to the folder where ATLAS is installed.',
		});
	});

	it('names the command and the time limit', async () => {
		writeAtlas(pathFolder, 'sleep 5; echo too late');

		const result = await runAtlas({ args: ['record'], installationFolder: root, timeLimitMs: 200 });

		expect(result).toEqual({ problem: 'atlas record gave no answer in 0.2 s.' });
	});

	it('tells the user to install the command that is not found', async () => {
		const result = await runAtlas({ args: ['record'], installationFolder: root, timeLimitMs: 10_000 });

		expect(result).toEqual({
			problem: 'The atlas command is not on PATH and not in ~/.local/bin. Install the ATLAS command, then try again.',
		});
	});

	it('names the setting and the folder that does not exist', async () => {
		writeAtlas(pathFolder, 'echo not reached');

		const result = await runAtlas({ args: ['record'], installationFolder: join(root, 'gone'), timeLimitMs: 10_000 });

		expect(result).toEqual({ problem: `There is no folder ${root}/gone. Correct the setting atlas.installationFolder.` });
	});

	it('gives the reason when the system cannot start the command', async () => {
		writeAtlas(pathFolder, 'echo not reached');

		const result = await runAtlas({ args: ['record', 'a\0b'], installationFolder: root, timeLimitMs: 10_000 });

		expect(result).toEqual({ problem: expect.stringContaining('Cannot run atlas record: ') });
	});
});
