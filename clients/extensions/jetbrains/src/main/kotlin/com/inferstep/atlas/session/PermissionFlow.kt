// The permission flow for mid-turn `permission_request` events. Pure logic, no
// Composable and no Swing: the UI is injected through [PermissionUi], so the
// flow runs under plain JUnit.
//
// Conventions:
//   - The harness program decides when to ask. Each request opens a prompt, and
//     only the user answers it.
//   - "Allow for session" adds the tool to the allowlist, which goes with the next
//     task, AND answers with scope "session" so the in-flight turn honours it too.
//   - "Allow for session" on a deletion allows this request only.
//   - An answer that does not reach the program is reported to the UI, never rethrown.
package com.inferstep.atlas.session

import com.inferstep.atlas.protocol.PermissionDecision
import com.inferstep.atlas.protocol.PermissionDecisionRequest
import com.inferstep.atlas.protocol.PermissionRequestPayload
import com.inferstep.atlas.protocol.PermissionScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch

/** Where a decision goes. A `fun interface`, so a test can pass a lambda;
 * [HarnessClient] satisfies it in production. */
fun interface PermissionPoster {
    suspend fun postPermissionDecision(decision: PermissionDecisionRequest)
}

/** What the user picked on a prompt. */
enum class PermissionChoice {
    ALLOW_ONCE,
    ALLOW_SESSION,
    DENY,
}

/** Why a pending prompt went away. */
enum class DismissReason {
    /** The user answered it. */
    ANSWERED,

    /** The program resolved it on its side. */
    DENIED_REMOTE,

    /** The turn ended with the prompt still open. */
    TURN_ENDED,
}

/** The UI surface the flow drives. Every callback is fire-and-forget from the
 * flow's point of view. */
interface PermissionUi {
    /** Show the prompt (an inline card in the tool window). */
    fun onPrompt(pending: PendingPermission)

    /** Remove or resolve the prompt. When [reason] is [DismissReason.ANSWERED],
     * [PendingPermission.choice] carries what the user picked. */
    fun onDismiss(
        pending: PendingPermission,
        reason: DismissReason,
    )

    /** The answer did not reach the program. */
    fun onPostError(
        toolName: String,
        error: Throwable,
    )
}

/**
 * One live permission prompt.
 *
 * More than one surface can call [settle] for the same request (a keyboard
 * shortcut and the button); the first answer wins and later calls are no-ops.
 */
class PendingPermission(
    /** Stable id for routing a click back to this prompt. */
    val id: Long,
    val request: PermissionRequestPayload,
    private val onSettle: (PendingPermission, PermissionChoice) -> Unit,
) {
    /** The winning choice, once a user settled it. */
    var choice: PermissionChoice? = null
        private set

    private var settled = false

    val isSettled: Boolean
        get() = settled

    /** Record the user's answer. Returns true when this call decided the
     * request, false when another surface — or a remote deny — beat it. */
    fun settle(picked: PermissionChoice): Boolean {
        if (settled) {
            return false
        }
        settled = true
        choice = picked
        onSettle(this, picked)
        return true
    }

    /** Mark settled without a user choice (remote deny, turn end), so a late
     * click becomes a no-op. */
    fun dismiss() {
        settled = true
    }
}

/**
 * A request whose answer covers only itself.
 *
 * The program marks deletions `one_time_only`, and `delete_file` is treated so
 * without the mark too. One "Allow for Session" must not answer a later deletion
 * without the user seeing which file.
 */
fun isOneTimeOnly(request: PermissionRequestPayload): Boolean =
    request.oneTimeOnly || request.toolName == DELETE_FILE_TOOL

/** The tool whose approvals never outlive the file they name. */
private const val DELETE_FILE_TOOL = "delete_file"

/**
 * Tracks the open prompts for one turn and sends the answers.
 *
 * Holds no coroutines of its own beyond the fire-and-forget answers,
 * which run on [scope].
 */
class PermissionFlow(
    /** Shared with [TurnManager] — an addition here is sent as
     * `session_allowed_tools` on every later turn. */
    private val sessionAllowedTools: MutableSet<String>,
    private val ui: PermissionUi,
    private val scope: CoroutineScope,
) {
    private var pending: List<PendingPermission> = emptyList()
    private var nextId = 1L

    /** Handle a `permission_request` event from the stream. */
    fun handleRequest(
        poster: PermissionPoster,
        request: PermissionRequestPayload,
    ) {
        val once = isOneTimeOnly(request)
        val prompt =
            PendingPermission(nextId++, request) { settled, picked ->
                pending = pending.filterNot { it === settled }
                val forSession = picked == PermissionChoice.ALLOW_SESSION && !once
                if (forSession) {
                    sessionAllowedTools.add(request.toolName)
                }
                post(
                    poster = poster,
                    request = request,
                    decision =
                        if (picked == PermissionChoice.DENY) {
                            PermissionDecision.DENY
                        } else {
                            PermissionDecision.ALLOW
                        },
                    permissionScope =
                        if (forSession) PermissionScope.SESSION else PermissionScope.ONCE,
                )
                ui.onDismiss(settled, DismissReason.ANSWERED)
            }
        pending = pending + prompt
        ui.onPrompt(prompt)
    }

    /** Handle a `permission_denied` event: dismiss the oldest matching prompt
     * that is still open. */
    fun handleDenied(toolName: String) {
        val match = pending.firstOrNull { it.request.toolName == toolName } ?: return
        match.dismiss()
        pending = pending.filterNot { it === match }
        ui.onDismiss(match, DismissReason.DENIED_REMOTE)
    }

    /** The turn is over (done, error or cancel) — nothing is left to answer. */
    fun endTurn() {
        val open = pending
        pending = emptyList()
        open.forEach { prompt ->
            prompt.dismiss()
            ui.onDismiss(prompt, DismissReason.TURN_ENDED)
        }
    }

    /** Route an answer by prompt id. An unknown or already-settled id is a
     * no-op, which is what a stale card after a turn ends looks like. */
    fun settleById(
        id: Long,
        choice: PermissionChoice,
    ): Boolean {
        val prompt = pending.firstOrNull { it.id == id } ?: return false
        return prompt.settle(choice)
    }

    private fun post(
        poster: PermissionPoster,
        request: PermissionRequestPayload,
        decision: PermissionDecision,
        permissionScope: PermissionScope,
    ) {
        // `this@PermissionFlow.scope` is the coroutine scope; the parameter is
        // the wire-level permission scope, and the two names must not collide.
        this.scope.launch {
            try {
                poster.postPermissionDecision(
                    PermissionDecisionRequest(
                        toolCallId = request.toolCallId,
                        decision = decision,
                        scope = permissionScope,
                    ),
                )
            } catch (e: CancellationException) {
                throw e
            } catch (e: Throwable) {
                ui.onPostError(request.toolName, e)
            }
        }
    }
}
