// Protocol types for the atlas-proxy public client API.
//
// Mirrors clients/extensions/vscode/src/client/types.ts and docs/reference/API.md; the field
// tags in services/proxy/internal/wire/ are the source of truth, so every name here that
// differs from the Kotlin identifier is pinned with @SerialName to the exact
// wire name.
//
// Nothing in this package may import com.intellij.*: the layer exists so the
// protocol can be exercised with plain JUnit, without launching an IDE.
package com.inferstep.atlas.protocol

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.decodeFromJsonElement

/**
 * The one [Json] instance the client uses for both directions.
 *
 * `ignoreUnknownKeys` is the forward-compatibility rule: the proxy adds
 * fields to payloads additively, and a client that throws on them is a client
 * that breaks on a proxy upgrade. `explicitNulls = false` keeps an absent
 * optional field absent on the wire rather than sending an explicit null.
 */
val AtlasJson: Json =
    Json {
        ignoreUnknownKeys = true
        explicitNulls = false
        encodeDefaults = false
    }

// ---------------------------------------------------------------------------
// The event envelope
// ---------------------------------------------------------------------------

/**
 * One event on the stream of a turn: `{"type":"<name>","data":{...}}`.
 *
 * `data` is deliberately left as a raw [JsonElement] at the envelope level.
 * The program sends event types the client does not render and may add more, so
 * an unknown type has to
 * survive the envelope and only fail when someone asks for a payload shape it
 * does not have. Use [payload] for that: it decodes on demand and throws for
 * a shape mismatch, which is the caller's own type error, not a stream error.
 *
 * A decoder of this envelope must switch on [type] first; a payload type is
 * only meaningful for the event type it belongs to.
 */
@Serializable
data class ChatEvent(
    val type: String,
    val data: JsonElement = JsonObject(emptyMap()),
)

/** Decode this event's `data` as [T]; throws if the payload is not that shape. */
inline fun <reified T> ChatEvent.payload(json: Json = AtlasJson): T =
    json.decodeFromJsonElement<T>(data)

/**
 * Decode this event's `data` as [T], or null when it is not that shape.
 *
 * Note what "not that shape" means here. Every payload field has a default, so
 * a JSON *object* with keys this type does not know decodes successfully to an
 * all-defaults instance — that is the forward-compatibility rule working, not
 * a failure. This returns null for a payload of the wrong JSON kind (an array
 * or a scalar where an object is expected), which is the case worth guarding.
 */
inline fun <reified T> ChatEvent.payloadOrNull(json: Json = AtlasJson): T? =
    try {
        payload(json)
    } catch (_: SerializationException) {
        null
    }

// ---------------------------------------------------------------------------
// The turn request
// ---------------------------------------------------------------------------

/** Permission mode for a turn (`mode` of the turn request). */
@Serializable
enum class PermissionMode {
    @SerialName("default")
    DEFAULT,

    @SerialName("accept-edits")
    ACCEPT_EDITS,

    @SerialName("yolo")
    YOLO,
    ;

    /** The wire name, which is also what a settings file stores. */
    fun wireName(): String =
        when (this) {
            DEFAULT -> "default"
            ACCEPT_EDITS -> "accept-edits"
            YOLO -> "yolo"
        }

    companion object {
        /** Parse a stored wire name. An absent or unknown one means `default`,
         * the mode the proxy uses when no mode is sent. */
        fun fromWire(raw: String?): PermissionMode =
            when (raw?.trim()) {
                "accept-edits" -> ACCEPT_EDITS
                "yolo" -> YOLO
                else -> DEFAULT
            }
    }
}

/** One prior-turn message replayed to the proxy on each turn.
 * The proxy caps history at the most recent 40 entries. */
@Serializable
data class HistoryMessage(
    val role: String,
    val content: String,
)

/**
 * The content of a replayed assistant history entry.
 *
 * An assistant turn is re-wrapped in the `{"type":"text","content":…}`
 * envelope rather than replayed as bare prose. The proxy keeps
 * one history format for both clients, so this is the client's half of that
 * convention, and the one place it is written.
 */
fun assistantHistoryContent(text: String): String =
    AtlasJson.encodeToString(
        JsonObject.serializer(),
        buildJsonObject {
            put("type", JsonPrimitive("text"))
            put("content", JsonPrimitive(text))
        },
    )

/**
 * The body of a turn request. Field names match the anonymous struct in
 * handleAgent in server_agent.go of the 3.x proxy.
 */
@Serializable
data class AgentRequest(
    val message: String,
    @SerialName("working_dir") val workingDir: String,
    val mode: PermissionMode = PermissionMode.DEFAULT,
    /** Required to cancel a turn and to answer a permission request: the
     * proxy keys the cancel handle and pending permission requests by this id. */
    @SerialName("session_id") val sessionId: String,
    val history: List<HistoryMessage>? = null,
    /** Tools the user approved for the whole session; re-sent every turn. */
    @SerialName("session_allowed_tools") val sessionAllowedTools: List<String>? = null,
)

