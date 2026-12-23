// ChatSession: what the panel would render, as values. Streaming text, tool
// chips with their summaries, the done banner, live permission prompts, stop,
// the permission mode and reset.
package com.inferstep.atlas.session

import com.inferstep.atlas.protocol.AgentRequest
import com.inferstep.atlas.protocol.AtlasJson
import com.inferstep.atlas.protocol.ChatEvent
import com.inferstep.atlas.protocol.HistoryMessage
import com.inferstep.atlas.protocol.PermissionDecision
import com.inferstep.atlas.protocol.PermissionDecisionRequest
import com.inferstep.atlas.protocol.PermissionMode
import com.inferstep.atlas.protocol.PermissionScope
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.Arguments
import org.junit.jupiter.params.provider.EnumSource
import org.junit.jupiter.params.provider.MethodSource

private fun event(frame: String): ChatEvent =
    AtlasJson.decodeFromString(ChatEvent.serializer(), frame)

private fun textFrame(content: String): ChatEvent =
    event("""{"type":"text","data":{"content":"$content"}}""")

private fun doneFrame(json: String): ChatEvent = event("""{"type":"done","data":$json}""")

private class RecordingClient(
    private val frames: List<ChatEvent>,
) : TurnClient {
    val requests = mutableListOf<AgentRequest>()

    /** Makes the turn wait for a stop after this frame, as an open prompt does. */
    var hangAfter: Int? = null
    private val stops = Channel<Unit>(Channel.CONFLATED)

    /** Makes the stream fail the way a program that does not start does. */
    var failWith: Throwable? = null

    override fun agentTurn(request: AgentRequest): Flow<ChatEvent> =
        flow {
            requests += request
            failWith?.let { error -> throw error }
            frames.forEachIndexed { index, event ->
                emit(event)
                if (hangAfter == index) {
                    stops.receive()
                    emit(textFrame("late text"))
                    emit(doneFrame("""{"status":"stopped","reason":"The input closed."}"""))
                    return@flow
                }
            }
        }

    override fun cancelTurn() {
        stops.trySend(Unit)
    }
}

private class RecordingPoster : PermissionPoster {
    val decisions = mutableListOf<PermissionDecisionRequest>()

    override suspend fun postPermissionDecision(decision: PermissionDecisionRequest) {
        decisions += decision
    }
}

private const val WORKING_DIR = "/tmp"

private const val EDIT_IT_MESSAGE = "edit it"

/** A workspace the tests script directly: no file IO, and every read and
 * refresh is visible to the assertions. */
private class FakeWorkspace(
    override val root: String? = WORKING_DIR,
) : Workspace {
    val files = mutableMapOf<String, String>()
    val changed = mutableListOf<String>()

    override fun readText(relativePath: String): String? = files[relativePath]

    override fun changed(relativePath: String) {
        changed += relativePath
    }
}

private class SessionFixture(
    frames: List<ChatEvent>,
    workspace: FakeWorkspace = FakeWorkspace(),
) {
    val scope = CoroutineScope(Dispatchers.Unconfined)
    val client = RecordingClient(frames)
    val poster = RecordingPoster()
    val session = ChatSession(client, poster, scope, WORKING_DIR, workspace)

    /** What the panel would render right now. */
    val state: ChatUiState
        get() = session.state.value
}

class ChatSessionTest {
    @ParameterizedTest(name = "{0}")
    @MethodSource("streams")
    fun `reads a stream into the transcript and ends the turn`(
        name: String,
        message: String,
        frames: List<ChatEvent>,
        want: List<TranscriptEntry>,
    ) = runBlocking {
        val fixture = SessionFixture(frames)

        fixture.session.send(message)

        assertEquals(want, fixture.state.entries, name)
        assertFalse(fixture.state.running, name)
    }

