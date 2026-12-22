// Integration tests for AtlasClient against the mockProxy fixture: the state
// that each answer of GET /ready gives, and the request itself.

import * as http from 'node:http';
import type { AddressInfo } from 'node:net';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AtlasClient } from '../src/client/atlasClient';
import { MockProxy } from './fixtures/mockProxy';

describe('AtlasClient.getReady', () => {
	afterEach(() => {
		vi.restoreAllMocks();
	});

	it.each([
		[200, 'ready'],
		[503, 'starting'],
		[404, 'unreachable'],
	])('reads status %i with an empty body as %s', async (status, state) => {
		const mock = new MockProxy({ readyStatus: status });
		await mock.start();

		const answer = await new AtlasClient({ baseUrl: mock.url }).getReady();
		await mock.stop();

		expect(answer).toBe(state);
	});

	it('reads a closed port as unreachable', async () => {
		const mock = new MockProxy();
		await mock.start();
		const closedUrl = mock.url;
		await mock.stop();

		await expect(new AtlasClient({ baseUrl: closedUrl }).getReady()).resolves.toBe('unreachable');
	});

	it('reads no answer within the time limit as unreachable', async () => {
		const silent = http.createServer(() => undefined);
		await new Promise<void>((resolve) => silent.listen(0, '127.0.0.1', resolve));
		const { port } = silent.address() as AddressInfo;
		const timeout = AbortSignal.timeout.bind(AbortSignal);
		vi.spyOn(AbortSignal, 'timeout').mockImplementation(() => timeout(50));

		const answer = await new AtlasClient({ baseUrl: `http://127.0.0.1:${port}` }).getReady();
		silent.closeAllConnections();
		silent.close();

		expect(answer).toBe('unreachable');
	});

	it('sends no Authorization header, and strips trailing slashes from the base URL', async () => {
		const mock = new MockProxy();
		await mock.start();

		await new AtlasClient({ baseUrl: `${mock.url}///` }).getReady();
		await mock.stop();

		expect(mock.requests).toHaveLength(1);
		expect(mock.requests[0].url).toBe('/ready');
		expect(mock.requests[0].headers).not.toHaveProperty('authorization');
	});
});
