package com.inferstep.atlas.ui

import com.inferstep.atlas.ide.AtlasCommand
import com.inferstep.atlas.ide.AtlasProjectService
import com.inferstep.atlas.settings.AtlasSettings
import com.intellij.openapi.ui.TestDialogManager
import com.intellij.openapi.ui.TestInputDialog
import com.intellij.openapi.util.Disposer
import com.intellij.openapi.util.io.FileUtil
import com.intellij.openapi.wm.RegisterToolWindowTask
import com.intellij.openapi.wm.ToolWindow
import com.intellij.openapi.wm.ToolWindowAnchor
import com.intellij.openapi.wm.ToolWindowManager
import com.intellij.testFramework.fixtures.BasePlatformTestCase
import com.intellij.testFramework.runInEdtAndGet
import com.intellij.testFramework.runInEdtAndWait
import com.intellij.ui.components.JBTextArea
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import java.io.File
import java.util.concurrent.TimeUnit

private const val MESSAGE_WENT =
    "The message went to the endpoint. The reply and the saved turn come here.\n"

/**
 * What the tab "Debug" shows for the saved turns and for the test chat. A shell
 * script in a temporary folder stands in for the `atlas` command.
 */
class AtlasDebugViewTest : BasePlatformTestCase() {
    private lateinit var folder: File
    private lateinit var command: AtlasCommand
    private lateinit var toolWindow: ToolWindow
    private lateinit var previousFolder: String
    private lateinit var previousUrl: String

    // The view changes the text on the UI thread, so a test must not hold that thread.
    override fun runInDispatchThread() = false

    override fun setUp() {
        super.setUp()
        folder = FileUtil.createTempDirectory("atlas-debug-view", null).canonicalFile
        command = AtlasCommand(home = folder) { "$folder:/usr/bin:/bin" }
        toolWindow =
            ToolWindowManager.getInstance(project).registerToolWindow(
                RegisterToolWindowTask("ATLAS", ToolWindowAnchor.RIGHT),
            )
        val settings = AtlasSettings.getInstance()
        previousFolder = settings.installationFolder
        previousUrl = settings.proxyUrl
        settings.installationFolder = folder.path
        settings.proxyUrl = "http://127.0.0.1:1234"
    }

    override fun tearDown() {
        try {
            val settings = AtlasSettings.getInstance()
            settings.installationFolder = previousFolder
            settings.proxyUrl = previousUrl
            TestDialogManager.setTestInputDialog(TestInputDialog.DEFAULT)
            FileUtil.delete(folder)
        } finally {
            super.tearDown()
        }
    }

    /** Writes the shell script [script] as the `atlas` command. It runs in [folder]. */
    private fun writeAtlas(script: String) {
        File(folder, "atlas").apply {
            writeText("#!/bin/sh\n$script\n")
            setExecutable(true)
        }
    }

    /** The text of the tab "Debug", or null when there is no such tab. */
    private fun shown(): String? =
        runInEdtAndGet {
            val tab = toolWindow.contentManager.findContent("Debug")
            (tab?.preferredFocusableComponent as JBTextArea?)?.text
        }

    private suspend fun waitUntil(condition: () -> Boolean) =
        withTimeout(10_000) {
            while (!condition()) {
                delay(20)
            }
        }

