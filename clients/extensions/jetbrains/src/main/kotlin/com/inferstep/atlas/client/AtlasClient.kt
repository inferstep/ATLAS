// HTTP client for the status route of the ATLAS endpoint: GET /ready.
//
// No com.intellij imports: this layer runs under plain JUnit.
package com.inferstep.atlas.client

import io.ktor.client.HttpClient
import io.ktor.client.engine.java.Java
import io.ktor.client.request.prepareGet
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.withTimeoutOrNull

/** The endpoint waits up to 5 seconds for the engine before it answers 503,
 * so a shorter limit here would show a hung engine as "not reachable". */
private const val READY_TIMEOUT_MS = 10_000L

/**
 * A client for one ATLAS endpoint.
 *
 * Close it when the owning component goes away, to release the connection pool.
 */
class AtlasClient(
    baseUrl: String,
    private val readyTimeoutMs: Long = READY_TIMEOUT_MS,
) : AutoCloseable {
    private val root: String = baseUrl.trimEnd('/')

    private val http: HttpClient = HttpClient(Java)

    /** GET /ready. The status code is the whole answer: the endpoint sends no body. */
    suspend fun getReady(): AtlasStatus {
        val statusCode =
            try {
                withTimeoutOrNull(readyTimeoutMs) {
                    http.prepareGet("$root/ready").execute { it.status.value }
                }
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                null
            }
        return when (statusCode) {
            200 -> AtlasStatus.READY
            503 -> AtlasStatus.STARTING
            else -> AtlasStatus.UNREACHABLE
        }
    }

    override fun close() {
        http.close()
    }
}
