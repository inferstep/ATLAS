// The actions the IDE, the status bar menu and the tool window share.
//
// Each one delegates to AtlasProjectService, so the action and the panel
// operate the same session rather than a second copy of it.
package com.inferstep.atlas.ui

import com.inferstep.atlas.ide.AtlasProjectService
import com.intellij.openapi.actionSystem.ActionUpdateThread
import com.intellij.openapi.actionSystem.AnActionEvent
import com.intellij.openapi.project.DumbAwareAction

class OpenChatAction : DumbAwareAction() {
    override fun actionPerformed(event: AnActionEvent) {
        val project = event.project ?: return
        AtlasProjectService.getInstance(project).openChat()
    }
}

class CancelTurnAction : DumbAwareAction() {
    override fun getActionUpdateThread(): ActionUpdateThread = ActionUpdateThread.EDT

    override fun update(event: AnActionEvent) {
        val project = event.project
        event.presentation.isEnabled =
            project != null &&
            AtlasProjectService
                .getInstance(project)
                .session.state.value.running
    }

    override fun actionPerformed(event: AnActionEvent) {
        val project = event.project ?: return
        AtlasProjectService.getInstance(project).cancel()
    }
}

class NewConversationAction : DumbAwareAction() {
    override fun actionPerformed(event: AnActionEvent) {
        val project = event.project ?: return
        AtlasProjectService.getInstance(project).newConversation()
    }
}

class RefreshStatusAction : DumbAwareAction() {
    override fun actionPerformed(event: AnActionEvent) {
        val project = event.project ?: return
        AtlasProjectService.getInstance(project).requestStatusRefresh()
    }
}

class ShowSavedTurnsAction : DumbAwareAction() {
    override fun actionPerformed(event: AnActionEvent) {
        val project = event.project ?: return
        AtlasProjectService.getInstance(project).showSavedTurns()
    }
}

class SendTestMessageAction : DumbAwareAction() {
    override fun actionPerformed(event: AnActionEvent) {
        val project = event.project ?: return
        AtlasProjectService.getInstance(project).sendTestMessage()
    }
}

class OpenAtlasSettingsAction : DumbAwareAction() {
    override fun actionPerformed(event: AnActionEvent) {
        val project = event.project ?: return
        AtlasProjectService.getInstance(project).openSettings()
    }
}
