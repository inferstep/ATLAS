// AtlasConnection: the documented default and URL normalization.
package com.inferstep.atlas.client

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Test
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.Arguments
import org.junit.jupiter.params.provider.MethodSource

class AtlasConnectionTest {
    @Test
    fun `reads the documented variable`() {
        val connection =
            AtlasConnection.fromEnvironment { name ->
                if (name == AtlasConnection.URL_ENV) "http://127.0.0.1:18090" else null
            }

        assertEquals("http://127.0.0.1:18090", connection.url)
    }

    @Test
    fun `with no variable set, the url is the documented default`() {
        val connection = AtlasConnection.fromEnvironment { null }

        assertEquals("http://127.0.0.1:8090", connection.url)
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("urls")
    fun `normalizes the configured url`(
        name: String,
        raw: String?,
        want: String,
    ) {
        assertEquals(want, normalizeProxyUrl(raw), name)
    }

    companion object {
        @JvmStatic
        fun urls(): List<Arguments> =
            listOf(
                Arguments.of("blank uses the documented default", "", AtlasConnection.DEFAULT_URL),
                Arguments.of(
                    "whitespace uses the documented default",
                    "  ",
                    AtlasConnection.DEFAULT_URL,
                ),
                Arguments.of("null uses the documented default", null, AtlasConnection.DEFAULT_URL),
                Arguments.of(
                    "a trailing slash is removed",
                    "http://127.0.0.1:8090/",
                    "http://127.0.0.1:8090",
                ),
                Arguments.of(
                    "surrounding whitespace is removed",
                    "  http://127.0.0.1:8090  ",
                    "http://127.0.0.1:8090",
                ),
                Arguments.of(
                    "a scheme-only value is left alone",
                    "http://",
                    "http://",
                ),
            )
    }
}
