// The ATLAS chat panel: a renderer of ChatUiState and nothing else.
//
// Everything the panel shows is decided in session/ChatSession, which is free
// of Compose and of com.intellij, so the conversation semantics are tested
// under plain JUnit and this file only has to lay them out. The session itself
// belongs to AtlasProjectService, so closing the tool window does not forget a
// conversation and an action can cancel or reset the same turn the panel shows.
//
// Drawn with Compose foundation plus Jewel's Text and Markdown renderer. There
// is no Material dependency: the IDE provides Jewel, and the tool window is
// expected to look like the IDE's own panels.
package com.inferstep.atlas.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.unit.dp
import com.inferstep.atlas.ide.AtlasProjectService
import com.inferstep.atlas.protocol.PermissionMode
import com.inferstep.atlas.session.ChatSession
import com.inferstep.atlas.session.ChatUiState
import com.inferstep.atlas.session.EditPrediction
import com.inferstep.atlas.session.PendingPermission
import com.inferstep.atlas.session.PermissionChoice
import com.inferstep.atlas.session.TranscriptEntry
import com.inferstep.atlas.session.diffTitle
import com.inferstep.atlas.session.isOneTimeOnly
import com.intellij.openapi.project.Project
import org.jetbrains.jewel.intui.markdown.bridge.ProvideMarkdownStyling
import org.jetbrains.jewel.markdown.Markdown
import org.jetbrains.jewel.ui.component.Text
import javax.swing.UIManager

private val ERROR_COLOR = Color(0xFFCC3333)

/**
 * The chat panel for one project.
 *
 * The connection and the session belong to
 * [AtlasProjectService]; this composable reads them and draws them.
 */
@Composable
fun atlasChatPanel(service: AtlasProjectService) {
    val session = service.session
    val state by session.state.collectAsState()
    val connection by service.connection.collectAsState()

    Column(
        modifier =
            Modifier
                .fillMaxSize()
                .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        header(connection.url, service)
        modeControls(state, service)
        if (state.running) {
            Text("Working…")
        }
        transcript(state, service.project, Modifier.fillMaxWidth().weight(1f))
        pendingPrompts(state, session, service.project)
        composer(state, service)
    }
}

@Composable
private fun header(
    url: String,
    service: AtlasProjectService,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("ATLAS — $url", modifier = Modifier.weight(1f))
        actionText("Settings") { service.openSettings() }
        actionText("New chat") { service.newConversation() }
    }
}

/** The permission mode, which the user picks for the next task. */
@Composable
private fun modeControls(
    state: ChatUiState,
    service: AtlasProjectService,
) {
    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Permissions:")
        PermissionMode.entries.forEach { mode ->
            choiceChip(mode.wireName(), state.permissionMode == mode) {
                service.setPermissionMode(mode)
            }
        }
    }
}

@Composable
private fun choiceChip(
    label: String,
    selected: Boolean,
    onClick: () -> Unit,
) {
    val text = if (selected) "[$label]" else label
    Text(text, modifier = Modifier.clickable(onClick = onClick))
}

@Composable
internal fun transcript(
    state: ChatUiState,
    project: Project,
    modifier: Modifier = Modifier,
) {
    // SwingBridgeTheme gives no Markdown styling, and Markdown() throws without it.
    ProvideMarkdownStyling(project) {
        Column(
            modifier = modifier.verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            state.entries.forEach { entry ->
                transcriptRow(entry, project)
            }
        }
    }
}

@Composable
private fun transcriptRow(
    entry: TranscriptEntry,
    project: Project,
) {
    when (entry) {
        is TranscriptEntry.User -> {
            Text("You: ${entry.text}")
        }

        is TranscriptEntry.Assistant -> {
            Markdown(entry.text)
        }

        is TranscriptEntry.Tool -> {
            Text(toolLine(entry))
            // The exact change the call made, when the snapshot and the disk
            // state could both be read here. A read-only tool has none.
            entry.change?.let { change ->
                actionText("View change") {
                    AtlasDiffViewer.show(
                        project,
                        change.title(),
                        change.path,
                        change.before.orEmpty(),
                        change.after,
                    )
                }
            }
        }

        is TranscriptEntry.Notice -> {
            noticeLine(entry)
        }

        is TranscriptEntry.Done -> {
            Text(doneLine(entry))
        }
    }
}

