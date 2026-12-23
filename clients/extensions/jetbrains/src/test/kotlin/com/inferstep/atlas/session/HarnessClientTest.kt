// HarnessClient with a real process: a small shell script stands in for the harness
// program, so each test shows what the program reads and what it writes.
package com.inferstep.atlas.session

import com.inferstep.atlas.protocol.AgentRequest
import com.inferstep.atlas.protocol.ChatEvent
import com.inferstep.atlas.protocol.DonePayload
import com.inferstep.atlas.protocol.DoneStatus
import com.inferstep.atlas.protocol.HistoryMessage
import com.inferstep.atlas.protocol.PermissionDecision
import com.inferstep.atlas.protocol.PermissionDecisionRequest
import com.inferstep.atlas.protocol.PermissionMode
import com.inferstep.atlas.protocol.PermissionScope
import com.inferstep.atlas.protocol.payloadOrNull
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertThrows
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.io.File
import java.io.IOException
import java.util.concurrent.TimeUnit

private const val COMPLETED = """{"type":"done","data":{"status":"completed"}}"""
private const val STOPPED = """{"type":"done","data":{"status":"stopped"}}"""

class HarnessClientTest {
    @TempDir
    lateinit var folder: File

    private val program: File
        get() = File(folder, "atlas-harness")

    private val task =
        AgentRequest(
            message = "fix it",
            workingDir = "/work",
            mode = PermissionMode.DEFAULT,
            history = emptyList(),
        )

    /** A client of the shell script [script], which runs in place of the program. */
    private fun clientOf(script: String): HarnessClient {
        program.writeText("#!/bin/sh\ncd '$folder'\n$script\n")
        assertTrue(program.setExecutable(true))
        return HarnessClient(program.toPath()) {
            mapOf("ATLAS_PROXY_URL" to "http://127.0.0.1:1", "ATLAS_API_KEY" to "test-key")
        }
    }

    @Test
    fun `sends the task as one line, with the mode and an empty history`() =
        runBlocking {
            val client = clientOf("read -r line; echo \"\$line\" > task; echo '$COMPLETED'")

            client.agentTurn(task).collect()

            assertEquals(
                """{"message":"fix it","working_dir":"/work","mode":"default","history":[]}""",
                File(folder, "task").readText().trim(),
            )
        }

    @Test
    fun `sends the history as plain text and the tools of the session`() =
        runBlocking {
            val client = clientOf("read -r line; echo \"\$line\" > task; echo '$COMPLETED'")
            val secondTask =
                task.copy(
                    mode = PermissionMode.ACCEPT_EDITS,
                    history =
                        listOf(HistoryMessage("user", "hi"), HistoryMessage("assistant", "yes")),
                    sessionAllowedTools = listOf("write_file"),
                )

            client.agentTurn(secondTask).collect()

            assertEquals(
                """{"message":"fix it","working_dir":"/work","mode":"accept-edits",""" +
                    """"history":[{"role":"user","content":"hi"},""" +
                    """{"role":"assistant","content":"yes"}],""" +
                    """"session_allowed_tools":["write_file"]}""",
                File(folder, "task").readText().trim(),
            )
        }

    @Test
    fun `gives the address and the key in the environment, and no argument`() =
        runBlocking {
            val client =
                clientOf("echo \"$# \$ATLAS_PROXY_URL \$ATLAS_API_KEY\" > start; echo '$COMPLETED'")

            client.agentTurn(task).collect()

            assertEquals("0 http://127.0.0.1:1 test-key", File(folder, "start").readText().trim())
        }

    @Test
    fun `gives the events of the task in their order`() =
        runBlocking {
            val client =
                clientOf(
                    """
                    read -r line
                    echo '{"type":"text","data":{"content":"one"}}'
                    echo '{"type":"tool_call","data":{"name":"read_file","args":{},"turn":1}}'
                    echo '$COMPLETED'
                    """.trimIndent(),
                )

            val events = client.agentTurn(task).toList()

            assertEquals(listOf("text", "tool_call", "done"), events.map { it.type })
        }

    @Test
    fun `sends a permission answer as one more line`() =
        runBlocking {
            val client =
                clientOf(
                    """
                    read -r line
                    echo '{"type":"permission_request","data":{"tool_call_id":"permission-1"}}'
                    read -r answer
                    echo "${'$'}answer" > answer
                    echo '$COMPLETED'
                    """.trimIndent(),
                )
            val answer =
                PermissionDecisionRequest(
                    "permission-1",
                    PermissionDecision.ALLOW,
                    PermissionScope.SESSION,
                )

            client.agentTurn(task).collect { event ->
                if (event.type == "permission_request") {
                    client.postPermissionDecision(answer)
                }
            }

            assertEquals(
                """{"tool_call_id":"permission-1","decision":"allow","scope":"session"}""",
                File(folder, "answer").readText().trim(),
            )
        }

