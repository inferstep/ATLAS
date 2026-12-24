// PermissionFlow: each request opens a prompt, prompt/settle round trips
// (once/session/deny), first-answer-wins, permission_denied dismissal, turn-end
// cleanup and the report of an answer that did not arrive. The one-time case also
// names a tool other than delete_file, so that the one_time_only flag is checked on
// its own.
package com.inferstep.atlas.session

import com.inferstep.atlas.protocol.PermissionDecision
import com.inferstep.atlas.protocol.PermissionDecisionRequest
import com.inferstep.atlas.protocol.PermissionRequestPayload
import com.inferstep.atlas.protocol.PermissionScope
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.Arguments
import org.junit.jupiter.params.provider.MethodSource

private fun request(
    tool: String,
    id: String = "call-$tool",
    oneTimeOnly: Boolean = false,
): PermissionRequestPayload =
    PermissionRequestPayload(
        toolName = tool,
        args = JsonObject(mapOf("path" to JsonPrimitive("a.py"))),
        message = "run $tool?",
        toolCallId = id,
        oneTimeOnly = oneTimeOnly,
    )

private class FakePoster(
    private val failWith: Throwable? = null,
) : PermissionPoster {
    val decisions = mutableListOf<PermissionDecisionRequest>()

    override suspend fun postPermissionDecision(decision: PermissionDecisionRequest) {
        decisions += decision
        failWith?.let { throw it }
    }
}

private sealed interface UiEvent {
    data class Prompt(
        val pending: PendingPermission,
    ) : UiEvent

    data class Dismiss(
        val pending: PendingPermission,
        val reason: DismissReason,
    ) : UiEvent

    data class PostError(
        val toolName: String,
        val error: Throwable,
    ) : UiEvent
}

private class FakeUi : PermissionUi {
    val events = mutableListOf<UiEvent>()

    override fun onPrompt(pending: PendingPermission) {
        events += UiEvent.Prompt(pending)
    }

    override fun onDismiss(
        pending: PendingPermission,
        reason: DismissReason,
    ) {
        events += UiEvent.Dismiss(pending, reason)
    }

    override fun onPostError(
        toolName: String,
        error: Throwable,
    ) {
        events += UiEvent.PostError(toolName, error)
    }

    val prompts: List<PendingPermission>
        get() = events.filterIsInstance<UiEvent.Prompt>().map { it.pending }
}

class PermissionFlowTest {
    @Test
    fun `a tool that the user allowed for the session still opens a prompt`() =
        runBlocking {
            val poster = FakePoster()
            val ui = FakeUi()
            val flow = PermissionFlow(linkedSetOf("edit_file"), ui, this)

            flow.handleRequest(poster, request("edit_file"))
            letTheLaunchedWorkRun()

            val prompt = ui.prompts.single()
            assertEquals("edit_file", prompt.request.toolName)
            assertEquals(emptyList<PermissionDecisionRequest>(), poster.decisions)
        }

    @ParameterizedTest(name = "{0}")
    @MethodSource("answers")
    fun `posts what the user picked, and only allow-for-session touches the list`(
        name: String,
        tool: String,
        choice: PermissionChoice,
        decision: PermissionDecision,
        scope: PermissionScope,
        onTheList: Boolean,
    ) = runBlocking {
        val poster = FakePoster()
        val ui = FakeUi()
        val allowed = linkedSetOf<String>()
        val flow = PermissionFlow(allowed, ui, this)

        flow.handleRequest(poster, request(tool))
        val pending = ui.prompts.single()
        assertEquals(tool, pending.request.toolName, name)

        assertTrue(pending.settle(choice), name)
        letTheLaunchedWorkRun()

        assertEquals(
            listOf(PermissionDecisionRequest("call-$tool", decision, scope)),
            poster.decisions,
            name,
        )
        assertEquals(choice, pending.choice, name)
        assertEquals(DismissReason.ANSWERED, (ui.events.last() as UiEvent.Dismiss).reason, name)
        assertEquals(onTheList, allowed.contains(tool), name)
    }

    @Test
    fun `first answer wins — the second settle is a no-op`() =
        runBlocking {
            val poster = FakePoster()
            val ui = FakeUi()
            val flow = PermissionFlow(linkedSetOf(), ui, this)

            flow.handleRequest(poster, request("write_file"))
            val pending = ui.prompts.single()

            assertTrue(pending.settle(PermissionChoice.ALLOW_ONCE))
            assertFalse(pending.settle(PermissionChoice.DENY))
            letTheLaunchedWorkRun()

            assertEquals(1, poster.decisions.size)
            assertEquals(PermissionDecision.ALLOW, poster.decisions.single().decision)
            assertEquals(PermissionChoice.ALLOW_ONCE, pending.choice)
        }

