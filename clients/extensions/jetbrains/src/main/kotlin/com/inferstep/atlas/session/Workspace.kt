// The client's half of the workspace: reading and stat-ing the files the proxy
// edits, so a diff can be computed.
//
// Free of com.intellij (and of Compose) on purpose: the panel supplies the
// refresh callback that tells the IDE's VFS a file changed, and everything else
// — path containment, reads, stats — runs under plain JUnit. A port of the
// parts of clients/extensions/vscode/src/workspace/ that v1 needs.
package com.inferstep.atlas.session

import java.io.File

/** Result of stat-ing a workspace-relative path. */
data class PathStat(
    val exists: Boolean,
    /** Milliseconds since the epoch, or null when the platform cannot say. */
    val mtimeMs: Long? = null,
)

/**
 * The local view of the workspace the proxy edits.
 *
 * [root] is null when there is no folder open (a chat-only session); every
 * read then degrades to "not readable here", which is the honest answer, and
 * the callers treat it as such (no diff, inconclusive mismatch verdicts).
 */
interface Workspace {
    val root: String?

    /** The file's text, or null when it is absent, unreadable, not UTF-8 text,
     * or resolves outside [root]. */
    fun readText(relativePath: String): String?

    /** Stat a workspace-relative path. Never throws. */
    fun stat(relativePath: String): PathStat

    /** The proxy changed this path. The IDE updates its VFS from disk on its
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

    override fun stat(relativePath: String): PathStat {
        val file = resolve(relativePath) ?: return PathStat(false)
        if (!file.exists()) {
            return PathStat(false)
        }
        return PathStat(true, file.lastModified())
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
