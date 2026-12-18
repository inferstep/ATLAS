// HTTP client for the status routes of the atlas-proxy: /ready and /version.
// Authorization: Bearer <token> goes on every request when a token is set.
//
// No com.intellij imports: this layer runs under plain JUnit.
package com.inferstep.atlas.client

import com.inferstep.atlas.protocol.AtlasJson
import com.inferstep.atlas.protocol.ErrorEnvelope
import com.inferstep.atlas.protocol.ReadyResponse
import com.inferstep.atlas.protocol.VersionResponse
import io.ktor.client.HttpClient
import io.ktor.client.engine.java.Java
import io.ktor.client.request.HttpRequestBuilder
import io.ktor.client.request.header
import io.ktor.client.request.prepareGet
import io.ktor.client.statement.HttpResponse
import io.ktor.client.statement.bodyAsText
import io.ktor.http.ContentType
import io.ktor.http.HttpHeaders
import io.ktor.http.HttpStatusCode
import io.ktor.http.contentType
import io.ktor.http.isSuccess
import kotlinx.serialization.json.Json

private const val READY_PATH = "/ready"
private const val VERSION_PATH = "/version"

/**
 * Error carrying the proxy's stable envelope when one was parseable.
 *
 * Callers switch on [code] (the closed set in `AtlasErrorCodes`), never on the
 * human [detail].
 */
class AtlasApiError(
    val status: Int,
    val code: String,
    val detail: String,
) : Exception(if (code.isEmpty()) "HTTP $status: $detail" else "$code: $detail") {
    /** True when the proxy rejected the request for a missing or bad token. */
    val isUnauthorized: Boolean
        get() = status == HttpStatusCode.Unauthorized.value

    companion object {
        /**
         * Read the stable error envelope out of a failed response. Must be
         * called while the response is still open — inside a Ktor `execute`
         * block — because it reads the body.
         */
        suspend fun from(response: HttpResponse): AtlasApiError {
            val body = response.bodyAsText()
            val envelope =
                try {
                    AtlasJson.decodeFromString(ErrorEnvelope.serializer(), body)
                } catch (_: Exception) {
                    // A non-JSON body (a reverse proxy's error page, say): keep
                    // the raw text as the detail, like the reference client.
                    ErrorEnvelope(detail = body.trim())
                }
            return AtlasApiError(response.status.value, envelope.error, envelope.detail)
        }
    }
}

/**
 * A client for one atlas-proxy.
 *
 * Close it when the owning component goes away, to release the connection pool.
 */
class AtlasClient(
    baseUrl: String,
    private val token: String = "",
    private val json: Json = AtlasJson,
) : AutoCloseable {
    private val root: String = baseUrl.trimEnd('/')

    private val http: HttpClient =
        HttpClient(Java) {
            // The proxy writes its own error envelopes; a non-2xx is data, not
            // something the engine should raise for us.
            expectSuccess = false
        }

    /**
     * GET /ready. Returns the gate body for both 200 and 503 — the shape is the
     * same and only [ReadyResponse.ready] differs. A network failure throws.
     */
    suspend fun getReady(): ReadyResponse =
        get(READY_PATH) { response ->
            if (!response.status.isSuccess() &&
                response.status.value != HttpStatusCode.ServiceUnavailable.value
            ) {
                throw AtlasApiError.from(response)
            }
            json.decodeFromString(ReadyResponse.serializer(), response.bodyAsText())
        }

    /** GET /version — API version, SSE protocol version, the error-code set. */
    suspend fun getVersion(): VersionResponse =
        get(VERSION_PATH) { response ->
            if (!response.status.isSuccess()) {
                throw AtlasApiError.from(response)
            }
            json.decodeFromString(VersionResponse.serializer(), response.bodyAsText())
        }

    override fun close() {
        http.close()
    }

    /**
     * GET with the body consumed inside the Ktor statement block.
     *
     * The block has to do the reading: `prepareGet(...).execute { }` releases
     * the response when the block returns, so handing the [HttpResponse] back
     * out and reading it afterwards is a use-after-release.
     */
    private suspend fun <T> get(
        path: String,
        parse: suspend (HttpResponse) -> T,
    ): T = http.prepareGet(url(path)) { applyJsonHeaders() }.execute { parse(it) }

    private fun url(path: String): String = root + path

    private fun HttpRequestBuilder.applyJsonHeaders() {
        contentType(ContentType.Application.Json)
        header(HttpHeaders.Accept, "application/json")
        if (token.isNotEmpty()) {
            header(HttpHeaders.Authorization, "Bearer $token")
        }
    }
}
