// The result of a file change, computed from the old text of the file and the arguments
// of the call. When the permission prompt opens, the old text comes from the local file,
// because the user sees the diff before the answer. After the call, it comes from the
// result of the harness program.
//
//   - write_file: exact.
//   - edit_file: exact when old_str occurs once, or with replace_all. Else the diff
//     shows old_str against new_str, or the first of many matches, with a note.
//
// Free of com.intellij and of Compose, so it runs under plain JUnit.
package com.inferstep.atlas.session

import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull

/** The tools that change a file. */
private val FILE_CHANGE_TOOLS = setOf("write_file", "edit_file", "delete_file")

/** How a prediction's two sides are read. */
enum class EditPredictionKind {
    /** `left`/`right` are whole-file states. */
    FILE,

    /** `left`/`right` are just old_str/new_str — an edit_file whose old_str is
     * absent from the file, so there is no post-state to predict. */
    SNIPPET,
}

/** What a file-writing call is predicted to do, as a diff. */
data class EditPrediction(
    /** Target path exactly as the model sent it (relative to the workspace). */
    val path: String,
    val kind: EditPredictionKind,
    val left: String,
    val right: String,
    /** True when the prediction is a best guess and not the exact result. */
    val approximate: Boolean,
    val note: String? = null,
)

/** What the IDE's diff tab is called for a predicted change. */
fun EditPrediction.diffTitle(tool: String): String {
    val qualifier =
        when {
            kind == EditPredictionKind.SNIPPET -> "snippet"
            approximate -> "proposed · approximate"
            else -> "proposed"
        }
    return "ATLAS: $tool $path ($qualifier)"
}

/** Path of the file that a tool call changes, or null for other tools / malformed
 * args. Used to read the local file and to refresh it in the IDE. */
fun changedFilePath(
    tool: String,
    args: JsonElement?,
): String? {
    if (tool !in FILE_CHANGE_TOOLS) {
        return null
    }
    return stringField(args, "path")
}

/** Predict the post-edit file state. `current` is the old text of the file, or
 * null when the file does not exist in this workspace. Returns null for
 * non-edit tools or args missing required fields. */
fun predictEdit(
    tool: String,
    args: JsonElement?,
    current: String?,
): EditPrediction? {
    val path = changedFilePath(tool, args) ?: return null
    return when (tool) {
        "write_file" -> {
            val content = stringField(args, "content") ?: return null
            EditPrediction(
                path = path,
                kind = EditPredictionKind.FILE,
                left = current.orEmpty(),
                right = content,
                approximate = false,
                note = if (current == null) "new file" else null,
            )
        }

        "edit_file" -> {
            val oldStr = stringField(args, "old_str") ?: return null
            val newStr = stringField(args, "new_str") ?: return null
            predictEditFile(
                path,
                current,
                oldStr,
                newStr,
                replaceAll = boolField(args, "replace_all"),
            )
        }

        else -> {
            null
        }
    }
}

private fun predictEditFile(
    path: String,
    current: String?,
    oldStr: String,
    newStr: String,
    replaceAll: Boolean,
): EditPrediction {
    if (current == null) {
        return EditPrediction(
            path = path,
            kind = EditPredictionKind.SNIPPET,
            left = oldStr,
            right = newStr,
            approximate = true,
            note = "target file not found in this workspace — showing old_str vs new_str",
        )
    }
    val index = current.indexOf(oldStr)
    if (oldStr.isEmpty() || index == -1) {
        return EditPrediction(
            path = path,
            kind = EditPredictionKind.SNIPPET,
            left = oldStr,
            right = newStr,
            approximate = true,
            note =
                "old_str not found in the file — showing old_str vs new_str " +
                    "(ATLAS will reject this edit)",
        )
    }
    // split/join instead of a regex replacement: new_str is spliced literally
    // ($& and friends have no meaning here).
    if (replaceAll) {
        return EditPrediction(
            path = path,
            kind = EditPredictionKind.FILE,
            left = current,
            right = current.split(oldStr).joinToString(newStr),
            approximate = false,
        )
    }
    // Without replace_all the harness program needs exactly one match and rejects
    // the call otherwise, so a diff of the first match is never exact.
    val count = current.split(oldStr).size - 1
    val firstOccurrence =
        current.substring(0, index) + newStr + current.substring(index + oldStr.length)
    if (count > 1) {
        return EditPrediction(
            path = path,
            kind = EditPredictionKind.FILE,
            left = current,
            right = firstOccurrence,
            approximate = true,
            note =
                "old_str matches $count locations — ATLAS needs a unique match and will " +
                    "reject this edit (showing the first occurrence)",
        )
    }
    return EditPrediction(
        path,
        EditPredictionKind.FILE,
        current,
        firstOccurrence,
        approximate = false,
    )
}

/** Text field of a JSON object, or null when it is absent or not a text. */
internal fun stringField(
    args: JsonElement?,
    key: String,
): String? {
    val value = (args as? JsonObject)?.get(key) as? JsonPrimitive ?: return null
    return if (value.isString) value.content else null
}

/** Boolean field, rejecting a JSON string: `{"replace_all":"true"}` is not a
 * boolean the model set. */
private fun boolField(
    args: JsonElement?,
    key: String,
): Boolean {
    val value = (args as? JsonObject)?.get(key) as? JsonPrimitive ?: return false
    if (value.isString) {
        return false
    }
    return value.booleanOrNull == true
}
