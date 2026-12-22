// Status bar item fed by a GET /ready poll. Polling pauses while a turn is
// streaming (the SSE connection is proof of connectivity, and /ready makes
// the endpoint ask its engine).

import * as vscode from 'vscode';
import type { AtlasClient, EndpointState } from '../client/atlasClient';

/** Gives a client for the current settings. */
export type ClientFactory = () => AtlasClient;

/** The tooltip text for each state. */
const STATE_DETAILS: Record<EndpointState, string> = {
	ready: 'ready',
	starting: 'starting, the engine does not answer yet',
	unreachable: 'not reachable',
};

export class StatusBar implements vscode.Disposable {
	private readonly item: vscode.StatusBarItem;
	private timer: NodeJS.Timeout | undefined;
	private streaming = false;
	private disposed = false;

	constructor(private readonly clientFactory: ClientFactory) {
		this.item = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 100);
		this.item.name = 'ATLAS';
		this.item.command = 'atlas.statusMenu';
		this.render('starting', 'checking…');
	}

	/** Start polling (config-gated). */
	start(): void {
		this.applyConfig();
	}

	/** Chat view signals: pause the poll while a turn streams. */
	setStreaming(streaming: boolean): void {
		this.streaming = streaming;
		if (!streaming) {
			void this.poll(); // refresh promptly after the turn ends
		}
	}

	/** Re-read config (enabled flag + interval) and restart the timer. */
	applyConfig(): void {
		if (this.timer !== undefined) {
			clearInterval(this.timer);
			this.timer = undefined;
		}
		const config = vscode.workspace.getConfiguration('atlas');
		if (!config.get<boolean>('statusBar.enabled', true)) {
			this.item.hide();
			return;
		}
		this.item.show();
		const intervalSec = Math.max(5, config.get<number>('statusBar.pollIntervalSec', 15));
		this.timer = setInterval(() => void this.poll(), intervalSec * 1000);
		void this.poll();
	}

	/** Manual refresh: poll /ready now. */
	async refresh(): Promise<void> {
		await this.poll();
	}

	private async poll(): Promise<void> {
		if (this.streaming || this.disposed) {
			return;
		}
		const state = await this.clientFactory().getReady();
		this.render(state, STATE_DETAILS[state]);
	}

	private render(state: EndpointState, detail: string): void {
		switch (state) {
			case 'ready':
				this.item.text = '$(check) ATLAS';
				this.item.backgroundColor = undefined;
				break;
			case 'starting':
				this.item.text = '$(sync~spin) ATLAS';
				this.item.backgroundColor = undefined;
				break;
			case 'unreachable':
				this.item.text = '$(warning) ATLAS';
				this.item.backgroundColor = new vscode.ThemeColor('statusBarItem.warningBackground');
				break;
		}
		this.item.tooltip = `ATLAS endpoint: ${detail}`;
	}

	/** Status bar click → quick pick of the useful actions. */
	async showMenu(): Promise<void> {
		const picked = await vscode.window.showQuickPick(
			[
				{ label: '$(comment-discussion) Open Chat', action: 'chat' },
				{ label: '$(refresh) Refresh Status', action: 'refresh' },
				{ label: '$(gear) ATLAS Settings', action: 'settings' },
			],
			{ placeHolder: this.item.tooltip?.toString() },
		);
		switch (picked?.action) {
			case 'chat':
				void vscode.commands.executeCommand('atlas.openChat');
				break;
			case 'refresh':
				void this.refresh();
				break;
			case 'settings':
				void vscode.commands.executeCommand('workbench.action.openSettings', '@ext:atlas.atlas-vscode');
				break;
		}
	}

	dispose(): void {
		this.disposed = true;
		if (this.timer !== undefined) {
			clearInterval(this.timer);
		}
		this.item.dispose();
	}
}
