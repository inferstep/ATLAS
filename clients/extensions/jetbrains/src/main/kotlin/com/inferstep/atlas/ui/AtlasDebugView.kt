// The debug view: the saved turns of the endpoint, and a test chat of one
// message. Each one runs the installed `atlas` command and shows its result in
// the tab "Debug" of the tool window. The view has no reader of the saved format.
package com.inferstep.atlas.ui

import com.inferstep.atlas.ide.ATLAS_TOOL_WINDOW_ID
import com.inferstep.atlas.ide.AtlasCommand
import com.inferstep.atlas.ide.AtlasResult
import com.inferstep.atlas.protocol.AtlasJson
import com.inferstep.atlas.settings.AtlasSettings
import com.intellij.openapi.application.EDT
import com.intellij.openapi.project.Project
import com.intellij.openapi.wm.ToolWindowManager
import com.intellij.ui.components.JBScrollPane
import com.intellij.ui.components.JBTextArea
import com.intellij.ui.content.Content
import com.intellij.ui.content.ContentFactory
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import java.awt.Font
import kotlin.time.Duration.Companion.milliseconds
import kotlin.time.Duration.Companion.seconds
import kotlin.time.TimeSource

private const val DEBUG_TAB = "Debug"
private const val RECORD_LIMIT_SECONDS = 10
private const val CHAT_LIMIT_SECONDS = 600

/** The endpoint saves the turn after it sends the reply, so the view looks for the turn again. */
private const val SAVED_TURN_WAIT_SECONDS = 10
private val SAVED_TURN_RETRY = 500.milliseconds

/** The number of characters of a tool call or a tool result line. */
private const val TOOL_LINE_LIMIT = 200

/** The part of the output of `atlas chat --json` that the view shows. */
@Serializable
private data class ChatOutput(
    val reply: String,
    @SerialName("turn_id") val turnId: String? = null,
    val messages: List<ChatMessage>,
)

@Serializable
private data class ChatMessage(
    val role: String,
    val content: String? = null,
    @SerialName("tool_calls") val toolCalls: List<ToolCall>? = null,
)

@Serializable
private data class ToolCall(
    val function: ToolFunction,
)

@Serializable
private data class ToolFunction(
    val name: String,
    val arguments: String,
)

/** The debug view of one project. A test makes the wait for the saved turn shorter. */
class AtlasDebugView(
    private val project: Project,
    private val command: AtlasCommand,
    private val savedTurnWaitSeconds: Int = SAVED_TURN_WAIT_SECONDS,
) {
    private val settings = AtlasSettings.getInstance()

    /** ATLAS: Show Saved Turns. */
    suspend fun showSavedTurns() {
        val view = openTab() ?: return
        val result =
            command.run(listOf("record"), settings.installationFolder, RECORD_LIMIT_SECONDS)
        when (result) {
            is AtlasResult.Output -> view.show(result.text)
            is AtlasResult.Problem -> view.show("${result.text}\n")
        }
    }

    /** ATLAS: Send Test Message. */
    suspend fun sendTestMessage(message: String) {
        val view = openTab() ?: return
        view.show("The message went to the endpoint. The reply and the saved turn come here.\n")
        val result =
            command.run(
                listOf("chat", "--json"),
                settings.installationFolder,
                CHAT_LIMIT_SECONDS,
                input = message,
                environment = mapOf("ATLAS_PROXY_URL" to settings.resolvedProxyUrl()),
            )
        when (result) {
            is AtlasResult.Output -> showChat(view, message, result.text)
            is AtlasResult.Problem -> view.show("${result.text}\n")
        }
    }

    private suspend fun showChat(
        view: JBTextArea,
        message: String,
        output: String,
    ) {
        val chat =
            try {
                AtlasJson.decodeFromString<ChatOutput>(output)
            } catch (_: SerializationException) {
                view.show("The output of atlas chat is not the JSON of atlas chat --json.\n")
                return
            }
        view.show(chatText(message, chat))
        if (chat.turnId.isNullOrEmpty()) {
            view.show("The endpoint gave no turn ID, so the saved turn cannot be shown.\n")
            return
        }
        view.show(savedTurnText(chat.turnId))
    }

    /** Runs `atlas record` for the turn until it finds the turn or the wait ends. */
    private suspend fun savedTurnText(turnId: String): String {
        val lastTry =
            TimeSource.Monotonic.markNow() + savedTurnWaitSeconds.seconds - SAVED_TURN_RETRY
        while (true) {
            // The form with "=" keeps a turn ID that starts with "-" from being read as an option.
            val arguments = listOf("record", "--turn=$turnId")
            val result = command.run(arguments, settings.installationFolder, RECORD_LIMIT_SECONDS)
            when (result) {
                is AtlasResult.Output -> {
                    return result.text
                }

                is AtlasResult.Problem -> {
                    if (lastTry.hasPassedNow()) {
                        return "Turn $turnId is not saved after $savedTurnWaitSeconds s. " +
                            "${result.text}\n"
                    }
                }
            }
            delay(SAVED_TURN_RETRY)
        }
    }

    /** Shows the tool window with the debug tab selected. The first use makes the tab. */
    private suspend fun openTab(): JBTextArea? =
        withContext(Dispatchers.EDT) {
            val toolWindow =
                ToolWindowManager.getInstance(project).getToolWindow(ATLAS_TOOL_WINDOW_ID)
                    ?: return@withContext null
            val tabs = toolWindow.contentManager
            val tab = tabs.findContent(DEBUG_TAB) ?: newTab().also { tabs.addContent(it) }
            tabs.setSelectedContent(tab)
            toolWindow.show()
            tab.preferredFocusableComponent as JBTextArea
        }
}

private fun newTab(): Content {
    val text =
        JBTextArea().apply {
            isEditable = false
            lineWrap = true
            font = Font(Font.MONOSPACED, Font.PLAIN, font.size)
        }
    return ContentFactory.getInstance().createContent(JBScrollPane(text), DEBUG_TAB, false).apply {
        preferredFocusableComponent = text
    }
}

private suspend fun JBTextArea.show(text: String) = withContext(Dispatchers.EDT) { append(text) }

/** The lines of the chat in its order. */
private fun chatText(
    message: String,
    chat: ChatOutput,
): String =
    buildString {
        appendLine("Message: $message")
        for (sent in chat.messages) {
            for (call in sent.toolCalls.orEmpty()) {
                appendLine(toolLine("Tool call: ${call.function.name} ${call.function.arguments}"))
            }
            if (sent.role == "tool") {
                appendLine(toolLine("Tool result: ${sent.content}"))
            }
        }
        appendLine("Reply: ${chat.reply}")
    }

/** Cuts a long line between characters, never inside one. */
private fun toolLine(text: String): String =
    if (text.codePointCount(0, text.length) <= TOOL_LINE_LIMIT) {
        text
    } else {
        text.substring(0, text.offsetByCodePoints(0, TOOL_LINE_LIMIT - 1)) + "…"
    }
