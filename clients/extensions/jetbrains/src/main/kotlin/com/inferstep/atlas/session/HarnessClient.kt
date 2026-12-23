// Runs one task with the harness program (clients/harness, ADR 0029). The program
// gets the task and the permission answers as JSON lines on its standard input, and
// it gives its events as JSON lines on its standard output.
//
// Free of com.intellij: the caller gives the path of the program and the address and
// the key, so a small script stands in for the program under plain JUnit.
package com.inferstep.atlas.session

import com.inferstep.atlas.protocol.AgentRequest
import com.inferstep.atlas.protocol.AtlasJson
import com.inferstep.atlas.protocol.ChatEvent
import com.inferstep.atlas.protocol.PermissionDecisionRequest
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.io.BufferedReader
import java.io.IOException
import java.nio.file.Files
import java.nio.file.Path
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

private const val DONE_EVENT = "done"

/** How long the program has to end after a stop. */
private const val STOP_LIMIT_SECONDS = 5L

/**
 * [program] is the file of the harness program, or null when the plugin has no program
 * for the platform of this computer. [environment] gives the variables
 * with the address and the key. They go nowhere else, because other users of the
 * computer can read the arguments of a program. It fails with the text for the user.
 */
class HarnessClient(
    private val program: Path?,
    private val environment: suspend () -> Map<String, String>,
) : TurnClient,
    PermissionPoster {
    /** The wait for the address and the key, before there is a process. */
    @Volatile private var environmentRead: Deferred<Map<String, String>>? = null

    @Volatile private var process: Process? = null

    @Volatile private var stopRequested = false

    override fun agentTurn(request: AgentRequest): Flow<ChatEvent> {
        stopRequested = false
        return flow {
            val variables = readEnvironment()
            if (variables == null) {
                emit(stoppedEvent())
                return@flow
            }
            val running = start(variables)
            process = running
            try {
                if (stopRequested) {
                    // The stop came before there was a process to stop.
                    running.destroyForcibly()
                }
                sendTask(running, request)
                val output = running.inputReader(Charsets.UTF_8)
                while (true) {
                    val line = readLineOrNull(output) ?: break
                    val event = AtlasJson.decodeFromString(ChatEvent.serializer(), line)
                    emit(event)
                    if (event.type == DONE_EVENT) {
                        return@flow
                    }
                }
                if (!stopRequested) {
                    throw IOException("The harness program ended before the task was complete.")
                }
                emit(stoppedEvent())
            } finally {
                process = null
                running.destroyForcibly()
            }
        }.flowOn(Dispatchers.IO)
    }

    /**
     * End the wait for the key. When the program runs, close its input, which tells it
     * to stop, and end it when it does not.
     */
    override fun cancelTurn() {
        stopRequested = true
        environmentRead?.cancel()
        val running = process ?: return
        // Two threads, because the close waits while a write to the program is blocked.
        thread(isDaemon = true, name = "ATLAS harness stop") {
            try {
                running.outputStream.close()
            } catch (_: IOException) {
                // The program already ended.
            }
        }
        thread(isDaemon = true, name = "ATLAS harness stop limit") {
            if (!running.waitFor(STOP_LIMIT_SECONDS, TimeUnit.SECONDS)) {
                running.destroyForcibly()
            }
        }
    }

    /** End the program at once, because the project closes. */
    fun close() {
        stopRequested = true
        process?.destroyForcibly()
    }

    override suspend fun postPermissionDecision(decision: PermissionDecisionRequest) =
        withContext(Dispatchers.IO) {
            val running = process ?: throw IOException("the harness program already ended")
            val line = AtlasJson.encodeToString(PermissionDecisionRequest.serializer(), decision)
            running.writeLine(line)
        }

    /** The variables of the program, or null when a stop ended the wait for them. */
    private suspend fun readEnvironment(): Map<String, String>? =
        coroutineScope {
            requireProgram()
            val read = async { environment() }
            environmentRead = read
            if (stopRequested) {
                // The stop came before there was a wait to cancel.
                read.cancel()
            }
            try {
                read.await()
            } catch (_: CancellationException) {
                // A cancelled turn or a failed read ends here. Only a stop goes on.
                ensureActive()
                null
            } finally {
                environmentRead = null
            }
        }

    private fun requireProgram() {
        if (program == null) {
            throw IOException(
                "The plugin has no harness program for this computer. The chat works on " +
                    "Linux, macOS and Windows with an x64 or arm64 processor.",
            )
        }
        if (!Files.isRegularFile(program)) {
            throw IOException(
                "This build of the plugin does not contain the harness program. " +
                    "README.md of the JetBrains extension tells how to build it.",
            )
        }
    }

    private fun start(variables: Map<String, String>): Process {
        val builder = ProcessBuilder(program.toString())
        builder.environment().putAll(variables)
        builder.redirectError(ProcessBuilder.Redirect.DISCARD)
        try {
            return builder.start()
        } catch (error: IOException) {
            throw IOException("The harness program did not start: ${error.message}", error)
        }
    }

    private fun sendTask(
        running: Process,
        request: AgentRequest,
    ) {
        try {
            running.writeLine(AtlasJson.encodeToString(AgentRequest.serializer(), request))
        } catch (_: IOException) {
            // The program ended before it read the task. The end of its output tells this.
        }
    }
}

private fun stoppedEvent() =
    ChatEvent(DONE_EVENT, JsonObject(mapOf("status" to JsonPrimitive("stopped"))))

private fun Process.writeLine(line: String) {
    outputStream.write("$line\n".toByteArray())
    outputStream.flush()
}

/** The next line, or null at the end. A process that was destroyed has a closed output. */
private fun readLineOrNull(output: BufferedReader): String? =
    try {
        output.readLine()
    } catch (_: IOException) {
        null
    }
