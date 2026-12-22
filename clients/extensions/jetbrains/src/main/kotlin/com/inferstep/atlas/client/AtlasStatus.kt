package com.inferstep.atlas.client

/** What GET /ready says about the endpoint, and the text the status bar's
 * tooltip gives for it. */
enum class AtlasStatus(
    val detail: String,
) {
    READY("ready"),

    /** The endpoint runs, but its engine does not answer yet. */
    STARTING("starting, the engine does not answer yet"),

    UNREACHABLE("not reachable"),
}
