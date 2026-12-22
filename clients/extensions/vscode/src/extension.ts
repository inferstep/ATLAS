import * as vscode from 'vscode';
import { ChatViewProvider } from './ui/chatView';
import { DiffProvider } from './ui/diffProvider';
import { StatusBar } from './ui/statusBar';

export function activate(context: vscode.ExtensionContext) {
	const diffs = new DiffProvider();
	const chat = new ChatViewProvider(context.extensionUri, diffs, context.workspaceState);
	const statusBar = new StatusBar(() => chat.makeClient());
	chat.attachStatusBar(statusBar);

	context.subscriptions.push(
		diffs.register(),
		statusBar,

		vscode.window.registerWebviewViewProvider(ChatViewProvider.viewType, chat, {
			webviewOptions: { retainContextWhenHidden: true },
		}),

		vscode.commands.registerCommand('atlas.openChat', () => {
			void vscode.commands.executeCommand(`${ChatViewProvider.viewType}.focus`);
		}),

		vscode.commands.registerCommand('atlas.cancelTurn', () => {
			chat.cancelTurn();
		}),

		vscode.commands.registerCommand('atlas.newConversation', () => {
			chat.newConversation();
		}),

		vscode.commands.registerCommand('atlas.statusMenu', () => {
			void statusBar.showMenu();
		}),

		vscode.commands.registerCommand('atlas.refreshStatus', () => {
			void statusBar.refresh();
		}),

		// Poll interval / enabled flag changes take effect without a reload.
		vscode.workspace.onDidChangeConfiguration((event) => {
			if (event.affectsConfiguration('atlas.statusBar')) {
				statusBar.applyConfig();
			}
		}),
	);

	statusBar.start();
}

export function deactivate() {}
