// The ATLAS status bar item: /ready at a configurable interval and on an
// explicit refresh, and a click menu for the common actions.
//
// Polling pauses while a turn streams: the live SSE connection is stronger
// evidence of connectivity than a probe, and /ready makes the endpoint ask
// its engine. The item refreshes immediately when the turn ends and when
// settings change.
package com.inferstep.atlas.ui

import com.inferstep.atlas.client.AtlasClient
import com.inferstep.atlas.client.AtlasStatus
import com.inferstep.atlas.ide.AtlasProjectService
import com.inferstep.atlas.settings.AtlasSettings
import com.intellij.openapi.actionSystem.DefaultActionGroup
import com.intellij.openapi.actionSystem.impl.SimpleDataContext
import com.intellij.openapi.application.ApplicationManager
import com.intellij.openapi.project.Project
import com.intellij.openapi.ui.popup.JBPopupFactory
import com.intellij.openapi.wm.StatusBar
import com.intellij.openapi.wm.StatusBarWidget
import com.intellij.openapi.wm.StatusBarWidgetFactory
import com.intellij.util.Consumer
import com.intellij.xml.util.XmlStringUtil
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.awt.Component
import java.awt.event.MouseEvent

class AtlasStatusBarWidgetFactory : StatusBarWidgetFactory {
    override fun getId(): String = AtlasStatusBarWidget.ID

    override fun getDisplayName(): String = "ATLAS"

    override fun isEnabledByDefault(): Boolean = true

    override fun createWidget(
        project: Project,
        scope: CoroutineScope,
    ): StatusBarWidget = AtlasStatusBarWidget(project, scope)

    override fun disposeWidget(widget: StatusBarWidget) {
        widget.dispose()
    }
}

/** The tooltip is HTML, so each line is escaped: a `<` or `&` in [detail] is
 * shown as text rather than interpreted as markup. */
internal fun statusTooltip(
    detail: String,
    running: Boolean,
): String {
    val lines = mutableListOf("ATLAS endpoint: $detail")
    if (running) {
        lines += "turn in progress"
    }
    lines += "Click for actions."
    return "<html>${lines.joinToString("<br>") { XmlStringUtil.escapeString(it) }}</html>"
}

class AtlasStatusBarWidget(
    private val project: Project,
    scope: CoroutineScope,
) : StatusBarWidget,
    StatusBarWidget.TextPresentation {
    private val service = AtlasProjectService.getInstance(project)
    private val settings = AtlasSettings.getInstance()
    private val job = SupervisorJob(scope.coroutineContext[Job])
    private val widgetScope = CoroutineScope(scope.coroutineContext + job)
    private val pollLock = Mutex()

    @Volatile private var status: AtlasStatus = AtlasStatus.STARTING

    @Volatile private var detail: String = "checking…"

    @Volatile private var statusBar: StatusBar? = null

    @Volatile private var started = false

    override fun ID(): String = ID

    // Only the no-argument presentation is implemented. The PlatformType
    // overload is deprecated, and its default implementation delegates here.
    override fun getPresentation(): StatusBarWidget.WidgetPresentation = this

    override fun install(statusBar: StatusBar) {
        this.statusBar = statusBar
        if (started) {
            return
        }
        started = true
        widgetScope.launch {
            while (currentCoroutineContext().isActive) {
                poll()
                delay(settings.statusBarPollIntervalSec.toLong() * 1000L)
            }
        }
        widgetScope.launch {
            service.statusRefreshRequests.collect { poll() }
        }
        widgetScope.launch {
            var wasRunning = false
            service.session.state.collect { state ->
                if (wasRunning && !state.running) {
                    poll()
                }
                wasRunning = state.running
            }
        }
    }

    override fun getText(): String =
        when (status) {
            AtlasStatus.READY -> "ATLAS"
            AtlasStatus.STARTING -> "ATLAS · starting"
            AtlasStatus.UNREACHABLE -> "ATLAS · offline"
        }

    override fun getAlignment(): Float = Component.CENTER_ALIGNMENT

    override fun getTooltipText(): String =
        statusTooltip(
            detail = detail,
            running = service.session.state.value.running,
        )

    override fun getClickConsumer(): Consumer<MouseEvent> = Consumer { showMenu() }

    private suspend fun poll() {
        pollLock.withLock {
            if (service.session.state.value.running) {
                return
            }
            status = AtlasClient(service.connection.value.url).use { it.getReady() }
            detail = status.detail
            updateWidget()
        }
    }

    private fun updateWidget() {
        ApplicationManager.getApplication().invokeLater {
            statusBar?.updateWidget(ID)
        }
    }

    private fun showMenu() {
        val group =
            DefaultActionGroup(
                listOf(
                    OpenChatAction(),
                    CancelTurnAction(),
                    NewConversationAction(),
                    RefreshStatusAction(),
                    OpenAtlasSettingsAction(),
                ),
            )
        val popup =
            JBPopupFactory.getInstance().createActionGroupPopup(
                "ATLAS",
                group,
                SimpleDataContext.getProjectContext(project),
                JBPopupFactory.ActionSelectionAid.SPEEDSEARCH,
                false,
                null,
                -1,
            )
        val anchor = statusBar?.component ?: return
        popup.showUnderneathOf(anchor)
    }

    override fun dispose() {
        job.cancel()
        statusBar = null
    }

    companion object {
        const val ID = "AtlasStatus"
    }
}