    @Test
    fun `shows a prompt with its predicted change, and posts the answer`() =
        runBlocking {
            val workspace = FakeWorkspace()
            workspace.files["app.py"] = "old"
            val fixture =
                SessionFixture(
                    listOf(
                        event(
                            """{"type":"permission_request","data":{"tool_name":"write_file",""" +
                                """"args":{"path":"app.py","content":"new"},""" +
                                """"message":"write app.py?","tool_call_id":"c1"}}""",
                        ),
                    ),
                    workspace,
                )
            // The program pauses the turn while a permission is pending, which
            // is the only time a prompt is on screen.
            fixture.client.hangAfter = 0

            val running = launch { fixture.session.send("write it") }
            letTheLaunchedWorkRun()

            val pending = fixture.state.pending.single()
            assertEquals("write_file", pending.request.toolName)
            assertEquals(
                EditPrediction("app.py", EditPredictionKind.FILE, "old", "new", false),
                fixture.state.previews[pending.id],
            )

            fixture.session.answer(pending.id, PermissionChoice.ALLOW_SESSION)
            letTheLaunchedWorkRun()

            val decision = fixture.poster.decisions.single()
            assertEquals("c1", decision.toolCallId)
            assertEquals(PermissionDecision.ALLOW, decision.decision)
            assertEquals(PermissionScope.SESSION, decision.scope)
            // The card is gone, and its prediction with it, while the turn goes on.
            assertTrue(fixture.state.pending.isEmpty())
            assertEquals(emptyMap<Long, EditPrediction>(), fixture.state.previews)
            assertTrue(fixture.state.running)

            fixture.session.cancel()
            running.join()
            assertFalse(fixture.state.running)
        }

    @Test
    fun `a tool allowed for the session goes with the next task, and its request still asks`() =
        runBlocking {
            val fixture =
                SessionFixture(
                    listOf(
                        event(
                            """{"type":"permission_request","data":{"tool_name":"edit_file",""" +
                                """"args":{"path":"a.py"},"tool_call_id":"c2"}}""",
                        ),
                    ),
                )
            fixture.client.hangAfter = 0

            // Turn 1: the user allows edit_file for the session.
            val first = launch { fixture.session.send("edit it") }
            letTheLaunchedWorkRun()
            val prompt = fixture.state.pending.single()
            fixture.session.answer(prompt.id, PermissionChoice.ALLOW_SESSION)
            fixture.session.cancel()
            first.join()

            // Turn 2: the program knows the tool. When it asks, only the user answers.
            val second = launch { fixture.session.send("edit it again") }
            letTheLaunchedWorkRun()

            assertEquals(listOf("edit_file"), fixture.client.requests[1].sessionAllowedTools)
            assertEquals(1, fixture.state.pending.size)
            assertEquals(1, fixture.poster.decisions.size)

            fixture.session.cancel()
            second.join()
        }

    @Test
    fun `a project with no folder on the disk gets one clear text and starts no turn`() =
        runBlocking {
            val client = RecordingClient(emptyList())
            val scope = CoroutineScope(Dispatchers.Unconfined)
            val session = ChatSession(client, RecordingPoster(), scope, workingDir = "")

            session.send("hello")

            val notice = session.state.value.entries[1] as TranscriptEntry.Notice
            assertTrue(notice.text.contains("no folder on the disk"), notice.text)
            assertEquals(0, client.requests.size)
            assertFalse(session.state.value.running)
        }

    @Test
    fun `reports a failed turn instead of leaving the message unanswered`() =
        runBlocking {
            val fixture = SessionFixture(listOf(textFrame("never reached")))
            fixture.client.failWith = IllegalStateException("unauthorized: no token")

            fixture.session.send("go")

            val last = fixture.state.entries.last()
            assertTrue(last is TranscriptEntry.Notice, fixture.state.entries.toString())
            assertEquals(true, (last as TranscriptEntry.Notice).isError)
            assertTrue(last.text.contains("unauthorized: no token"), last.text)
            assertFalse(fixture.state.running)
        }

    @ParameterizedTest
    @EnumSource(PermissionMode::class)
    fun `sends the mode the user picked`(mode: PermissionMode) =
        runBlocking {
            val fixture = SessionFixture(listOf(doneFrame("""{"status":"completed"}""")))

            fixture.session.setPermissionMode(mode)
            fixture.session.send("what does solve.py do?")

            val request = fixture.client.requests.single()
            assertEquals(mode, request.mode)
        }

