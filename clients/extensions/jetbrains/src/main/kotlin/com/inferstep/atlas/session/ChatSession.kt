// The chat, as state: the transcript, the open permission prompts, the
// permission mode, and the send/cancel/reset actions over [TurnManager] and
// [PermissionFlow]. It also holds what the diff view needs: the predicted change
// of a permission prompt, and the exact change that a finished file tool made.
//
// Free of com.intellij and of Compose, so the whole conversation — streaming
// text, tool chips, the done banner, answered prompts, applied diffs — is
// exercised under plain JUnit. The tool window is a renderer of [ChatUiState]
// and nothing else: it reads the diffs out of this state and hands them to the
// IDE's diff viewer.
package com.inferstep.atlas.session

import com.inferstep.atlas.protocol.ChatEvent
import com.inferstep.atlas.protocol.DonePayload
import com.inferstep.atlas.protocol.ErrorPayload
import com.inferstep.atlas.protocol.PermissionDeniedPayload
import com.inferstep.atlas.protocol.PermissionMode
import com.inferstep.atlas.protocol.PermissionRequestPayload
import com.inferstep.atlas.protocol.TextPayload
import com.inferstep.atlas.protocol.ToolCallPayload
import com.inferstep.atlas.protocol.ToolResultPayload
import com.inferstep.atlas.protocol.payloadOrNull
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import java.io.File

private const val TEXT_EVENT = "text"
private const val TOOL_CALL_EVENT = "tool_call"
private const val TOOL_RESULT_EVENT = "tool_result"
private const val PERMISSION_REQUEST_EVENT = "permission_request"
private const val PERMISSION_DENIED_EVENT = "permission_denied"
private const val DONE_EVENT = "done"
private const val ERROR_EVENT = "error"

private const val NO_FOLDER_TEXT =
    "This project has no folder on the disk, so ATLAS has no files to work with. " +
        "Open a folder as a project, then try again."

/**
 * The exact change a successful file-write tool call made.
 *
 * [before] is the file's text captured at tool_call time (null when it did not
 * exist here), [after] the text on disk once the call returned.
 */
data class AppliedChange(
    val path: String,
    val before: String?,
    val after: String,
) {
    /** What the IDE's diff tab is called. */
    fun title(): String = "ATLAS: $path (applied)"
}

/**
 * One line of the conversation.
 *
 * Every entry carries an id so Compose can key a list without re-creating rows
 * as text streams in.
 */
sealed interface TranscriptEntry {
    val id: Long

    /** What the user asked. */
    data class User(
        override val id: Long,
        val text: String,
    ) : TranscriptEntry

    /** Assistant prose, updated in place as deltas arrive. */
    data class Assistant(
        override val id: Long,
        val text: String,
    ) : TranscriptEntry

    /** A tool call, with the one-line summary of what it returned. */
    data class Tool(
        override val id: Long,
        val name: String,
        val summary: String?,
        /** Null while the call is still running. */
        val success: Boolean?,
        /** The exact change to offer as a diff, when there is one to show. */
        val change: AppliedChange? = null,
    ) : TranscriptEntry

    /** Something the client says about itself, never the model's words. */
    data class Notice(
        override val id: Long,
        val text: String,
        val isError: Boolean = false,
    ) : TranscriptEntry

    /** How the run ended: the summary, the status and the reason (#236). */
    data class Done(
        override val id: Long,
        val outcome: DoneOutcome,
    ) : TranscriptEntry
}

/** Everything the panel renders. */
data class ChatUiState(
    val entries: List<TranscriptEntry> = emptyList(),
    val pending: List<PendingPermission> = emptyList(),
    val running: Boolean = false,
    val permissionMode: PermissionMode = PermissionMode.DEFAULT,
    /** Predicted changes for the open prompts, keyed by prompt id. A prompt
     * with no entry either is not a file edit or has nothing predictable to
     * show — the card then offers no diff. */
    val previews: Map<Long, EditPrediction> = emptyMap(),
)

/**
 * One conversation.
 *
 * [send] suspends for the length of the turn; the caller launches it in the
 * scope it wants the turn's lifetime tied to, and [cancel] stops it from
 * anywhere. The permission answers are sent on [scope].
 */