    @Test
    fun `a remote permission_denied dismisses the matching prompt`() =
        runBlocking {
            val poster = FakePoster()
            val ui = FakeUi()
            val flow = PermissionFlow(linkedSetOf(), ui, this)

            flow.handleRequest(poster, request("write_file"))
            val pending = ui.prompts.single()

            flow.handleDenied("write_file")
            assertEquals(DismissReason.DENIED_REMOTE, (ui.events.last() as UiEvent.Dismiss).reason)

            assertFalse(pending.settle(PermissionChoice.ALLOW_ONCE))
            letTheLaunchedWorkRun()
            assertEquals(0, poster.decisions.size)
        }

    @Test
    fun `a permission_denied for a tool with no open prompt is a no-op`() =
        runBlocking {
            val ui = FakeUi()
            val flow = PermissionFlow(linkedSetOf(), ui, this)

            flow.handleDenied("write_file")

            assertEquals(0, ui.events.size)
        }

    @Test
    fun `endTurn dismisses every open prompt and blocks late answers`() =
        runBlocking {
            val poster = FakePoster()
            val ui = FakeUi()
            val flow = PermissionFlow(linkedSetOf(), ui, this)

            flow.handleRequest(poster, request("write_file", "call-1"))
            flow.handleRequest(poster, request("edit_file", "call-2"))
            val first = ui.prompts.first()

            flow.endTurn()

            val dismissals = ui.events.filterIsInstance<UiEvent.Dismiss>()
            assertEquals(2, dismissals.size)
            assertTrue(dismissals.all { it.reason == DismissReason.TURN_ENDED })

            assertFalse(first.settle(PermissionChoice.ALLOW_ONCE))
            letTheLaunchedWorkRun()
            assertEquals(0, poster.decisions.size)
        }

    @Test
    fun `settleById routes to the right prompt and an unknown id is a no-op`() =
        runBlocking {
            val poster = FakePoster()
            val ui = FakeUi()
            val flow = PermissionFlow(linkedSetOf(), ui, this)
            val editCall = "call-2"

            flow.handleRequest(poster, request("write_file", "call-1"))
            flow.handleRequest(poster, request("edit_file", editCall))
            val second = ui.prompts[1]

            assertFalse(flow.settleById(9999, PermissionChoice.DENY))
            assertTrue(flow.settleById(second.id, PermissionChoice.ALLOW_ONCE))
            letTheLaunchedWorkRun()

            assertEquals(
                listOf(
                    PermissionDecisionRequest(
                        editCall,
                        PermissionDecision.ALLOW,
                        PermissionScope.ONCE,
                    ),
                ),
                poster.decisions,
            )
        }

    @Test
    fun `reports a POST failure through onPostError instead of throwing`() =
        runBlocking {
            val boom = IllegalStateException("the program ended")
            val poster = FakePoster(boom)
            val ui = FakeUi()
            val flow = PermissionFlow(linkedSetOf(), ui, this)

            flow.handleRequest(poster, request("write_file"))
            ui.prompts.single().settle(PermissionChoice.ALLOW_ONCE)
            letTheLaunchedWorkRun()

            assertEquals(
                listOf(UiEvent.PostError("write_file", boom)),
                ui.events.filterIsInstance<UiEvent.PostError>(),
            )
        }

    @ParameterizedTest(name = "{0}")
    @MethodSource("oneTimeRequests")
    fun `never approves a one-time request for the session`(
        name: String,
        tool: String,
        marked: Boolean,
    ) = runBlocking {
        val allowed = linkedSetOf<String>()
        val ui = FakeUi()
        val poster = FakePoster()
        val flow = PermissionFlow(allowed, ui, this)

        flow.handleRequest(poster, request(tool, "c1", oneTimeOnly = marked))
        ui.prompts.single().settle(PermissionChoice.ALLOW_SESSION)
        letTheLaunchedWorkRun()

        assertEquals(PermissionDecision.ALLOW, poster.decisions[0].decision, name)
        assertEquals(PermissionScope.ONCE, poster.decisions[0].scope, name)
        assertFalse(allowed.contains(tool), name)
    }

    companion object {
        @JvmStatic
        fun answers(): List<Arguments> =
            listOf(
                Arguments.of(
                    "allow once answers the prompt and posts allow once",
                    "write_file",
                    PermissionChoice.ALLOW_ONCE,
                    PermissionDecision.ALLOW,
                    PermissionScope.ONCE,
                    false,
                ),
                Arguments.of(
                    "allow for session adds the tool to the session list",
                    "edit_file",
                    PermissionChoice.ALLOW_SESSION,
                    PermissionDecision.ALLOW,
                    PermissionScope.SESSION,
                    true,
                ),
                Arguments.of(
                    "deny answers with a deny and leaves the list alone",
                    "write_file",
                    PermissionChoice.DENY,
                    PermissionDecision.DENY,
                    PermissionScope.ONCE,
                    false,
                ),
            )

        @JvmStatic
        fun oneTimeRequests(): List<Arguments> =
            listOf(
                Arguments.of(
                    "a delete_file, even one the program did not mark",
                    "delete_file",
                    false,
                ),
                Arguments.of("any call the program marks one_time_only", "write_file", true),
            )
    }
}
