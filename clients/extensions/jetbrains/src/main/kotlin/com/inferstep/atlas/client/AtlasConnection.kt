package com.inferstep.atlas.client

/**
 * Where the endpoint is.
 *
 * The plugin's settings (settings/AtlasSettings) hold the URL.
 * [fromEnvironment] is the fallback for an install that configured the
 * variable the TUI and `atlas doctor` use.
 */
data class AtlasConnection(
    val url: String,
) {
    companion object {
        /** The documented default (docs/guides/CONFIGURATION.md). */
        const val DEFAULT_URL = "http://127.0.0.1:8090"

        /** The endpoint's URL, honoured by the TUI as its `--proxy` default. */
        const val URL_ENV = "ATLAS_PROXY_URL"

        /** Read the connection from the environment. A blank `ATLAS_PROXY_URL`
         * falls back to the default. */
        fun fromEnvironment(env: (String) -> String? = System::getenv): AtlasConnection =
            AtlasConnection(normalizeProxyUrl(env(URL_ENV)))
    }
}

/**
 * The URL a client should use for a configured value.
 *
 * A blank value (the default in settings) means "not configured", so the
 * documented default applies. Trailing slashes are removed once here rather
 * than in every caller.
 */
fun normalizeProxyUrl(raw: String?): String {
    val trimmed = raw?.trim().orEmpty()
    if (trimmed.isEmpty()) {
        return AtlasConnection.DEFAULT_URL
    }
    val stripped = trimmed.trimEnd('/')
    return if (stripped.isEmpty() || stripped.endsWith(":")) trimmed else stripped
}
