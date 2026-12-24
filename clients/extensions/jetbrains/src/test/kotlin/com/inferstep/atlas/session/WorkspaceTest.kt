// The local workspace: what a read returns, and that a path from tool args cannot
// escape the root.
package com.inferstep.atlas.session

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.Arguments
import org.junit.jupiter.params.provider.MethodSource
import org.junit.jupiter.params.provider.NullAndEmptySource
import java.io.File

class WorkspaceTest {
    @TempDir
    lateinit var dir: File

    /** The folder the window has open: a subfolder of the test's own temp
     * folder, so a file "outside" it is still one this test made and deletes
     * with the folder, never one beside the runner's temporary root. */
    private lateinit var root: File

    @BeforeEach
    fun makeRoot() {
        root = File(dir, "root").apply { mkdirs() }
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("reads")
    fun `reads a file under the root, and nothing for an absent one`(
        name: String,
        path: String,
        want: String?,
    ) {
        File(root, "a.py").writeText("x = 1\n")
        File(root, "src").apply { mkdirs() }
        File(root, "src/a.py").writeText("nested")
        val workspace = LocalWorkspace(root.absolutePath)

        assertEquals(want, workspace.readText(path), name)
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("refusals")
    fun `refuses a path that leaves the root`(
        name: String,
        path: String,
    ) {
        // What each path would reach if it were let through: the root's own
        // a.py for the absolute path read as relative, and a file beside the root.
        File(root, "a.py").writeText("inside")
        File(dir, "outside.py").writeText("outside")
        val workspace = LocalWorkspace(root.absolutePath)

        assertNull(workspace.readText(path), name)
    }

    @ParameterizedTest(name = "root {0}")
    @NullAndEmptySource
    fun `reads nothing when no folder is open`(noRoot: String?) {
        val workspace = LocalWorkspace(noRoot)

        assertNull(workspace.readText("a.py"))
    }

    @Test
    fun `the refresh callback names the path the program changed`() {
        val changed = mutableListOf<String>()
        val workspace = LocalWorkspace(root.absolutePath, onChanged = { changed += it })

        workspace.changed("src/new.py")

        assertEquals(listOf("src/new.py"), changed)
    }

    companion object {
        @JvmStatic
        fun reads(): List<Arguments> =
            listOf(
                Arguments.of("a file at the root", "a.py", "x = 1\n"),
                Arguments.of("a file in a subdirectory", "src/a.py", "nested"),
                Arguments.of("an absent file reads as nothing", "missing.py", null),
            )

        @JvmStatic
        fun refusals(): List<Arguments> =
            listOf(
                Arguments.of("an absolute path, even when the root has a file there", "/a.py"),
                Arguments.of("a path that climbs out of the root", "../outside.py"),
            )
    }
}