    @Test
    fun `ignores an empty message and a second turn while one is running`() =
        runBlocking {
            val fixture = SessionFixture(listOf(textFrame("hi")))
            fixture.client.hangAfter = 0

            fixture.session.send("   ")
            assertEquals(0, fixture.state.entries.size)

            val running = launch { fixture.session.send("first") }
            letTheLaunchedWorkRun()
            fixture.session.send("second")

            // The second message leaves no trace: no entry, no request, and the
            // first turn is still running.
            assertEquals(
                listOf(TranscriptEntry.User(1, "first"), TranscriptEntry.Assistant(2, "hi")),
                fixture.state.entries,
            )
            assertEquals(1, fixture.client.requests.size)
            assertTrue(fixture.state.running)

            fixture.session.cancel()
            running.join()
        }

    @Test
    fun `cancel stops the turn, closes its prompts and shows the stopped outcome`() =
        runBlocking {
            val fixture =
                SessionFixture(
                    listOf(
                        event(
                            """{"type":"permission_request","data":{"tool_name":"delete_file",""" +
                                """"args":{"path":"important.db"},"tool_call_id":"c3",""" +
                                """"one_time_only":true}}""",
                        ),
                    ),
                )
            fixture.client.hangAfter = 0

            val running = launch { fixture.session.send("delete it") }
            letTheLaunchedWorkRun()
            assertEquals(1, fixture.state.pending.size)

            fixture.session.cancel()
            running.join()

            assertFalse(fixture.state.running)
            assertEquals(emptyList<PendingPermission>(), fixture.state.pending)
            val last = fixture.state.entries.last() as TranscriptEntry.Done
            assertEquals("stopped", last.outcome.label)
        }

    @Test
    fun `reset clears the transcript and the history, and keeps the permission mode`() =
        runBlocking {
            val fixture =
                SessionFixture(listOf(textFrame("hi"), doneFrame("""{"summary":"done"}""")))
            fixture.session.setPermissionMode(PermissionMode.ACCEPT_EDITS)
            fixture.session.send("go")

            fixture.session.reset()

            assertEquals(emptyList<TranscriptEntry>(), fixture.state.entries)
            assertEquals(PermissionMode.ACCEPT_EDITS, fixture.state.permissionMode)

            // The turn after the reset is the one that shows the history is
            // gone: it would carry turn 1's entries.
            fixture.session.send("again")

            assertEquals(2, fixture.client.requests.size)
            val second = fixture.client.requests[1]
            assertEquals("again", second.message)
            assertEquals(emptyList<HistoryMessage>(), second.history)
        }

    @Test
    fun `a reset during a turn lets no late event into the new conversation`() =
        runBlocking {
            val fixture = SessionFixture(listOf(textFrame("old")))
            fixture.client.hangAfter = 0
            val running = launch { fixture.session.send("first") }
            letTheLaunchedWorkRun()

            // The client sends "late text" and its done event after the stop.
            fixture.session.reset()
            running.join()

            assertEquals(emptyList<TranscriptEntry>(), fixture.state.entries)

            fixture.client.hangAfter = null
            fixture.session.send("second")
            assertEquals(emptyList<HistoryMessage>(), fixture.client.requests[1].history)
        }

    @Test
    fun `a write with no prompt shows its exact change and refreshes the file`() =
        runBlocking {
            val workspace = FakeWorkspace()
            val fixture =
                SessionFixture(
                    listOf(
                        event(
                            """{"type":"tool_call","data":{"name":"write_file",""" +
                                """"args":{"path":"a.py","content":"new"},"turn":1}}""",
                        ),
                        event(
                            """{"type":"tool_result","data":{"tool":"write_file",""" +
                                """"success":true,"data":{"before":"old","summary":"Done."}}}""",
                        ),
                    ),
                    workspace,
                )

            fixture.session.send("go")

            val result = fixture.state.entries.last() as TranscriptEntry.Tool
            assertEquals(AppliedChange("a.py", "old", "new"), result.change)
            assertEquals(listOf("a.py"), workspace.changed)
        }

