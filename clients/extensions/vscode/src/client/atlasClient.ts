// HTTP client for the status routes of the atlas-proxy: /ready and /version.
// Zero runtime deps — Node 18+ global fetch. No vscode imports so the
// mock-proxy integration tests run under plain vitest.
// Authorization: Bearer <token> goes on every request when a token is set.

import type { ErrorEnvelope, ReadyResponse, VersionResponse } from './types';

export interface AtlasClientOptions {
	/** Base URL of the proxy, e.g. http://localhost:8090. */
	baseUrl: string;
	/** Bearer token; empty string sends no Authorization header. */
	token?: string;
}

/** Error carrying the proxy's stable error envelope when one was parseable.
 * Callers switch on `code` (closed set), never on the human `detail`. */
export class AtlasApiError extends Error {
	readonly status: number;
	readonly code: string;
	readonly detail: string;

	constructor(status: number, envelope: Partial<ErrorEnvelope>, fallbackBody: string) {
		const code = envelope.error ?? '';
		const detail = envelope.detail ?? fallbackBody;
		super(code ? `${code}: ${detail}` : `HTTP ${status}: ${detail}`);
		this.name = 'AtlasApiError';
		this.status = status;
		this.code = code;
		this.detail = detail;
	}
}

async function toApiError(response: Response): Promise<AtlasApiError> {
	const body = await response.text().catch(() => '');
	let envelope: Partial<ErrorEnvelope> = {};
	try {
		envelope = JSON.parse(body) as ErrorEnvelope;
	} catch {
		// non-JSON body (reverse proxy error page etc.) — keep raw text
	}
	return new AtlasApiError(response.status, envelope, body.trim());
}

export class AtlasClient {
	private readonly baseUrl: string;
	private readonly token: string;

	constructor(options: AtlasClientOptions) {
		this.baseUrl = options.baseUrl.replace(/\/+$/, '');
		this.token = options.token ?? '';
	}

	private headers(json = true): Record<string, string> {
		const headers: Record<string, string> = {};
		if (json) {
			headers['Content-Type'] = 'application/json';
		}
		if (this.token !== '') {
			headers['Authorization'] = `Bearer ${this.token}`;
		}
		return headers;
	}

	/**
	 * GET /ready. Returns the gate body for both 200 and 503 (same shape).
	 * Network failure throws — the status bar maps that to "unreachable".
	 */
	async getReady(): Promise<ReadyResponse> {
		const response = await fetch(`${this.baseUrl}/ready`, {
			method: 'GET',
			headers: this.headers(false),
		});
		if (response.ok || response.status === 503) {
			return (await response.json()) as ReadyResponse;
		}
		throw await toApiError(response);
	}

	/** GET /version — api_version, protocol_version, error_codes. */
	async getVersion(): Promise<VersionResponse> {
		const response = await fetch(`${this.baseUrl}/version`, {
			method: 'GET',
			headers: this.headers(false),
		});
		if (!response.ok) {
			throw await toApiError(response);
		}
		return (await response.json()) as VersionResponse;
	}
}