// ---------------------------------------------------------------------------
// The answer to a permission request
// ---------------------------------------------------------------------------

/** The body of the answer to a permission request. */
@Serializable
data class PermissionDecisionRequest(
    @SerialName("session_id") val sessionId: String,
    @SerialName("tool_call_id") val toolCallId: String,
    val decision: PermissionDecision,
    val scope: PermissionScope,
)

/** `decision` of the answer. Anything other than `allow` denies. */
@Serializable
enum class PermissionDecision {
    @SerialName("allow")
    ALLOW,

    @SerialName("deny")
    DENY,
}

/** `scope` of the answer. `session` skips re-prompting for the same
 * tool for the rest of the turn; the proxy downgrades it for `delete_file`. */
@Serializable
enum class PermissionScope {
    @SerialName("once")
    ONCE,

    @SerialName("session")
    SESSION,
}

// ---------------------------------------------------------------------------
// Event payloads
// ---------------------------------------------------------------------------

/** `reasoning_token` — one delta of `reasoning_content`, not of tool content. */
@Serializable
data class ReasoningTokenPayload(
    val text: String = "",
)

/** `tool_call` — the model emitted a tool call. `args` is raw JSON. */
@Serializable
data class ToolCallPayload(
    val name: String = "",
    val args: JsonElement = JsonObject(emptyMap()),
    val turn: Int = 0,
)

/** `tool_result` — a tool finished executing. `data` is raw JSON. */
@Serializable
data class ToolResultPayload(
    val tool: String = "",
    val success: Boolean = false,
    val data: JsonElement = JsonObject(emptyMap()),
    val error: String? = null,
    /** Go duration string, e.g. "245ms". */
    val elapsed: String? = null,
)

/**
 * `permission_request` — a destructive tool call is awaiting approval. The
 * turn pauses until the client answers, disconnects,
 * cancels, or the fail-safe timeout denies.
 */
@Serializable
data class PermissionRequestPayload(
    @SerialName("tool_name") val toolName: String = "",
    val args: JsonElement = JsonObject(emptyMap()),
    /** Human-readable description of the pending call. */
    val message: String = "",
    /** Echo back in [PermissionDecisionRequest]. */
    @SerialName("tool_call_id") val toolCallId: String = "",
    /** Present only for a deletion: the exact path that would be removed.
     * A client should not offer a session-wide answer when these are set. */
    @SerialName("canonical_path") val canonicalPath: String? = null,
    @SerialName("target_type") val targetType: String? = null,
    @SerialName("content_sha256") val contentSha256: String? = null,
    @SerialName("one_time_only") val oneTimeOnly: Boolean = false,
)

/** `permission_denied` — the pending call was not allowed. `reason` is set
 * whenever no user denied it (timeout, disconnect, not askable). */
@Serializable
data class PermissionDeniedPayload(
    val tool: String = "",
    val reason: String? = null,
)

/** `text` — a conversational reply. */
@Serializable
data class TextPayload(
    val content: String = "",
)

/**
 * `done` — the session ended, once per request, whatever the outcome.
 *
 * Only `completed` means the work finished. An absent or unknown [status]
 * reads as incomplete; use [resolvedStatus] rather than comparing the raw
 * string, which may be missing on an older proxy.
 */
@Serializable
data class DonePayload(
    /** The server's account of the run; may be empty for a text-shaped turn. */
    val summary: String = "",
    val status: String? = null,
    /** Why the run ended with that status, for example `repair_unfinished`. */
    val reason: String? = null,
    /** Exit gates that spent their bounces with their finding still true.
     * Present only when there are some. */
    val unresolved: String? = null,
    /** Files still unparseable at the end, comma-separated. */
    @SerialName("repair_open") val repairOpen: String? = null,
) {
    /** The status with the documented absent/unknown rule applied. */
    fun resolvedStatus(): DoneStatus = DoneStatus.from(status)
}

/** The `done.status` closed set, plus the documented default. */
enum class DoneStatus {
    COMPLETED,
    INCOMPLETE,
    STOPPED,
    TIMED_OUT,
    FAILED,
    ;

    /** Only `completed` is a finished task; anything else, including an
     * absent or unrecognized status, is incomplete (docs/reference/API.md). */
    fun isCompleted(): Boolean = this == COMPLETED

    companion object {
        fun from(raw: String?): DoneStatus =
            when (raw) {
                "completed" -> COMPLETED
                "stopped" -> STOPPED
                "timed_out" -> TIMED_OUT
                "failed" -> FAILED
                else -> INCOMPLETE
            }
    }
}

/** `error` — an LLM, parse or turn-cap error ended the stream. */
@Serializable
data class ErrorPayload(
    val error: String = "",
)