    fun testTheSavedTurnsAreTheOutputOfAtlasRecordWithNoChange() =
        runBlocking {
            writeAtlas($$"""echo "arguments: $*"; echo; echo "  stage  route  ok, 3 ms"""")

            AtlasDebugView(project, command).showSavedTurns()

            assertEquals("arguments: record\n\n  stage  route  ok, 3 ms\n", shown())
        }

    fun testAnUnknownFormatVersionIsOneLine() =
        runBlocking {
            writeAtlas("echo 'atlas record: the line is not in format version 1.' >&2; exit 1")

            AtlasDebugView(project, command).showSavedTurns()

            assertEquals("atlas record: the line is not in format version 1.\n", shown())
        }

    fun testEachUseAddsTextToTheSameSelectedReadOnlyTab() =
        runBlocking {
            writeAtlas("echo turns")
            val view = AtlasDebugView(project, command)

            view.showSavedTurns()
            view.showSavedTurns()

            assertEquals("turns\nturns\n", shown())
            val tab = toolWindow.contentManager.contents.single()
            assertSame(tab, toolWindow.contentManager.selectedContent)
            assertFalse((tab.preferredFocusableComponent as JBTextArea).isEditable)
        }

    fun testTheChatShowsItsLinesInOrderAndThenTheSavedTurn() =
        runBlocking {
            writeAtlas(
                $$"""
                if [ "$1" = record ]; then echo "saved turn for $*"; exit; fi
                echo "$*|$ATLAS_PROXY_URL|$(cat)" > started
                cat <<'JSON'
                {"reply": "There is one file.", "turn_id": "-t1", "messages": [
                  {"role": "user", "content": "List the files"},
                  {"role": "assistant", "content": null, "tool_calls": [
                    {"function": {"name": "list_directory", "arguments": "{}"}},
                    {"function": {"name": "read_file", "arguments": "{\"path\": \"a\"}"}}]},
                  {"role": "tool", "content": "[a]"},
                  {"role": "tool", "content": "text of a"},
                  {"role": "assistant", "content": "There is one file."}]}
                JSON
                """.trimIndent(),
            )

            AtlasDebugView(project, command).sendTestMessage("List the files")

            assertEquals(
                "chat --json|http://127.0.0.1:1234|List the files\n",
                File(folder, "started").readText(),
            )
            assertEquals(
                MESSAGE_WENT +
                    "Message: List the files\n" +
                    "Tool call: list_directory {}\n" +
                    "Tool call: read_file {\"path\": \"a\"}\n" +
                    "Tool result: [a]\n" +
                    "Tool result: text of a\n" +
                    "Reply: There is one file.\n" +
                    "saved turn for record --turn=-t1\n",
                shown(),
            )
        }

    fun testTheActionReturnsAtOnceAndTheViewSaysThatTheMessageWent() =
        runBlocking {
            writeAtlas(
                "while [ ! -e go ]; do sleep 0.05; done; echo 'atlas chat: stopped' >&2; exit 1",
            )
            TestDialogManager.setTestInputDialog { " hello " }
            val service = AtlasProjectService(project, command)
            try {
                // The command waits for the file "go". The test makes the file only after
                // this call returns, so a call that waits for the command never returns.
                runInEdtAndWait { service.sendTestMessage() }
                waitUntil { shown() == MESSAGE_WENT }
                File(folder, "go").createNewFile()

                waitUntil { shown() == MESSAGE_WENT + "atlas chat: stopped\n" }
            } finally {
                Disposer.dispose(service)
            }
        }

    fun testTheCloseOfTheProjectEndsTheCommandAndItsChildProcess() =
        runBlocking {
            writeAtlas($$"""sleep 60 & echo "$$ $!" > new; mv new processes; wait""")
            val service = AtlasProjectService(project, command)
            service.showSavedTurns()
            waitUntil { File(folder, "processes").exists() }

            Disposer.dispose(service)

            for (process in File(folder, "processes").readText().trim().split(" ")) {
                // This call fails when the process is still there after 10 s.
                ProcessHandle.of(process.toLong()).ifPresent {
                    it.onExit().get(10, TimeUnit.SECONDS)
                }
            }
        }

    fun testAnEmptyOrCancelledInputStartsNothing() {
        writeAtlas("touch started")
        val service = AtlasProjectService(project, command)
        try {
            for (typed in listOf(null, "", "  ")) {
                TestDialogManager.setTestInputDialog { typed }

                runInEdtAndWait { service.sendTestMessage() }

                assertNull("the input was: $typed", shown())
                assertFalse("the input was: $typed", File(folder, "started").exists())
            }
        } finally {
            Disposer.dispose(service)
        }
    }

    fun testAToolLineIsCutTo200CharactersAndTheReplyIsWhole() =
        runBlocking {
            val long = "😀".repeat(300)
            writeAtlas(
                """
                cat <<'JSON'
                {"reply": "$long", "turn_id": null, "messages": [
                  {"role": "assistant", "tool_calls": [
                    {"function": {"name": "f", "arguments": "$long"}}]},
                  {"role": "tool", "content": "$long"}]}
                JSON
                """.trimIndent(),
            )

            AtlasDebugView(project, command).sendTestMessage("hello")

            // "Tool call: f " and "Tool result: " have 13 characters each, and the
            // last character is the mark of the cut.
            val cut = "😀".repeat(186) + "…"
            assertEquals(
                MESSAGE_WENT +
                    "Message: hello\n" +
                    "Tool call: f $cut\n" +
                    "Tool result: $cut\n" +
                    "Reply: $long\n" +
                    "The endpoint gave no turn ID, so the saved turn cannot be shown.\n",
                shown(),
            )
        }

    fun testTheViewLooksForTheSavedTurnAgainUntilTheEndpointHasSavedIt() =
        runBlocking {
            writeAtlas(
                $$"""
                if [ "$1" = chat ]; then
                  echo '{"reply": "Hi", "turn_id": "t1", "messages": []}'; exit
                fi
                if [ -e tried ]; then echo "the saved turn"; exit; fi
                touch tried; echo "There is no saved turn." >&2; exit 1
                """.trimIndent(),
            )

            AtlasDebugView(project, command).sendTestMessage("hello")

            assertEquals(
                MESSAGE_WENT + "Message: hello\nReply: Hi\nthe saved turn\n",
                shown(),
            )
        }

    fun testTheViewSaysThatTheTurnIsNotSavedWhenTheWaitEnds() =
        runBlocking {
            writeAtlas(
                $$"""
                if [ "$1" = chat ]; then
                  echo '{"reply": "Hi", "turn_id": "t1", "messages": []}'; exit
                fi
                echo "There is no saved turn." >&2; exit 1
                """.trimIndent(),
            )

            AtlasDebugView(project, command, savedTurnWaitSeconds = 1).sendTestMessage("hello")

            assertEquals(
                MESSAGE_WENT + "Message: hello\nReply: Hi\n" +
                    "Turn t1 is not saved after 1 s. There is no saved turn.\n",
                shown(),
            )
        }

    fun testAnOutputThatIsNotTheJsonOfAtlasChatGivesOneLine() =
        runBlocking {
            val outputs =
                listOf(
                    "not JSON",
                    "null",
                    "[]",
                    """{"reply": "Hi"}""",
                    """{"reply": null, "messages": []}""",
                )
            for (output in outputs) {
                writeAtlas("echo '$output'")
                val before = shown().orEmpty()

                AtlasDebugView(project, command).sendTestMessage("hello")

                assertEquals(
                    before + MESSAGE_WENT +
                        "The output of atlas chat is not the JSON of atlas chat --json.\n",
                    shown(),
                )
            }
        }
}