    @Test
    fun `a stop closes the input, and the turn ends with the done event of the program`() =
        runBlocking {
            // cat ends when its input closes.
            val client =
                clientOf(
                    """
                    echo '{"type":"text","data":{"content":"working"}}'
                    cat > input
                    echo '$STOPPED'
                    """.trimIndent(),
                )

            val events = mutableListOf<ChatEvent>()
            client.agentTurn(task).collect { event ->
                events += event
                if (event.type == "text") {
                    client.cancelTurn()
                }
            }

            assertEquals(listOf("text", "done"), events.map { it.type })
        }

    @Test
    fun `a program that ignores the stop is ended, and the turn ends as stopped`() =
        runBlocking {
            val client =
                clientOf(
                    """
                    echo ${'$'}${'$'} > pid
                    echo '{"type":"text","data":{"content":"working"}}'
                    exec sleep 60
                    """.trimIndent(),
                )

            val events = mutableListOf<ChatEvent>()
            client.agentTurn(task).collect { event ->
                events += event
                if (event.type == "text") {
                    client.cancelTurn()
                }
            }

            assertEquals(listOf("text", "done"), events.map { it.type })
            val done = events.last().payloadOrNull<DonePayload>()
            assertEquals(DoneStatus.STOPPED, done?.resolvedStatus())
            assertProgramEnded()
        }

    @Test
    fun `a stop during the wait for the key ends the turn as stopped, and no program starts`() =
        runBlocking {
            clientOf("touch started; echo '$COMPLETED'")
            val waitStarted = CompletableDeferred<Unit>()
            val client =
                HarnessClient(program.toPath()) {
                    waitStarted.complete(Unit)
                    awaitCancellation()
                }

            val events = async { client.agentTurn(task).toList() }
            waitStarted.await()
            client.cancelTurn()

            val done = withTimeout(5_000) { events.await() }.single()
            assertEquals(DoneStatus.STOPPED, done.payloadOrNull<DonePayload>()?.resolvedStatus())
            assertFalse(File(folder, "started").exists())
        }

    @Test
    fun `close ends the program at once`() =
        runBlocking {
            val client =
                clientOf(
                    """
                    echo ${'$'}${'$'} > pid
                    echo '{"type":"text","data":{"content":"working"}}'
                    exec sleep 60
                    """.trimIndent(),
                )

            client.agentTurn(task).collect { event ->
                if (event.type == "text") {
                    client.close()
                }
            }

            assertProgramEnded()
        }

    @Test
    fun `a platform with no program gives a text that names the platforms`() {
        val client = HarnessClient(null) { emptyMap() }

        val error =
            assertThrows(IOException::class.java) {
                runBlocking { client.agentTurn(task).collect() }
            }

        assertEquals(
            "The plugin has no harness program for this computer. The chat works on " +
                "Linux, macOS and Windows with an x64 or arm64 processor.",
            error.message,
        )
    }

    @Test
    fun `an absent program gives a text that names the README`() {
        val client = HarnessClient(File(folder, "absent").toPath()) { emptyMap() }

        val error =
            assertThrows(IOException::class.java) {
                runBlocking { client.agentTurn(task).collect() }
            }

        assertTrue(error.message!!.contains("does not contain the harness program"), error.message)
        assertTrue(error.message!!.contains("README.md"), error.message)
    }

    @Test
    fun `a program that does not start gives a text`() {
        program.writeText("not a program")
        val client = HarnessClient(program.toPath()) { emptyMap() }

        val error =
            assertThrows(IOException::class.java) {
                runBlocking { client.agentTurn(task).collect() }
            }

        assertTrue(error.message!!.contains("did not start"), error.message)
    }

    @Test
    fun `no program starts when the key is not available`() {
        clientOf("touch started; echo '$COMPLETED'")
        val client =
            HarnessClient(program.toPath()) { throw IOException("atlas is not installed") }

        val error =
            assertThrows(IOException::class.java) {
                runBlocking { client.agentTurn(task).collect() }
            }

        assertEquals("atlas is not installed", error.message)
        assertFalse(File(folder, "started").exists())
    }

    @Test
    fun `a program that ends without a done event gives a text`() {
        val client = clientOf("exit 1")

        val error =
            assertThrows(IOException::class.java) {
                runBlocking { client.agentTurn(task).collect() }
            }

        assertTrue(error.message!!.contains("before the task was complete"), error.message)
    }

    /** The script wrote its process number to the file `pid`. */
    private fun assertProgramEnded() {
        val pid = File(folder, "pid").readText().trim().toLong()
        val process = ProcessHandle.of(pid)
        process.ifPresent { it.onExit().get(10, TimeUnit.SECONDS) }
    }
}
