// A real HTTP server fixture that answers GET /ready and GET /version the way
// atlas-proxy does. It drives integration tests of AtlasClient without a live
// proxy.
//
// A port of clients/extensions/vscode/test/fixtures/mockProxy.ts, on the JDK's own
// com.sun.net.httpserver so the fixture adds no dependency the plugin does not
// already have.
package com.inferstep.atlas.client

import com.sun.net.httpserver.HttpExchange
import com.sun.net.httpserver.HttpServer
import java.net.InetSocketAddress
import java.util.concurrent.CopyOnWriteArrayList
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors

/** One request the fixture received, for assertions about what the client sent. */
data class RecordedRequest(
    val method: String,
    val path: String,
    val authorization: String?,
    val accept: String?,
)

class MockProxy(
    private val options: Options = Options(),
) : AutoCloseable {
    data class Options(
        val readyStatus: Int = 200,
        val readyBody: String =
            """{"ready":true,"inference":true,"lens_ready":true,"sandbox":true,"v3":true}""",
    )

    val requests = CopyOnWriteArrayList<RecordedRequest>()

    private val executor: ExecutorService = Executors.newCachedThreadPool()

    private val server: HttpServer =
        HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0).apply {
            executor = this@MockProxy.executor
            createContext("/") { exchange -> handle(exchange) }
            start()
        }

    /** The fixture's base URL, e.g. `http://127.0.0.1:41231`. */
    val url: String
        get() = "http://127.0.0.1:${server.address.port}"

    override fun close() {
        server.stop(0)
        executor.shutdownNow()
    }

    private fun handle(exchange: HttpExchange) {
        val path = exchange.requestURI.path
        requests +=
            RecordedRequest(
                method = exchange.requestMethod,
                path = path,
                authorization = exchange.requestHeaders.getFirst("Authorization"),
                accept = exchange.requestHeaders.getFirst("Accept"),
            )
        when (path) {
            "/ready" -> {
                json(exchange, options.readyStatus, options.readyBody)
            }

            "/version" -> {
                json(
                    exchange,
                    200,
                    """{"api_version":"1.0.0","protocol_version":1,""" +
                        """"error_codes":["unauthorized","invalid_input"],""" +
                        """"grammar_mode":"strict","session_timeout_s":600}""",
                )
            }

            else -> {
                json(exchange, 404, """{"error":"invalid_input","detail":"no route"}""")
            }
        }
    }

    private fun json(
        exchange: HttpExchange,
        status: Int,
        body: String,
    ) {
        val bytes = body.toByteArray()
        exchange.responseHeaders.add("Content-Type", "application/json")
        exchange.sendResponseHeaders(status, bytes.size.toLong())
        exchange.responseBody.use { it.write(bytes) }
    }
}
