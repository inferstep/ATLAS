// Runs the installed `atlas` command. The command does all the work with the
// endpoint, its key and its saved turns; this file only starts it and gives its
// output, or the text for the user when it fails.
package com.inferstep.atlas.ide

import com.intellij.execution.ExecutionException
import com.intellij.execution.configurations.GeneralCommandLine
import com.intellij.execution.configurations.PathEnvironmentVariableUtil
import com.intellij.execution.process.CapturingProcessHandler
import com.intellij.execution.process.ProcessOutput
import com.intellij.util.EnvironmentUtil
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.DelicateCoroutinesApi
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.io.IOException

private const val FOLDER_SETTING = "Installation folder (Settings > Tools > ATLAS)"

/** The standard output, or the problem as text for the user. */
sealed interface AtlasResult {
    data class Output(
        val text: String,
    ) : AtlasResult

    data class Problem(
        val text: String,
    ) : AtlasResult
}

/** Finds and starts `atlas`. A test gives its own home folder and PATH. */
class AtlasCommand(
    private val home: File = File(System.getProperty("user.home")),
    private val searchPath: () -> String? = { EnvironmentUtil.getValue("PATH") },
) {
    /**
     * Run `atlas` with [arguments]; the first one names the command in the
     * problem texts. [installationFolder] is the setting of that name. When it
     * is empty, the command runs in the home folder, never in the project.
     */
    suspend fun run(
        arguments: List<String>,
        installationFolder: String,
        timeLimitSeconds: Int,
        input: String = "",
        environment: Map<String, String> = emptyMap(),
    ): AtlasResult =
        withContext(Dispatchers.IO) {
            val folder = if (installationFolder.isEmpty()) home else File(installationFolder)
            // The IDE would read a relative path from its own working folder.
            if (!folder.isAbsolute || !folder.isDirectory) {
                return@withContext AtlasResult.Problem(
                    "There is no folder $folder. Correct the setting $FOLDER_SETTING.",
                )
            }
            val atlas =
                findAtlas() ?: return@withContext AtlasResult.Problem(
                    "The atlas command is not on PATH and not in ~/.local/bin. " +
                        "Install the ATLAS command, then try again.",
                )
            val commandLine =
                GeneralCommandLine(listOf(atlas.path) + arguments)
                    .withWorkingDirectory(folder.toPath())
                    .withEnvironment(environment)
                    .withCharset(Charsets.UTF_8)
            val name = "atlas ${arguments.first()}"
            val output =
                try {
                    capture(CapturingProcessHandler(commandLine), input, timeLimitSeconds)
                } catch (error: ExecutionException) {
                    return@withContext AtlasResult.Problem("Cannot run $name: ${error.message}")
                }
            when {
                output.isTimeout -> {
                    AtlasResult.Problem("$name gave no answer in $timeLimitSeconds s.")
                }

                output.exitCode == 0 -> {
                    AtlasResult.Output(output.stdout)
                }

                else -> {
                    AtlasResult.Problem(failureText(name, output, installationFolder))
                }
            }
        }

    /** The search skips a PATH entry that is not absolute, so it never looks in the project. */
    private fun findAtlas(): File? {
        val folders = listOfNotNull(searchPath(), File(home, ".local/bin").path)
        return PathEnvironmentVariableUtil.findInPath(
            "atlas",
            folders.joinToString(File.pathSeparator),
            null,
        )
    }
}

/** Runs the process to its end. The time limit or a cancelled coroutine ends it earlier. */
@OptIn(DelicateCoroutinesApi::class)
private suspend fun capture(
    handler: CapturingProcessHandler,
    input: String,
    timeLimitSeconds: Int,
): ProcessOutput =
    coroutineScope {
        // The write blocks while the command does not read, so it must not hold the time limit.
        launch(Dispatchers.IO) {
            try {
                handler.processInput.use { it.write(input.toByteArray()) }
            } catch (_: IOException) {
                // The command ended before it read its input. Its exit status tells the result.
            }
        }
        // ATOMIC: destroyProcess has an effect only after runProcess starts, so a
        // cancelled coroutine must also start it.
        val output =
            async(Dispatchers.IO, CoroutineStart.ATOMIC) {
                handler.runProcess(timeLimitSeconds * 1000)
            }
        try {
            output.await()
        } finally {
            handler.destroyProcess()
        }
    }

private fun failureText(
    name: String,
    output: ProcessOutput,
    installationFolder: String,
): String {
    val lastLine =
        output.stderr
            .trim()
            .lines()
            .last()
    val problem = lastLine.ifEmpty { "$name exited with status ${output.exitCode}." }
    if (installationFolder.isNotEmpty()) {
        return problem
    }
    return "$problem\nThe setting $FOLDER_SETTING is empty, so atlas ran in your home folder. " +
        "Set it to the folder where ATLAS is installed."
}