/** An error is the client's own words about a failure, so it is marked. */
@Composable
private fun noticeLine(entry: TranscriptEntry.Notice) {
    if (entry.isError) {
        Text("ATLAS error: ${entry.text}", color = ERROR_COLOR)
    } else {
        Text(entry.text)
    }
}

/** A tool chip: what ran, how it went, and the one-line answer it produced. */
private fun toolLine(entry: TranscriptEntry.Tool): String {
    val mark =
        when (entry.success) {
            true -> {
                "done"
            }

            false -> {
                "failed"
            }

            null -> {
                "running"
            }
        }
    val summary = entry.summary?.let { " — $it" }.orEmpty()
    return "tool ${entry.name} ($mark)$summary"
}

/** The banner that says how the run ended — never just the summary (#236). */
private fun doneLine(entry: TranscriptEntry.Done): String {
    val outcome = entry.outcome
    val reason = if (outcome.reason.isEmpty()) "" else " (${outcome.reason})"
    val text = if (outcome.text.isEmpty()) "" else ": ${outcome.text}"
    return "Done — ${outcome.label}$reason$text"
}

@Composable
private fun pendingPrompts(
    state: ChatUiState,
    session: ChatSession,
    project: Project,
) {
    state.pending.forEach { prompt ->
        permissionCard(prompt, state.previews[prompt.id], session, project)
    }
}

/**
 * The approval card.
 *
 * A deletion shows its whole path and gets no "allow for session" button, which
 * is the UI half of the rule the flow enforces.
 */
@Composable
private fun permissionCard(
    prompt: PendingPermission,
    preview: EditPrediction?,
    session: ChatSession,
    project: Project,
) {
    val request = prompt.request
    val heading = request.message.ifEmpty { "${request.toolName} needs approval" }

    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(heading)
        request.canonicalPath?.let { path ->
            Text(path)
        }
        // The prediction is computed from the file as it is now, which is the
        // only moment it can be shown: after the call the file has changed.
        preview?.let { predicted ->
            actionText("View diff") {
                AtlasDiffViewer.show(
                    project,
                    predicted.diffTitle(request.toolName),
                    predicted.path,
                    predicted.left,
                    predicted.right,
                )
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            actionText("Allow once") {
                session.answer(prompt.id, PermissionChoice.ALLOW_ONCE)
            }
            if (!isOneTimeOnly(request)) {
                actionText("Allow for session") {
                    session.answer(prompt.id, PermissionChoice.ALLOW_SESSION)
                }
            }
            actionText("Deny") {
                session.answer(prompt.id, PermissionChoice.DENY)
            }
        }
    }
}

@Composable
private fun actionText(
    label: String,
    onClick: () -> Unit,
) {
    Text(label, modifier = Modifier.clickable(onClick = onClick))
}

@Composable
private fun composer(
    state: ChatUiState,
    service: AtlasProjectService,
) {
    var draft by remember { mutableStateOf("") }

    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        BasicTextField(
            value = draft,
            onValueChange = { typed -> draft = typed },
            modifier = Modifier.fillMaxWidth(0.8f),
            // The IDE's own field foreground, so the text is readable in light
            // and dark themes alike.
            textStyle = TextStyle(color = ideColor("TextField.foreground")),
        )
        if (state.running) {
            actionText("Cancel") { service.cancel() }
        } else {
            actionText("Send") {
                val message = draft
                draft = ""
                service.send(message)
            }
        }
    }
}

/** A Swing UI-default colour as a Compose one; the IDE theme owns the value. */
private fun ideColor(key: String): Color {
    val awt = UIManager.getColor(key) ?: return Color.Unspecified
    return Color(awt.red, awt.green, awt.blue, awt.alpha)
}
