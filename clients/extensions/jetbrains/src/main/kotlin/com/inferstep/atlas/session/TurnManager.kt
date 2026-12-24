// Turn state for the chat: rolling history, the session allowlist and the busy guard.
//
// Deliberately free of com.intellij imports: this layer runs under plain JUnit,
// with no IDE and no harness program, which is what makes the turn semantics
// testable at all.
package com.inferstep.atlas.session

import com.inferstep.atlas.protocol.AgentRequest
import com.inferstep.atlas.protocol.ChatEvent
import com.inferstep.atlas.protocol.HistoryMessage
import com.inferstep.atlas.protocol.PermissionMode
import com.inferstep.atlas.protocol.TextPayload
import com.inferstep.atlas.protocol.payloadOrNull
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow

/** The most recent messages that go with a turn, so the task never grows unbounded. */
const val HISTORY_LIMIT = 40

/** The `text` event type, a conversational reply delta. */
private const val TEXT_EVENT = "text"

private const val ROLE_USER = "user"
private const val ROLE_ASSISTANT = "assistant"

/**
 * Runs one agent turn at a time and owns what survives between turns: the
 * rolling history and the session allowlist.
 *
 * Not thread-safe by design: the UI drives it from one coroutine context, and
 * [busy] is what stops a second turn from starting.
 */
class TurnManager(
    private val historyLimit: Int = HISTORY_LIMIT,
) {
    private var history: List<HistoryMessage> = emptyList()

    /**
     * Tools the user approved with "allow for session", shared with
     * [PermissionFlow] and sent as `session_allowed_tools` on every later turn.
     * This list is the only record, because the harness program ends with its task.
     */
    val sessionAllowedTools: MutableSet<String> = linkedSetOf()

    @Volatile private var activeClient: TurnClient? = null

    /** True while a turn's event stream is being consumed. */
    val busy: Boolean
        get() = activeClient != null

    /**
     * Run one turn: send the message with the rolling history and the session
     * allowlist, and emit the raw event stream.
     *
     * Collect it once. The history is finalized when the stream ends — on
     * `done`, on error and on cancel alike — so a cancelled turn still replays
     * the partial assistant text it produced.
     *
     * A second concurrent turn fails with [IllegalStateException] when
     * collected; check [busy] to avoid it rather than catching it.
     */
    fun runTurn(
        client: TurnClient,
        message: String,
        mode: PermissionMode,
        workingDir: String,
    ): Flow<ChatEvent> =
        flow {
            check(!busy) { "a turn is already in progress" }
            val events =
                client.agentTurn(
                    AgentRequest(
                        message = message,
                        workingDir = workingDir,
                        mode = mode,
                        history = history,
                        sessionAllowedTools =
                            sessionAllowedTools.toList().takeIf { it.isNotEmpty() },
                    ),
                )
            activeClient = client
            var assistantText = ""
            try {
                events.collect { event ->
                    if (event.type == TEXT_EVENT) {
                        assistantText += event.payloadOrNull<TextPayload>()?.content.orEmpty()
                    }
                    emit(event)
                }
            } finally {
                record(message, assistantText)
                activeClient = null
            }
        }

    /** Stop the in-flight turn. Its stream ends with the client's `done` event.
     * A no-op when idle. */
    fun cancel() {
        activeClient?.cancelTurn()
    }

    /** Start a fresh conversation: drop the history and the session-approved
     * tools. Wait for the end of the turn first if one is in flight. */
    fun reset() {
        history = emptyList()
        sessionAllowedTools.clear()
    }

    /** Append the finished turn to the rolling history. A cancelled or failed
     * turn keeps whatever text it had produced. */
    private fun record(
        message: String,
        assistantText: String,
    ) {
        var entries = history + HistoryMessage(role = ROLE_USER, content = message)
        if (assistantText.isNotEmpty()) {
            entries = entries + HistoryMessage(ROLE_ASSISTANT, assistantText)
        }
        history = entries.takeLast(historyLimit)
    }
}
