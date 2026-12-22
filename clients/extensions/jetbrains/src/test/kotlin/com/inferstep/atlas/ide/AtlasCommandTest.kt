package com.inferstep.atlas.ide

import kotlinx.coroutines.runBlocking
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.io.File
import java.util.concurrent.TimeUnit

/**
 * How the plugin starts the `atlas` command, and the text for each way it can
 * fail. A shell script in a temporary folder stands in for the command.
 */
class AtlasCommandTest {
    @TempDir
    lateinit var temporaryFolder: File

    private lateinit var root: File
    private lateinit var home: File
    private lateinit var pathFolder: File
    private lateinit var userFolder: File
    private lateinit var command: AtlasCommand

    @BeforeEach
    fun makeTheFolders() {
        root = temporaryFolder.canonicalFile
        home = File(root, "home")
        pathFolder = File(root, "bin").apply { mkdirs() }
        userFolder = File(home, ".local/bin").apply { mkdirs() }
        command = AtlasCommand(home) { "$pathFolder:/usr/bin:/bin" }
    }

    /** Writes the shell script [script] as the `atlas` command of [folder]. */
    private fun writeAtlas(
        folder: File,
        script: String,
    ) {
        File(folder, "atlas").apply {
            writeText("#!/bin/sh\n$script\n")
            setExecutable(true)
        }
    }

    @Test
    fun `the command comes from PATH`() =
        runBlocking {
            writeAtlas(pathFolder, "echo from PATH")

            val result = command.run(listOf("record"), root.path, timeLimitSeconds = 10)

            assertEquals(AtlasResult.Output("from PATH\n"), result)
        }

    @Test
    fun `the command comes from the home folder when PATH has no atlas`() =
        runBlocking {
            writeAtlas(userFolder, "echo from the home folder")

            val result = command.run(listOf("record"), root.path, timeLimitSeconds = 10)

            assertEquals(AtlasResult.Output("from the home folder\n"), result)
        }

    @Test
    fun `the command comes from PATH when both have atlas`() =
        runBlocking {
            writeAtlas(pathFolder, "echo from PATH")
            writeAtlas(userFolder, "echo from the home folder")

            val result = command.run(listOf("record"), root.path, timeLimitSeconds = 10)

            assertEquals(AtlasResult.Output("from PATH\n"), result)
        }

    @Test
    fun `the command runs in the installation folder`() =
        runBlocking {
            writeAtlas(pathFolder, "pwd")

            val result = command.run(listOf("record"), root.path, timeLimitSeconds = 10)

            assertEquals(AtlasResult.Output("$root\n"), result)
        }

    @Test
    fun `the command runs in the home folder when the setting is empty`() =
        runBlocking {
            writeAtlas(pathFolder, "pwd")

            val result = command.run(listOf("record"), "", timeLimitSeconds = 10)

            assertEquals(AtlasResult.Output("$home\n"), result)
        }

    @Test
    fun `the command gets the arguments with no shell, the input and the added variable`() =
        runBlocking {
            writeAtlas(pathFolder, $$"""echo "$1|$2|$ATLAS_PROXY_URL"; cat""")

            val result =
                command.run(
                    listOf("chat", "$(echo expanded); *"),
                    root.path,
                    timeLimitSeconds = 10,
                    input = "Grüße 😀",
                    environment = mapOf("ATLAS_PROXY_URL" to "http://127.0.0.1:1234"),
                )

            assertEquals(
                AtlasResult.Output("chat|$(echo expanded); *|http://127.0.0.1:1234\nGrüße 😀"),
                result,
            )
        }

    @Test
    fun `an output of more than 1 MiB is whole`() =
        runBlocking {
            writeAtlas(pathFolder, """head -c 3000000 /dev/zero | tr '\0' x""")

            val result = command.run(listOf("record"), root.path, timeLimitSeconds = 10)

            assertEquals(AtlasResult.Output("x".repeat(3_000_000)), result)
        }

    @Test
    fun `a command that exits before it reads a large input gives its own result`() =
        runBlocking {
            writeAtlas(pathFolder, "echo done")

            val result =
                command.run(
                    listOf("chat"),
                    root.path,
                    timeLimitSeconds = 10,
                    input = "x".repeat(5_000_000),
                )

            assertEquals(AtlasResult.Output("done\n"), result)
        }

    @Test
    fun `the time limit ends a command that does not read its input, and its child process`() =
        runBlocking {
            writeAtlas(pathFolder, $$"""sleep 60 & echo $! > child; wait; echo too late""")

            val result =
                command.run(
                    listOf("chat"),
                    root.path,
                    timeLimitSeconds = 1,
                    input = "x".repeat(5_000_000),
                )

            assertEquals(AtlasResult.Problem("atlas chat gave no answer in 1 s."), result)
            val child = File(root, "child").readText().trim().toLong()
            // This call fails when the child process is still there after 10 s.
            ProcessHandle.of(child).ifPresent { it.onExit().get(10, TimeUnit.SECONDS) }
        }

    @Test
    fun `a problem is the last line of standard error that is not empty`() =
        runBlocking {
            writeAtlas(
                pathFolder,
                "echo output; echo first >&2; echo 'atlas record: the cause' >&2; echo >&2; exit 1",
            )

            val result = command.run(listOf("record"), root.path, timeLimitSeconds = 10)

            assertEquals(AtlasResult.Problem("atlas record: the cause"), result)
        }

    @Test
    fun `a problem gives the status when standard error is empty`() =
        runBlocking {
            writeAtlas(pathFolder, "exit 3")

            val result = command.run(listOf("record"), root.path, timeLimitSeconds = 10)

            assertEquals(AtlasResult.Problem("atlas record exited with status 3."), result)
        }

    @Test
    fun `a problem has one more line that names the setting when the setting is empty`() =
        runBlocking {
            writeAtlas(pathFolder, "echo 'atlas record: the cause' >&2; exit 1")

            val result = command.run(listOf("record"), "", timeLimitSeconds = 10)

            assertEquals(
                AtlasResult.Problem(
                    "atlas record: the cause\n" +
                        "The setting Installation folder (Settings > Tools > ATLAS) is empty, " +
                        "so atlas ran in your home folder. " +
                        "Set it to the folder where ATLAS is installed.",
                ),
                result,
            )
        }

    @Test
    fun `a problem tells the user to install the command that is not found`() =
        runBlocking {
            val result = command.run(listOf("record"), root.path, timeLimitSeconds = 10)

            assertEquals(
                AtlasResult.Problem(
                    "The atlas command is not on PATH and not in ~/.local/bin. " +
                        "Install the ATLAS command, then try again.",
                ),
                result,
            )
        }

    @Test
    fun `a problem names the setting and the folder that does not exist`() =
        runBlocking {
            writeAtlas(pathFolder, "echo not reached")

            val result = command.run(listOf("record"), "$root/gone", timeLimitSeconds = 10)

            assertEquals(
                AtlasResult.Problem(
                    "There is no folder $root/gone. Correct the setting " +
                        "Installation folder (Settings > Tools > ATLAS).",
                ),
                result,
            )
        }

    @Test
    fun `a problem gives the reason when the system cannot start the command`() =
        runBlocking {
            writeAtlas(pathFolder, "echo not reached")

            val result = command.run(listOf("record", "a\u0000b"), root.path, timeLimitSeconds = 10)

            val problem = (result as AtlasResult.Problem).text
            assertTrue(problem.startsWith("Cannot run atlas record: "), problem)
        }
}
