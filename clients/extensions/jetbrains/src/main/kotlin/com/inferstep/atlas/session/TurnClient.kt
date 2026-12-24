// The client surface the session layer needs. Keeping it this small lets a test
// pass a fake.
package com.inferstep.atlas.session

import com.inferstep.atlas.protocol.AgentRequest
import com.inferstep.atlas.protocol.ChatEvent
import kotlinx.coroutines.flow.Flow

/** One agent turn, streaming. Satisfied by [HarnessClient]. */
interface TurnClient {
    /** Stream the turn's events. A turn that cannot run fails with the text for the user. */
    fun agentTurn(request: AgentRequest): Flow<ChatEvent>

    /** Stop the turn. Returns at once; the stream then ends with a `done` event. */
    fun cancelTurn()
}
