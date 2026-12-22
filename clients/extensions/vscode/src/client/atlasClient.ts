// HTTP client for the status route of the ATLAS endpoint: GET /ready.
// Zero runtime deps — Node 18+ global fetch. No vscode imports so the
// mock-proxy integration tests run under plain vitest.

/** The endpoint waits up to 5 seconds for the engine before it answers 503,
 * so a shorter limit here would show a hung engine as "not reachable". */
const READY_TIMEOUT_MS = 10_000;

export interface AtlasClientOptions {
	/** Base URL of the endpoint, e.g. http://127.0.0.1:8090. */
	baseUrl: string;
}

/** What GET /ready says: `starting` means that the endpoint runs, but its
 * engine does not answer yet. */
export type EndpointState = 'ready' | 'starting' | 'unreachable';

export class AtlasClient {
	private readonly baseUrl: string;

	constructor(options: AtlasClientOptions) {
		this.baseUrl = options.baseUrl.replace(/\/+$/, '');
	}

	/** GET /ready. The status code is the whole answer: the endpoint sends no body. */
	async getReady(): Promise<EndpointState> {
		let status: number;
		try {
			const response = await fetch(`${this.baseUrl}/ready`, { signal: AbortSignal.timeout(READY_TIMEOUT_MS) });
			status = response.status;
		} catch {
			return 'unreachable';
		}
		switch (status) {
			case 200:
				return 'ready';
			case 503:
				return 'starting';
			default:
				return 'unreachable';
		}
	}
}
