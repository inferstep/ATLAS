// The client surface the session layer needs, and the client the plugin uses
// until the harness of ATLAS 4.0 exists.
//
// Keeping the surface structural (two methods, no Ktor types but the Flow it
// returns) lets a test pass a fake, exactly as the VS Code client does with
// TurnClient.
package com.inferstep.atlas.session

import com.inferstep.atlas.protocol.AgentRequest
import com.inferstep.atlas.protocol.ChatEvent
import com.inferstep.atlas.protocol.PermissionDecisionRequest
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flowOf
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

/** One agent turn, streaming. Satisfied by [NoHarnessClient]. */
interface TurnClient {
    /** Stream the turn's events. Cancelling the collection aborts the turn,
     * which is the primary cancel mechanism. */
    fun agentTurn(request: AgentRequest): Flow<ChatEvent>

    /** Cancel the turn, best-effort. Returns false when nothing was in flight. */
    suspend fun cancelTurn(sessionId: String): Boolean
}

/** What a turn shows until the harness of ATLAS 4.0 exists. The VS Code
 * extension shows the same text. */
const val NO_HARNESS_TEXT =
    "This build has no chat, because ATLAS 4.0 removed the 3.x agent loop. " +
        "The chat comes back with the new harness."

/** The production client: each turn ends at once with one error event, and
 * nothing goes on the network. */
object NoHarnessClient :
    TurnClient,
    PermissionPoster {
    override fun agentTurn(request: AgentRequest): Flow<ChatEvent> =
        flowOf(ChatEvent("error", JsonObject(mapOf("error" to JsonPrimitive(NO_HARNESS_TEXT)))))

    override suspend fun cancelTurn(sessionId: String): Boolean = false

    override suspend fun postPermissionDecision(decision: PermissionDecisionRequest) = Unit
}
