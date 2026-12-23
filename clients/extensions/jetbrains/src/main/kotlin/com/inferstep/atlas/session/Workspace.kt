// The local view of the workspace: reading the files that the harness program
// changes, so a diff can be shown.
//
// Free of com.intellij and of Compose: the panel supplies the callback that
// tells the IDE that a file changed, and everything else runs under plain JUnit.
package com.inferstep.atlas.session

import java.io.File

/**
 * The local view of the workspace that the harness program changes.
 *
 * [root] is null when there is no folder open (a chat-only session); every
 * read then degrades to "not readable here", which is the honest answer, and
 * the callers show no diff.
 */
interface Workspace {
    val root: String?

    /** The file's text, or null when it is absent, unreadable, not UTF-8 text,
     * or resolves outside [root]. */
    fun readText(relativePath: String): String?

    /** The harness program changed this path. The IDE updates its VFS from disk on its
     * own, but a tool window can be the only thing looking at a new file, so
     * the UI refreshes it here rather than waiting. */
    fun changed(relativePath: String) {}
}

/**
 * [Workspace] over a local directory.
 *
 * [onChanged] is where the IDE refresh lives; the session layer only says which
 * path changed. Paths that resolve outside [root] are refused before any
 * filesystem call, because the target comes from model-controlled tool args.
 */
class LocalWorkspace(
    override val root: String?,
    private val onChanged: (String) -> Unit = {},
) : Workspace {
    override fun readText(relativePath: String): String? {
        val file = resolve(relativePath) ?: return null
        return try {
            file.readText()
        } catch (_: Exception) {
            // Absent, a directory, binary, or unreadable: the callers' contract
            // is "can't show this", never an exception out of a diff.
            null
        }
    }

    override fun changed(relativePath: String) {
        onChanged(relativePath)
    }

    /** Resolve inside [root], refusing an absolute path or a `..` escape. */
    private fun resolve(relativePath: String): File? {
        val base = root?.takeIf { it.isNotEmpty() } ?: return null
        if (relativePath.isEmpty() || File(relativePath).isAbsolute) {
            return null
        }
        val dir = File(base).absoluteFile
        val target = File(dir, relativePath).normalize()
        if (target != dir && !target.path.startsWith(dir.path + File.separator)) {
            return null
        }
        return target
    }
}