    @Test
    fun `a new file has an empty old text`() =
        runBlocking {
            val workspace = FakeWorkspace()
            val fixture =
                SessionFixture(
                    listOf(
                        event(
                            """{"type":"tool_call","data":{"name":"write_file",""" +
                                """"args":{"path":"a.py","content":"new"},"turn":1}}""",
                        ),
                        event(
                            """{"type":"tool_result","data":{"tool":"write_file",""" +
                                """"success":true,"data":{"before":"","summary":"Done."}}}""",
                        ),
                    ),
                    workspace,
                )

            fixture.session.send("go")

            val result = fixture.state.entries.last() as TranscriptEntry.Tool
            assertEquals(AppliedChange("a.py", "", "new"), result.change)
            assertEquals(listOf("a.py"), workspace.changed)
        }

    @Test
    fun `two edits of one file in one reply show two changes`() =
        runBlocking {
            val workspace = FakeWorkspace()
            val fixture =
                SessionFixture(
                    listOf(
                        event(
                            """{"type":"tool_call","data":{"name":"edit_file",""" +
                                """"args":{"path":"a.py","old_str":"one","new_str":"1"},"turn":1}}""",
                        ),
                        event(
                            """{"type":"tool_result","data":{"tool":"edit_file",""" +
                                """"success":true,"data":{"before":"one two","summary":"Done."}}}""",
                        ),
                        event(
                            """{"type":"tool_call","data":{"name":"edit_file",""" +
                                """"args":{"path":"a.py","old_str":"two","new_str":"2"},"turn":1}}""",
                        ),
                        event(
                            """{"type":"tool_result","data":{"tool":"edit_file",""" +
                                """"success":true,"data":{"before":"1 two","summary":"Done."}}}""",
                        ),
                    ),
                    workspace,
                )

            fixture.session.send("go")

            val results =
                fixture.state.entries
                    .filterIsInstance<TranscriptEntry.Tool>()
                    .filter { it.success != null }
            assertEquals(AppliedChange("a.py", "one two", "1 two"), results[0].change)
            assertEquals(AppliedChange("a.py", "1 two", "1 2"), results[1].change)
            assertEquals(listOf("a.py", "a.py"), workspace.changed)
        }

    @Test
    fun `a result without the old text refreshes the file and shows no change`() =
        runBlocking {
            val workspace = FakeWorkspace()
            val fixture =
                SessionFixture(
                    listOf(
                        event(
                            """{"type":"tool_call","data":{"name":"write_file",""" +
                                """"args":{"path":"a.py","content":"new"},"turn":1}}""",
                        ),
                        event(
                            """{"type":"tool_result","data":{"tool":"write_file",""" +
                                """"success":true,"data":{"summary":"Done."}}}""",
                        ),
                    ),
                    workspace,
                )

            fixture.session.send("go")

            val result = fixture.state.entries.last() as TranscriptEntry.Tool
            assertNull(result.change)
            assertEquals(listOf("a.py"), workspace.changed)
        }

    @Test
    fun `a deletion refreshes the file in the IDE and shows no change`() =
        runBlocking {
            val workspace = FakeWorkspace()
            workspace.files["a.py"] = "old"
            val fixture =
                SessionFixture(
                    listOf(
                        event(
                            """{"type":"tool_call","data":{"name":"delete_file",""" +
                                """"args":{"path":"a.py"},"turn":1}}""",
                        ),
                        event(
                            """{"type":"permission_request","data":{"tool_name":"delete_file",""" +
                                """"args":{"path":"a.py"},"tool_call_id":"c1"}}""",
                        ),
                        event(
                            """{"type":"tool_result","data":{"tool":"delete_file",""" +
                                """"success":true,"data":{"summary":"Done."}}}""",
                        ),
                    ),
                    workspace,
                )

            fixture.session.send("go")

            val result = fixture.state.entries.last() as TranscriptEntry.Tool
            assertNull(result.change)
            assertEquals(listOf("a.py"), workspace.changed)
        }

