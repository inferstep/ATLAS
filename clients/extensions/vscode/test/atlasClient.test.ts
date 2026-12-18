// Integration tests for AtlasClient against the mockProxy fixture:
// /ready 200 and 503, bearer auth, an error envelope, /version, a non-JSON
// error page and the base URL.

import { afterEach, describe, expect, it, vi } from 'vitest';
import { AtlasApiError, AtlasClient } from '../src/client/atlasClient';
import { MockProxy } from './fixtures/mockProxy';

let proxy: MockProxy | undefined;

afterEach(async () => {
	vi.unstubAllGlobals();
	await proxy?.stop();
	proxy = undefined;
});

async function startProxy(options: ConstructorParameters<typeof MockProxy>[0] = {}): Promise<MockProxy> {
	proxy = new MockProxy(options);
	await proxy.start();
	return proxy;
}

describe('AtlasClient.getReady', () => {
	it.each([
		{ status: 200, body: { ready: true, inference: true, lens_ready: true, sandbox: true, v3: true } },
		{ status: 503, body: { ready: false, inference: true, lens_ready: false, sandbox: true, v3: true } },
	])('returns the gate body on $status', async (ready) => {
		const mock = await startProxy({ ready });
		const client = new AtlasClient({ baseUrl: mock.url });
		await expect(client.getReady()).resolves.toEqual(ready.body);
	});

	it.each([
		['sends the bearer token', 'sk-test', 'Bearer sk-test'],
		['omits the Authorization header when no token is set', undefined, undefined],
	])('%s', async (_name, token, authorization) => {
		const mock = await startProxy();
		const client = new AtlasClient({ baseUrl: mock.url, token });

		await client.getReady();
		expect(mock.requests.map((request) => request.headers.authorization)).toEqual([authorization]);
	});

	it('throws AtlasApiError with the envelope code on another status', async () => {
		const mock = await startProxy({
			ready: { status: 401, body: { error: 'unauthorized', detail: 'bad token', api_version: '1.0.0' } },
		});
		const client = new AtlasClient({ baseUrl: mock.url });

		const error = await client.getReady().catch((thrown: unknown) => thrown);
		expect(error).toBeInstanceOf(AtlasApiError);
		expect(error).toMatchObject({ status: 401, code: 'unauthorized', detail: 'bad token' });
	});
});

describe('AtlasClient.getVersion', () => {
	it('returns version info', async () => {
		const mock = await startProxy();
		const client = new AtlasClient({ baseUrl: mock.url });
		await expect(client.getVersion()).resolves.toMatchObject({ api_version: '1.0.0', protocol_version: 1 });
	});

	it('keeps the code empty and the raw text as detail on a non-JSON error body', async () => {
		// An error page from a reverse proxy in front of the ATLAS proxy. The
		// mock proxy answers JSON only, so a stand-in fetch gives this answer.
		vi.stubGlobal('fetch', async () => new Response('Bad Gateway', { status: 502 }));
		const client = new AtlasClient({ baseUrl: 'http://atlas.invalid' });

		const error = await client.getVersion().catch((thrown: unknown) => thrown);
		expect(error).toBeInstanceOf(AtlasApiError);
		expect(error).toMatchObject({ status: 502, code: '', detail: 'Bad Gateway' });
	});
});

describe('AtlasClient base URL handling', () => {
	it('strips trailing slashes from the base URL', async () => {
		const mock = await startProxy();
		const client = new AtlasClient({ baseUrl: `${mock.url}///` });
		await client.getVersion();
		expect(mock.requests[0].url).toBe('/version');
	});
});
