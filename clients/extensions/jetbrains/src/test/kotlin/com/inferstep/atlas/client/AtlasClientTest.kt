// Integration tests for AtlasClient against the in-process mock proxy: the
// state that each answer of GET /ready gives, and the request itself.
package com.inferstep.atlas.client

import kotlinx.coroutines.runBlocking
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Test
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.CsvSource
import java.net.InetAddress
import java.net.ServerSocket

class AtlasClientTest {
    @ParameterizedTest
    @CsvSource("200, READY", "503, STARTING", "404, UNREACHABLE")
    fun `the status code gives the state, with an empty body`(
        statusCode: Int,
        want: AtlasStatus,
    ) {
        MockProxy(readyStatus = statusCode).use { proxy ->
            AtlasClient(proxy.url).use { client ->
                assertEquals(want, runBlocking { client.getReady() })
            }
        }
    }

    @Test
    fun `a closed port is unreachable`() {
        val closedUrl = MockProxy().use { it.url }

        AtlasClient(closedUrl).use { client ->
            assertEquals(AtlasStatus.UNREACHABLE, runBlocking { client.getReady() })
        }
    }

    @Test
    fun `no answer within the time limit is unreachable`() {
        // The system accepts the connection, and nothing ever answers it.
        ServerSocket(0, 1, InetAddress.getByName("127.0.0.1")).use { silent ->
            val url = "http://127.0.0.1:${silent.localPort}"
            AtlasClient(url, readyTimeoutMs = 200).use { client ->
                assertEquals(AtlasStatus.UNREACHABLE, runBlocking { client.getReady() })
            }
        }
    }

    @Test
    fun `the request has no authorization header, and a trailing slash does not change its path`() {
        MockProxy().use { proxy ->
            AtlasClient("${proxy.url}///").use { client -> runBlocking { client.getReady() } }

            val request = proxy.requests.single()
            assertEquals("/ready", request.path)
            assertNull(request.authorization)
        }
    }
}
