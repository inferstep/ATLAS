// TurnManager: the request shape, the rolling history (40-cap, plain text),
// session_allowed_tools on each turn, the busy guard and cancel.
package com.inferstep.atlas.session

import com.inferstep.atlas.protocol.AgentRequest
import com.inferstep.atlas.protocol.AtlasJson
import com.inferstep.atlas.protocol.ChatEvent
import com.inferstep.atlas.protocol.HistoryMessage
import com.inferstep.atlas.protocol.PermissionMode
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertThrows
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.Arguments
import org.junit.jupiter.params.provider.MethodSource

private const val WORKSPACE = "/tmp/ws"

private fun decode(frame: String): ChatEvent =
    AtlasJson.decodeFromString(ChatEvent.serializer(), frame)

/** The `text` event, as the program sends it. */
private fun text(content: String): ChatEvent =
    decode("""{"type":"text","data":{"content":"$content"}}""")

/** The `done` event of a complete task. */
private val done: ChatEvent = decode("""{"type":"done","data":{"status":"completed"}}""")

/**
 * A fake [TurnClient]: records the requests it is given and replays canned
 * frames. [hangAfter] makes it stop after that frame and wait forever, which
 * is what an in-flight turn looks like while a turn is being cancelled or a
 * second one is rejected.
 */
private class FakeTurnClient(
    private val frames: List<ChatEvent> = emptyList(),
) : TurnClient {
    val requests = mutableListOf<AgentRequest>()
    var cancelCount = 0
    var hangAfter: Int? = null

    override fun agentTurn(request: AgentRequest): Flow<ChatEvent> =
        flow {
            requests += request
            frames.forEachIndexed { index, event ->
                emit(event)
                if (hangAfter == index) {
                    awaitCancellation()
                }
            }
        }

    override fun cancelTurn() {
        cancelCount += 1
    }
}

/**
 * One turn of [message], awaited to completion, with the conventional
 * permission mode and workspace. A case that is about one of those
 * values changing calls [TurnManager.runTurn] with it itself.
 */
private suspend fun TurnManager.runOneTurn(
    client: FakeTurnClient,
    message: String,
) {
    runTurn(client, message, PermissionMode.DEFAULT, WORKSPACE).collect {}
}

class TurnManagerTest {
    @Test
    fun `sends the conventional request shape and yields every event`() =
        runBlocking {
            val client = FakeTurnClient(listOf(text("hi"), done))
            val turns = TurnManager()

            val events = mutableListOf<ChatEvent>()
            turns
                .runTurn(client, "hello", PermissionMode.DEFAULT, WORKSPACE)
                .collect { events += it }

            assertEquals(listOf("text", "done"), events.map { it.type })
            val request = client.requests.single()
            assertEquals("hello", request.message)
            assertEquals(WORKSPACE, request.workingDir)
            assertEquals(PermissionMode.DEFAULT, request.mode)
            assertEquals(emptyList<HistoryMessage>(), request.history)
            assertNull(request.sessionAllowedTools)
        }

    @ParameterizedTest(name = "{0}")
    @MethodSource("histories")
    fun `replays the turn before as history, one entry per side`(
        name: String,
        frames: List<ChatEvent>,
        want: List<String>,
    ) = runBlocking {
        val client = FakeTurnClient(frames)
        val turns = TurnManager()

        turns.runOneTurn(client, "first")
        turns.runOneTurn(client, "second")

        assertEquals(want, client.requests[1].history.map { "${it.role}|${it.content}" }, name)
    }

    @Test
    fun `caps history at the most recent $HISTORY_LIMIT entries`() =
        runBlocking {
            val client = FakeTurnClient(listOf(text("r"), done))
            val turns = TurnManager()

            // 25 turns x 2 entries = 50 recorded, which is over the cap.
            repeat(25) { index -> turns.runOneTurn(client, "msg $index") }
            turns.runOneTurn(client, "final")

            val history = client.requests.last().history
            assertEquals(HISTORY_LIMIT, history.size)
            // Oldest surviving entries come from the tail of the run, not turn 0.
            assertFalse(history.any { it.content.contains("msg 0") })
            assertEquals("msg 24", history[history.size - 2].content)
            assertEquals("r", history.last().content)
        }

    @Test
    fun `re-sends sessionAllowedTools on every turn once populated`() =
        runBlocking {
            val client = FakeTurnClient(listOf(done))
            val turns = TurnManager()
            turns.sessionAllowedTools += "edit_file"
            turns.sessionAllowedTools += "write_file"

            turns.runOneTurn(client, "one")
            turns.runOneTurn(client, "two")

            assertEquals(listOf("edit_file", "write_file"), client.requests[0].sessionAllowedTools)
            assertEquals(listOf("edit_file", "write_file"), client.requests[1].sessionAllowedTools)
        }

    @Test
    fun `rejects a second concurrent turn`() =
        runBlocking {
            val client = FakeTurnClient(listOf(text("first")))
            client.hangAfter = 0
            val turns = TurnManager()

            val first = launch { turns.runOneTurn(client, "slow") }
            // Let the first turn reach its first suspension point.
            letTheLaunchedWorkRun()
            assertTrue(turns.busy)

            assertThrows(IllegalStateException::class.java) {
                runBlocking { turns.runOneTurn(client, "second") }
            }

            first.cancelAndJoin()
        }

    @Test
    fun `cancel tells the client to stop, and the turn ends with the client's done event`() =
        runBlocking {
            val stopped = decode("""{"type":"done","data":{"status":"stopped"}}""")
            val client = FakeTurnClient(listOf(text("half an ans"), stopped))
            val turns = TurnManager()

            val seen = mutableListOf<ChatEvent>()
            turns.runTurn(client, "go", PermissionMode.DEFAULT, WORKSPACE).collect { event ->
                seen += event
                if (event.type == "text") {
                    turns.cancel()
                }
            }

            assertEquals(1, client.cancelCount)
            assertEquals(listOf("text", "done"), seen.map { it.type })
            assertFalse(turns.busy)

            // The next turn replays the partial text: a cancelled turn still
            // counts as an assistant turn.
            turns.runOneTurn(client, "next")
            assertEquals(
                listOf("user|go", "assistant|half an ans"),
                client.requests[1].history.map { "${it.role}|${it.content}" },
            )
        }

    @Test
    fun `cancel when idle is a no-op`() =
        runBlocking {
            val client = FakeTurnClient(listOf(done))
            val turns = TurnManager()
            // The manager has run a turn with this client, so a cancel that did
            // not check for idle would have somewhere to post.
            turns.runOneTurn(client, "one")

            turns.cancel()

            assertEquals(0, client.cancelCount)
        }

    @Test
    fun `reset clears the history and the session-approved tools`() =
        runBlocking {
            val client = FakeTurnClient(listOf(text("a"), done))
            val turns = TurnManager()
            turns.sessionAllowedTools += "edit_file"

            turns.runOneTurn(client, "one")
            turns.reset()
            turns.runOneTurn(client, "two")

            assertEquals(emptyList<HistoryMessage>(), client.requests[1].history)
            assertNull(client.requests[1].sessionAllowedTools)
        }

    companion object {
        @JvmStatic
        fun histories(): List<Arguments> =
            listOf(
                Arguments.of(
                    "streamed text is one plain-text entry",
                    listOf(text("Hello "), text("world"), done),
                    listOf("user|first", "assistant|Hello world"),
                ),
                Arguments.of(
                    "a turn that produced no text records no assistant entry",
                    listOf(decode("""{"type":"error","data":{"error":"boom"}}""")),
                    listOf("user|first"),
                ),
            )
    }
}