class ChatSession(
    private val client: TurnClient,
    private val poster: PermissionPoster,
    scope: CoroutineScope,
    /** The client's workspace root, sent as `working_dir`. */
    private val workingDir: String,
    /** The local view of that root: reads for diffs. The default is the plain
     * filesystem one, which is what the tests want; the panel passes one that
     * also refreshes the IDE's VFS. */
    private val workspace: Workspace = LocalWorkspace(workingDir),
) : PermissionUi {
    private val turns = TurnManager()
    private val permissions = PermissionFlow(turns.sessionAllowedTools, this, scope)

    private val mutableState = MutableStateFlow(ChatUiState())

    /** The transcript and controls, as the panel renders them. */
    val state: StateFlow<ChatUiState> = mutableState.asStateFlow()

    /** Pre-edit file states awaiting their tool_result, FIFO per tool name —
     * tool_result carries only the tool name, the same matching scheme the
     * reference clients use. */
    private val snapshots = mutableMapOf<String, ArrayDeque<EditSnapshot>>()

    private var nextId = 1L

    /** The permission mode of the next turn. */
    fun setPermissionMode(mode: PermissionMode) {
        mutableState.update { it.copy(permissionMode = mode) }
    }

    /**
     * Answer an open prompt. Unknown and already-settled ids are no-ops, which
     * is what a card left over from a finished turn looks like.
     */
    fun answer(
        id: Long,
        choice: PermissionChoice,
    ) {
        permissions.settleById(id, choice)
    }

    /**
     * Run one turn: append the user's message, stream the events into the
     * transcript, and end the turn whatever happens.
     *
     * Returns immediately for an empty message or while a turn is in flight.
     */
    suspend fun send(message: String) {
        val text = message.trim()
        if (text.isEmpty() || turns.busy) {
            return
        }

        val mode = mutableState.value.permissionMode
        append(TranscriptEntry.User(nextId++, text))
        // The Java version of the editor reads an empty path as the current folder.
        if (workingDir.isEmpty() || !File(workingDir).isDirectory) {
            append(TranscriptEntry.Notice(nextId++, NO_FOLDER_TEXT, isError = true))
            return
        }
        mutableState.update { it.copy(running = true) }

        try {
            turns.runTurn(client, text, mode, workingDir).collect { event -> apply(event) }
        } catch (e: CancellationException) {
            // The scope went away mid-turn (the panel was disposed); the
            // finally below still closes the turn's prompts.
            throw e
        } catch (e: Throwable) {
            // The program did not start, or it ended too early. The panel has to say
            // so — an escaping failure here would leave the user's message on
            // screen with nothing after it, which reads as a hang.
            append(
                TranscriptEntry.Notice(
                    id = nextId++,
                    text = "The turn failed: ${e.message.orEmpty()}",
                    isError = true,
                ),
            )
        } finally {
            permissions.endTurn()
            snapshots.clear()
            mutableState.update {
                it.copy(
                    running = false,
                    pending = emptyList(),
                    previews = emptyMap(),
                )
            }
        }
    }

    /** Stop the in-flight turn. A no-op when nothing is running. */
    fun cancel() {
        turns.cancel()
    }

    /**
     * Stop the turn, if any, and start a fresh conversation: drop the transcript,
     * the history, the session-approved tools and every captured diff. It waits for
     * the end of the turn, so that no late event enters the new conversation.
     */
    suspend fun reset() {
        cancel()
        state.first { !it.running }
        turns.reset()
        snapshots.clear()
        mutableState.update {
            it.copy(
                entries = emptyList(),
                pending = emptyList(),
                previews = emptyMap(),
            )
        }
    }

    // ------------------------------------------------------------------
    // PermissionUi — the panel is a renderer, so the prompts are state too.
    // ------------------------------------------------------------------

    override fun onPrompt(pending: PendingPermission) {
        // The prediction is computed here because this is the only place that
        // knows the prompt's id, which is the key the card reads it back by.
        val request = pending.request
        val target = changedFilePath(request.toolName, request.args)
        val current = target?.let { workspace.readText(it) }
        val preview = target?.let { predictEdit(request.toolName, request.args, current) }
        mutableState.update { state ->
            state.copy(
                pending = state.pending + pending,
                previews =
                    if (preview == null) {
                        state.previews
                    } else {
                        state.previews + (pending.id to preview)
                    },
            )
        }
    }

    override fun onDismiss(
        pending: PendingPermission,
        reason: DismissReason,
    ) {
        mutableState.update { state ->
            state.copy(
                pending = state.pending.filterNot { it === pending },
                previews = state.previews - pending.id,
            )
        }
    }

    override fun onPostError(
        toolName: String,
        error: Throwable,
    ) {
        append(
            TranscriptEntry.Notice(
                id = nextId++,
                text = "Could not answer the $toolName prompt: ${error.message.orEmpty()}",
                isError = true,
            ),
        )
    }

    /** Apply one stream event to the transcript and the prompts. */
    private fun apply(event: ChatEvent) {
        // Each step ignores the types it does not own, so an unknown event
        // changes nothing.
        applyTranscript(event)
        applyPermission(event)
    }

    /** The conversation itself: text, tools and the banner that ends a turn. */
    private fun applyTranscript(event: ChatEvent) {
        when (event.type) {
            TEXT_EVENT -> {
                appendText(event.payloadOrNull<TextPayload>()?.content.orEmpty())
            }

            TOOL_CALL_EVENT -> {
                appendToolCall(event)
            }

            TOOL_RESULT_EVENT -> {
                appendToolResult(event)
            }

            DONE_EVENT -> {
                append(
                    TranscriptEntry.Done(
                        id = nextId++,
                        outcome = doneOutcome(event.payloadOrNull<DonePayload>()),
                    ),
                )
            }

            ERROR_EVENT -> {
                append(
                    TranscriptEntry.Notice(
                        id = nextId++,
                        text = event.payloadOrNull<ErrorPayload>()?.error.orEmpty(),
                        isError = true,
                    ),
                )
            }

            else -> {
                Unit
            }
        }
    }

    /** The prompts, which are state too: the panel and the notification share
     * them. */
    private fun applyPermission(event: ChatEvent) {
        when (event.type) {
            PERMISSION_REQUEST_EVENT -> {
                event
                    .payloadOrNull<PermissionRequestPayload>()
                    ?.let { permissions.handleRequest(poster, it) }
            }

            PERMISSION_DENIED_EVENT -> {
                val tool = event.payloadOrNull<PermissionDeniedPayload>()?.tool.orEmpty()
                permissions.handleDenied(tool)
            }

            else -> {
                Unit
            }
        }
    }

    /** A tool call: its chip and the snapshot of the file before the call. */
    private fun appendToolCall(event: ChatEvent) {
        val call = event.payloadOrNull<ToolCallPayload>()
        val name = call?.name.orEmpty()
        append(
            TranscriptEntry.Tool(
                id = nextId++,
                name = name,
                summary = null,
                success = null,
            ),
        )
        // Snapshot the target now (before permission/execution) so a successful
        // result can show the exact applied change. At tool_call time rather
        // than permission time: accept-edits and yolo turns never raise a
        // permission_request.
        changedFilePath(name, call?.args)?.let { target ->
            snapshots
                .getOrPut(name) { ArrayDeque() }
                .addLast(EditSnapshot(target, workspace.readText(target)))
        }
    }

    /** A tool result: the chip's outcome, the applied change and the VFS
     * refresh. A failed result takes its snapshot and shows no change. */
    private fun appendToolResult(event: ChatEvent) {
        val result = event.payloadOrNull<ToolResultPayload>()
        val tool = result?.tool.orEmpty()
        val snapshot = snapshots[tool]?.removeFirstOrNull()
        val changed = snapshot?.takeIf { result?.success == true }
        append(
            TranscriptEntry.Tool(
                id = nextId++,
                name = tool,
                summary = summarizeToolResult(tool, result?.data),
                success = result?.success,
                change = changed?.let { appliedChange(it) },
            ),
        )
        changed?.let { workspace.changed(it.path) }
    }

    /**
     * The change that is now on the disk, or null when the file is gone.
     *
     * Read immediately: the program writes before it gives the result, and a
     * later read could already include the NEXT edit to the same file.
     */
    private fun appliedChange(snapshot: EditSnapshot): AppliedChange? =
        workspace.readText(snapshot.path)?.let { after ->
            AppliedChange(snapshot.path, snapshot.before, after)
        }

    /** Trail a delta onto the streaming assistant entry, or start one. */
    private fun appendText(delta: String) {
        if (delta.isEmpty()) {
            return
        }
        val last = mutableState.value.entries.lastOrNull() as? TranscriptEntry.Assistant
        if (last == null) {
            append(TranscriptEntry.Assistant(nextId++, delta))
        } else {
            mutableState.update { state ->
                state.copy(
                    entries = state.entries.dropLast(1) + last.copy(text = last.text + delta),
                )
            }
        }
    }

    private fun append(entry: TranscriptEntry) {
        mutableState.update { it.copy(entries = it.entries + entry) }
    }

    /** The file state captured at tool_call time. */
    private data class EditSnapshot(
        val path: String,
        val before: String?,
    )
}
