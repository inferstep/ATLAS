// Unit tests for describeForLog.

import { describe, expect, it } from 'vitest';
import { describeForLog } from '../src/util/errors';

describe('describeForLog', () => {
	it('keeps an Error readable where JSON.stringify would not', () => {
		// This is the whole reason it exists.
		expect(JSON.stringify(new Error('fetch failed'))).toBe('{}');
		expect(describeForLog(new Error('fetch failed'))).toContain('fetch failed');
	});

	it('surfaces the code of the cause, which is the actionable part', () => {
		// "fetch failed" cannot distinguish a dead proxy from a wrong URL.
		// The cause can.
		const refused = new TypeError('fetch failed');
		(refused as { cause?: unknown }).cause = Object.assign(
			new Error('connect ECONNREFUSED 127.0.0.1:8090'), { code: 'ECONNREFUSED' });
		const line = describeForLog(refused);
		expect(line).toContain('fetch failed');
		expect(line).toContain('ECONNREFUSED');

		const dns = new TypeError('fetch failed');
		(dns as { cause?: unknown }).cause = Object.assign(
			new Error('getaddrinfo ENOTFOUND nope'), { code: 'ENOTFOUND' });
		expect(describeForLog(dns)).toContain('ENOTFOUND');
	});

	it('handles a cause that is not an Error', () => {
		const e = new Error('boom');
		(e as { cause?: unknown }).cause = 'plain string cause';
		expect(describeForLog(e)).toContain('plain string cause');
	});

	it('passes strings through and survives unserializable input', () => {
		expect(describeForLog('already a string')).toBe('already a string');
		const cyclic: Record<string, unknown> = {};
		cyclic.self = cyclic;
		expect(() => describeForLog(cyclic)).not.toThrow();
		expect(describeForLog(undefined)).toBeTypeOf('string');
	});
});
