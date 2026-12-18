// Integration tests for AtlasClient against the in-process mock proxy: /ready,
// /version, the token header and the proxy's error envelope.
package com.inferstep.atlas.client

import com.inferstep.atlas.protocol.AtlasErrorCodes
import kotlinx.coroutines.runBlocking
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertThrows
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.Arguments
import org.junit.jupiter.params.provider.MethodSource

class AtlasClientTest {
    @Test
    fun `sends the token when the install has one, and no authorization header otherwise`() =
        runBlocking {
            MockProxy().use { proxy ->
                AtlasClient(proxy.url, token = "s3cret").use { client -> client.getReady() }
                AtlasClient(proxy.url).use { client -> client.getReady() }

                assertEquals("Bearer s3cret", proxy.requests[0].authorization)
                assertEquals("application/json", proxy.requests[0].accept)
                assertNull(proxy.requests[1].authorization)
            }
        }

    @ParameterizedTest(name = "{0}")
    @MethodSource("failedRequests")
    fun `a failed request keeps the proxy's status, code and detail`(
        name: String,
        status: Int,
        body: String,
        code: String,
        detail: String,
    ) {
        MockProxy(MockProxy.Options(readyStatus = status, readyBody = body)).use { proxy ->
            AtlasClient(proxy.url).use { client ->
                val error =
                    assertThrows(AtlasApiError::class.java) {
                        runBlocking { client.getReady() }
                    }

                assertEquals(status, error.status, name)
                assertEquals(code, error.code, name)
                assertEquals(detail, error.detail, name)
                assertEquals(status == 401, error.isUnauthorized, name)
            }
        }
    }

    @Test
    fun `ready returns the gate body for both 200 and 503`() =
        runBlocking {
            MockProxy().use { proxy ->
                AtlasClient(proxy.url).use { client ->
                    assertTrue(client.getReady().ready)
                }
            }
            MockProxy(
                MockProxy.Options(
                    readyStatus = 503,
                    readyBody =
                        """{"ready":false,"inference":true,"lens_ready":false,""" +
                            """"sandbox":true,"v3":true,"lens_reason":"no artifacts"}""",
                ),
            ).use { proxy ->
                AtlasClient(proxy.url).use { client ->
                    val ready = client.getReady()
                    assertFalse(ready.ready)
                    assertFalse(ready.lensReady)
                    assertEquals("no artifacts", ready.lensReason)
                }
            }
        }

    @Test
    fun `version reads the additive measurement fields, even through a trailing slash`() =
        runBlocking {
            MockProxy().use { proxy ->
                AtlasClient("${proxy.url}///").use { client ->
                    val version = client.getVersion()

                    assertEquals("/version", proxy.requests.single().path)
                    assertEquals("1.0.0", version.apiVersion)
                    assertEquals(1, version.protocolVersion)
                    assertEquals("strict", version.grammarMode)
                    assertEquals(600, version.sessionTimeoutSeconds)
                }
            }
        }

    private companion object {
        @JvmStatic
        fun failedRequests(): List<Arguments> =
            listOf(
                Arguments.of(
                    "401 with the proxy's envelope",
                    401,
                    """{"error":"unauthorized","detail":"missing token","api_version":"1.0.0"}""",
                    AtlasErrorCodes.UNAUTHORIZED,
                    "missing token",
                ),
                Arguments.of(
                    "400 with the proxy's envelope",
                    400,
                    """{"error":"invalid_input","detail":"said no","api_version":"1.0.0"}""",
                    AtlasErrorCodes.INVALID_INPUT,
                    "said no",
                ),
                Arguments.of(
                    "500 with the proxy's envelope",
                    500,
                    """{"error":"internal_error","detail":"said no","api_version":"1.0.0"}""",
                    AtlasErrorCodes.INTERNAL_ERROR,
                    "said no",
                ),
                Arguments.of(
                    "502 with a non-JSON body, kept as the detail",
                    502,
                    "bad gateway",
                    "",
                    "bad gateway",
                ),
            )
    }
}