    @Test
    fun `a denied write shows no change and refreshes nothing`() =
        runBlocking {
            val workspace = FakeWorkspace()
            workspace.files["a.py"] = "old"
            val fixture =
                SessionFixture(
                    listOf(
                        event(
                            """{"type":"tool_call","data":{"name":"write_file",""" +
                                """"args":{"path":"a.py","content":"new"},"turn":1}}""",
                        ),
                        event(
                            """{"type":"permission_request","data":{"tool_name":"write_file",""" +
                                """"args":{"path":"a.py","content":"new"},"tool_call_id":"c1"}}""",
                        ),
                        event(
                            """{"type":"permission_denied","data":{"tool":"write_file"}}""",
                        ),
                        event(
                            """{"type":"tool_result","data":{"tool":"write_file",""" +
                                """"success":false,"error":"the user denied this call"}}""",
                        ),
                    ),
                    workspace,
                )

            fixture.session.send("go")

            val result = fixture.state.entries.last() as TranscriptEntry.Tool
            assertNull(result.change)
            assertEquals(emptyList<String>(), workspace.changed)
        }

    companion object {
        @JvmStatic
        fun streams(): List<Arguments> =
            listOf(
                Arguments.of(
                    "deltas collect into one assistant entry, then the banner",
                    "plan it",
                    listOf(
                        textFrame("Here is "),
                        textFrame("the plan."),
                        doneFrame("""{"summary":"Plan ready.","status":"completed"}"""),
                    ),
                    listOf(
                        TranscriptEntry.User(1, "plan it"),
                        TranscriptEntry.Assistant(2, "Here is the plan."),
                        TranscriptEntry.Done(
                            3,
                            DoneOutcome("Plan ready.", "completed", "completed", "", "completed"),
                        ),
                    ),
                ),
                Arguments.of(
                    "a tool call shows as a chip, and its result adds the summary and the outcome",
                    "list the files",
                    listOf(
                        event(
                            """{"type":"tool_call","data":{"name":"list_files",""" +
                                """"args":{},"turn":1}}""",
                        ),
                        event(
                            """{"type":"tool_result","data":{"tool":"list_files",""" +
                                """"success":true,"data":{"entries":""" +
                                """[{"name":"app.py","type":"file"}]}}}""",
                        ),
                    ),
                    listOf(
                        TranscriptEntry.User(1, "list the files"),
                        TranscriptEntry.Tool(2, "list_files", null, null),
                        TranscriptEntry.Tool(3, "list_files", "1 entries: app.py", true),
                    ),
                ),
                Arguments.of(
                    "a failed tool call shows its error text",
                    EDIT_IT_MESSAGE,
                    listOf(
                        event(
                            """{"type":"tool_call","data":{"name":"edit_file",""" +
                                """"args":{"path":"a.py"},"turn":1}}""",
                        ),
                        event(
                            """{"type":"tool_result","data":{"tool":"edit_file",""" +
                                """"success":false,""" +
                                """"error":"old_str is not in a.py, so the file did not change"}}""",
                        ),
                    ),
                    listOf(
                        TranscriptEntry.User(1, EDIT_IT_MESSAGE),
                        TranscriptEntry.Tool(2, "edit_file", null, null),
                        TranscriptEntry.Tool(
                            3,
                            "edit_file",
                            "old_str is not in a.py, so the file did not change",
                            false,
                        ),
                    ),
                ),
                Arguments.of(
                    "an error event becomes an error notice",
                    "go",
                    listOf(event("""{"type":"error","data":{"error":"engine down"}}""")),
                    listOf(
                        TranscriptEntry.User(1, "go"),
                        TranscriptEntry.Notice(2, "engine down", isError = true),
                    ),
                ),
                Arguments.of(
                    "an unknown event changes nothing and does not stop the task",
                    "go",
                    listOf(
                        event("""{"type":"something_new","data":{"text":"thinking"}}"""),
                        doneFrame("""{"summary":"done"}"""),
                    ),
                    listOf(
                        TranscriptEntry.User(1, "go"),
                        TranscriptEntry.Done(
                            2,
                            DoneOutcome("done", "incomplete", "incomplete", "", "incomplete"),
                        ),
                    ),
                ),
            )
    }
}
