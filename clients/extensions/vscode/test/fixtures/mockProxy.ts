// Real http.Server fixture that answers GET /ready and GET /version the
// way atlas-proxy does. Drives integration tests of AtlasClient without
// a live proxy.

import * as http from 'node:http';
import type { AddressInfo } from 'node:net';

export interface RecordedRequest {
	method: string;
	url: string;
	headers: http.IncomingHttpHeaders;
	body: unknown;
}

export interface MockProxyOptions {
	/** Body for GET /ready (default all-true) and its status (default 200). */
	ready?: { status: number; body: unknown };
}

export class MockProxy {
	readonly requests: RecordedRequest[] = [];
	private server: http.Server | undefined;
	private options: MockProxyOptions;

	constructor(options: MockProxyOptions = {}) {
		this.options = options;
	}

	get url(): string {
		const address = this.server?.address() as AddressInfo | null;
		if (!address) {
			throw new Error('mock proxy not started');
		}
		return `http://127.0.0.1:${address.port}`;
	}

	async start(): Promise<void> {
		this.server = http.createServer((request, response) => {
			void this.handle(request, response);
		});
		await new Promise<void>((resolve) => this.server!.listen(0, '127.0.0.1', resolve));
	}

	async stop(): Promise<void> {
		const server = this.server;
		this.server = undefined;
		if (server) {
			server.closeAllConnections();
			await new Promise<void>((resolve) => server.close(() => resolve()));
		}
	}

	private async handle(request: http.IncomingMessage, response: http.ServerResponse): Promise<void> {
		const chunks: Buffer[] = [];
		for await (const chunk of request) {
			chunks.push(chunk as Buffer);
		}
		const rawBody = Buffer.concat(chunks).toString('utf-8');
		let body: unknown = undefined;
		if (rawBody !== '') {
			try {
				body = JSON.parse(rawBody);
			} catch {
				body = rawBody;
			}
		}
		this.requests.push({
			method: request.method ?? '',
			url: request.url ?? '',
			headers: request.headers,
			body,
		});

		const route = `${request.method} ${request.url}`;
		switch (route) {
			case 'GET /ready': {
				const ready = this.options.ready ?? {
					status: 200,
					body: { ready: true, inference: true, lens_ready: true, sandbox: true, v3: true },
				};
				return json(response, ready.status, ready.body);
			}
			case 'GET /version':
				return json(response, 200, {
					api_version: '1.0.0',
					protocol_version: 1,
					error_codes: ['unauthorized', 'invalid_input'],
				});
			default:
				return json(response, 404, { error: 'invalid_input', detail: `no route ${route}` });
		}
	}
}

function json(response: http.ServerResponse, status: number, body: unknown): void {
	response.writeHead(status, { 'Content-Type': 'application/json' });
	response.end(JSON.stringify(body));
}
