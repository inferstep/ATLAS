// When the status bar polls GET /ready, and what it shows for each state.

import { describe, expect, it, vi } from 'vitest';

const item = vi.hoisted(() => ({
	text: '',
	tooltip: '',
	name: '',
	command: '',
	backgroundColor: undefined as unknown,
	show: () => undefined,
	hide: () => undefined,
	dispose: () => undefined,
}));

vi.mock('vscode', () => ({
	window: { createStatusBarItem: () => item },
	StatusBarAlignment: { Right: 2 },
	ThemeColor: class {},
	workspace: { getConfiguration: () => ({ get: (_key: string, fallback: unknown) => fallback }) },
}));

import type { AtlasClient, EndpointState } from '../src/client/atlasClient';
import { StatusBar } from '../src/ui/statusBar';

// While a turn streams the bar does not poll: the stream shows the proxy is up.
describe('the polls of /ready', () => {
	it.each([
		['start polls at once', (bar: StatusBar) => bar.start(), 1],
		['a config change polls at once', (bar: StatusBar) => bar.applyConfig(), 1],
		['the start of a turn does not poll', (bar: StatusBar) => bar.setStreaming(true), 0],
		['the end of a turn polls at once', (bar: StatusBar) => bar.setStreaming(false), 1],
	])('%s', async (_case, trigger, expectedPolls) => {
		let polls = 0;
		const client = {
			getReady: () => {
				polls++;
				return Promise.resolve('ready');
			},
		} as unknown as AtlasClient;
		const bar = new StatusBar(() => client);

		trigger(bar);
		// The poll runs in the background; let it reach the client.
		await new Promise((resolve) => setTimeout(resolve, 0));
		bar.dispose();

		expect(polls).toBe(expectedPolls);
	});
});

describe('what the status bar shows', () => {
	it.each<[EndpointState, string, string]>([
		['ready', '$(check) ATLAS', 'ATLAS endpoint: ready'],
		['starting', '$(sync~spin) ATLAS', 'ATLAS endpoint: starting, the engine does not answer yet'],
		['unreachable', '$(warning) ATLAS', 'ATLAS endpoint: not reachable'],
	])('for %s', async (state, text, tooltip) => {
		const client = { getReady: () => Promise.resolve(state) } as unknown as AtlasClient;
		const bar = new StatusBar(() => client);

		await bar.refresh();
		bar.dispose();

		expect(item.text).toBe(text);
		expect(item.tooltip).toBe(tooltip);
	});
});
