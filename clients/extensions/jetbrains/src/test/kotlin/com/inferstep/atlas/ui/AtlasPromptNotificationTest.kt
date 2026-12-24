package com.inferstep.atlas.ui

import com.inferstep.atlas.protocol.AgentRequest
import com.inferstep.atlas.protocol.ChatEvent
import com.inferstep.atlas.protocol.PermissionRequestPayload
import com.inferstep.atlas.session.ChatSession
import com.inferstep.atlas.session.PendingPermission
import com.inferstep.atlas.session.TurnClient
import com.intellij.notification.Notification
import com.intellij.notification.Notifications
import com.intellij.testFramework.PlatformTestUtil
import com.intellij.testFramework.fixtures.BasePlatformTestCase
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.emptyFlow

/** The tests put the prompt into the session themselves, so no turn runs. */
private object IdleClient : TurnClient {
    override fun agentTurn(request: AgentRequest): Flow<ChatEvent> = emptyFlow()

    override fun cancelTurn() = Unit
}

/** When a permission prompt gives a notification. */
class AtlasPromptNotificationTest : BasePlatformTestCase() {
    private val prompt =
        PendingPermission(1, PermissionRequestPayload(toolName = "write_file")) { _, _ -> }
    private val shownTitles = mutableListOf<String>()
    private lateinit var scope: CoroutineScope
    private lateinit var session: ChatSession

    override fun setUp() {
        super.setUp()
        scope = CoroutineScope(Dispatchers.Unconfined)
        session = ChatSession(IdleClient, {}, scope, workingDir = "")
        project.messageBus.connect(testRootDisposable).subscribe(
            Notifications.TOPIC,
            object : Notifications {
                override fun notify(notification: Notification) {
                    shownTitles += notification.title
                }
            },
        )
    }

    override fun tearDown() {
        try {
            scope.cancel()
        } finally {
            super.tearDown()
        }
    }

    fun testAPromptGivesNoNotificationWhenTheChatIsInFront() {
        val notifier = AtlasNotifier(project, session, scope, chatInFront = { true })

        session.onPrompt(prompt)
        PlatformTestUtil.dispatchAllInvocationEventsInIdeEventQueue()

        assertEquals(emptyList<String>(), shownTitles)
        assertEquals(listOf(prompt), session.state.value.pending)
        notifier.dispose()
    }

    fun testAPromptGivesOneNotificationWhenTheChatIsNotInFront() {
        val notifier = AtlasNotifier(project, session, scope, chatInFront = { false })

        session.onPrompt(prompt)
        PlatformTestUtil.dispatchAllInvocationEventsInIdeEventQueue()

        assertEquals(listOf("ATLAS needs approval"), shownTitles)
        notifier.dispose()
    }
}
