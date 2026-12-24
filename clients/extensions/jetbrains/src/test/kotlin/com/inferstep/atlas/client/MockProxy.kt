// A real HTTP server fixture that answers GET /ready the way the ATLAS
// endpoint does: a status code and no body. It drives integration tests of
// AtlasClient without a live endpoint.
//
// A port of clients/extensions/vscode/test/fixtures/mockProxy.ts, on the JDK's own
// com.sun.net.httpserver so the fixture adds no dependency the plugin does not
// already have.
package com.inferstep.atlas.client

import com.sun.net.httpserver.HttpServer
import java.net.InetSocketAddress
import java.util.concurrent.CopyOnWriteArrayList

/** One request the fixture received, for assertions about what the client sent. */
data class RecordedRequest(
    val path: String,
    val authorization: String?,
)

class MockProxy(
    private val readyStatus: Int = 200,
) : AutoCloseable {
    val requests = CopyOnWriteArrayList<RecordedRequest>()

    private val server: HttpServer =
        HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0).apply {
            createContext("/") { exchange ->
                val path = exchange.requestURI.path
                requests +=
                    RecordedRequest(path, exchange.requestHeaders.getFirst("Authorization"))
                // A length of -1 sends no body.
                exchange.sendResponseHeaders(if (path == "/ready") readyStatus else 404, -1)
                exchange.close()
            }
            start()
        }

    /** The fixture's base URL, e.g. `http://127.0.0.1:41231`. */
    val url: String
        get() = "http://127.0.0.1:${server.address.port}"

    override fun close() {
        server.stop(0)
    }
}
