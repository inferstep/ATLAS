// The size rules of the lint job, tried on code written for the test: a
// function over a limit is an error in a file the settings do not list, a
// function at the limit is not, and a listed file's number is no larger
// than its largest function needs.

import { readFileSync, readdirSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { ESLint, type Linter } from 'eslint';
import { beforeAll, describe, expect, it } from 'vitest';

const ROOT = resolve(__dirname, '..');
const LINES = 'max-lines-per-function';
const COMPLEXITY = 'complexity';
const COGNITIVE = 'sonarjs/cognitive-complexity';
const NEW_FILE = 'src/aNewFile.ts';

type Limits = { lines: number; complexity: number; cognitive: number };

/** The size rules in the settings that ESLint calculates for a file: the severity, then the limit. */
type SizeRules = {
	[LINES]: [Linter.RuleSeverity, { max: number }];
	[COMPLEXITY]: [Linter.RuleSeverity, { max: number }];
	[COGNITIVE]: [Linter.RuleSeverity, number];
};

/** What a file may hold when the settings do not list it. */
const LIMITS: Limits = { lines: 100, complexity: 15, cognitive: 15 };

const sizeRules = (limits: Limits): Linter.RulesRecord => ({
	[LINES]: ['error', { max: limits.lines }],
	[COMPLEXITY]: ['error', { max: limits.complexity, variant: 'modified' }],
	[COGNITIVE]: ['error', limits.cognitive],
});

const defaultLinter = new ESLint({ cwd: ROOT });

/** The size rules `code` breaks as the file `file`; `limits` replaces the file's own. */
async function broken(code: string, file = NEW_FILE, limits?: Limits): Promise<string[]> {
	const eslint = limits ? new ESLint({ cwd: ROOT, overrideConfig: { rules: sizeRules(limits) } }) : defaultLinter;
	const [result] = await eslint.lintText(code, { filePath: join(ROOT, file) });
	return result.messages
		.filter((message) => message.severity === 2)
		.map((message) => message.ruleId ?? '')
		.filter((rule) => rule === LINES || rule === COMPLEXITY || rule === COGNITIVE);
}

/** A function that spans `lines` lines. */
function functionOfLines(lines: number): string {
	const body = Array.from({ length: lines - 3 }, (_, i) => `\tvalue += ${i};`);
	return ['export function long(value: number): number {', ...body, '\treturn value;', '}', ''].join('\n');
}

/** A function of the given complexity: one path, and one more for each `if`. */
function functionOfComplexity(complexity: number): string {
	const ifs = Array.from({ length: complexity - 1 }, (_, i) => `\tif (value === ${i}) { return ${i}; }`);
	return ['export function branchy(value: number): number {', ...ifs, '\treturn value;', '}', ''].join('\n');
}

/**
 * A function of the given cognitive complexity, with few paths: each `if`
 * counts 1, and its `else` counts 1 more and adds no path.
 */
function functionOfCognitive(cognitive: number): string {
	const pairs = Array.from(
		{ length: Math.floor(cognitive / 2) },
		(_, i) => `\tif (value === ${i}) { value += 1; } else { value -= 1; }`,
	);
	const odd = cognitive % 2 === 1 ? ['\tif (value > 0) { value = 0; }'] : [];
	return ['export function tangled(value: number): number {', ...pairs, ...odd, '\treturn value;', '}', ''].join('\n');
}

/** The extension's code: each .ts file under src, and each .js file of the webview in media. */
function sourceFiles(): string[] {
	const src = (readdirSync(join(ROOT, 'src'), { recursive: true }) as string[])
		.filter((name) => name.endsWith('.ts'))
		.map((name) => join('src', name));
	const media = readdirSync(join(ROOT, 'media'))
		.filter((name) => name.endsWith('.js'))
		.map((name) => join('media', name));
	return [...src, ...media].map((name) => name.replaceAll('\\', '/')).sort();
}

// Loads the ESLint configuration and plugins before the first test timer starts.
beforeAll(async () => {
	await defaultLinter.lintText('', { filePath: join(ROOT, NEW_FILE) });
}, 30_000);

describe('size rules, in a file the settings do not list', () => {
	it('accepts a function at the line limit and refuses one line more', async () => {
		expect(await broken(functionOfLines(LIMITS.lines))).toEqual([]);
		expect(await broken(functionOfLines(LIMITS.lines + 1))).toEqual([LINES]);
	});

	it('accepts a function at the complexity limit and refuses one decision more', async () => {
		expect(await broken(functionOfComplexity(LIMITS.complexity))).toEqual([]);
		expect(await broken(functionOfComplexity(LIMITS.complexity + 1))).toEqual([COMPLEXITY]);
	});

	it('accepts a function at the cognitive complexity limit and refuses one more', async () => {
		expect(await broken(functionOfCognitive(LIMITS.cognitive))).toEqual([]);
		expect(await broken(functionOfCognitive(LIMITS.cognitive + 1))).toEqual([COGNITIVE]);
	});

	it('counts a switch once, however many cases it has', async () => {
		const cases = Array.from({ length: LIMITS.complexity * 2 }, (_, i) => `\t\tcase ${i}: return ${i};`);
		const code = [
			'export function chosen(value: number): number {',
			'\tswitch (value) {',
			...cases,
			'\t\tdefault: return -1;',
			'\t}',
			'}',
			'',
		].join('\n');
		expect(await broken(code)).toEqual([]);
	});
});

// Each test here runs ESLint on the extension's source files, which can take more than the default 5 seconds on a busy computer.
describe('size rules, in the files the settings list', { timeout: 30_000 }, () => {
	it('gives a listed file no more room than its largest function needs', async () => {
		// A listed limit is loose when the file's code passes one below it.
		const loose: string[] = [];
		for (const file of sourceFiles()) {
			const config = await defaultLinter.calculateConfigForFile(join(ROOT, file));
			const rules = config?.rules as SizeRules;
			const own: Limits = {
				lines: rules[LINES][1].max,
				complexity: rules[COMPLEXITY][1].max,
				cognitive: rules[COGNITIVE][1],
			};
			const code = readFileSync(join(ROOT, file), 'utf8');
			if (own.lines > LIMITS.lines && !(await broken(code, file, { ...own, lines: own.lines - 1 })).includes(LINES)) {
				loose.push(`${file}: ${LINES} is ${own.lines}, and no function in the file is that long. Lower the number in eslint.config.mjs.`);
			}
			if (own.complexity > LIMITS.complexity && !(await broken(code, file, { ...own, complexity: own.complexity - 1 })).includes(COMPLEXITY)) {
				loose.push(`${file}: ${COMPLEXITY} is ${own.complexity}, and no function in the file is that complex. Lower the number in eslint.config.mjs.`);
			}
			if (own.cognitive > LIMITS.cognitive && !(await broken(code, file, { ...own, cognitive: own.cognitive - 1 })).includes(COGNITIVE)) {
				loose.push(`${file}: ${COGNITIVE} is ${own.cognitive}, and no function in the file is that hard to follow. Lower the number in eslint.config.mjs.`);
			}
		}
		expect(loose).toEqual([]);
	});

	it('finds no size error in the code as it is', async () => {
		const withErrors: string[] = [];
		for (const file of sourceFiles()) {
			const rules = await broken(readFileSync(join(ROOT, file), 'utf8'), file);
			if (rules.length > 0) {
				withErrors.push(`${file}: ${rules.join(', ')}`);
			}
		}
		expect(withErrors).toEqual([]);
	});
});
