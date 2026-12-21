// Real http.Server fixture that answers GET /ready the way the ATLAS endpoint
// does: a status code and no body. Drives integration tests of AtlasClient
// without a live endpoint.

import * as http from 'node:http';
import type { AddressInfo } from 'node:net';

export interface RecordedRequest {
	url: string;
	headers: http.IncomingHttpHeaders;
}

export interface MockProxyOptions {
	/** Status of GET /ready (default 200). */
	readyStatus?: number;
}

export class MockProxy {
	readonly requests: RecordedRequest[] = [];
	private readonly server: http.Server;

	constructor(options: MockProxyOptions = {}) {
		this.server = http.createServer((request, response) => {
			this.requests.push({ url: request.url ?? '', headers: request.headers });
			const isReady = request.method === 'GET' && request.url === '/ready';
			response.writeHead(isReady ? (options.readyStatus ?? 200) : 404).end();
		});
	}

	get url(): string {
		return `http://127.0.0.1:${(this.server.address() as AddressInfo).port}`;
	}

	async start(): Promise<void> {
		await new Promise<void>((resolve) => this.server.listen(0, '127.0.0.1', resolve));
	}

	async stop(): Promise<void> {
		this.server.closeAllConnections();
		await new Promise<void>((resolve) => this.server.close(() => resolve()));
	}
}
