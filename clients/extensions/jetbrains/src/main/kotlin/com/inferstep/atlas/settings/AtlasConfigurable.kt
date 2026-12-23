package com.inferstep.atlas.settings

import com.inferstep.atlas.protocol.PermissionMode
import com.intellij.openapi.options.Configurable
import com.intellij.openapi.ui.ComboBox
import com.intellij.ui.JBIntSpinner
import com.intellij.ui.SimpleListCellRenderer
import com.intellij.ui.components.JBTextField
import com.intellij.util.ui.FormBuilder
import javax.swing.JComponent
import javax.swing.JList
import javax.swing.JPanel

/** Settings → Tools → ATLAS. */
class AtlasConfigurable : Configurable {
    private val settings = AtlasSettings.getInstance()

    private val urlField = JBTextField()
    private val folderField = JBTextField()
    private val modeBox = ComboBox(PermissionMode.entries.toTypedArray())
    private val pollSpinner =
        JBIntSpinner(DEFAULT_STATUS_POLL_SECONDS, MIN_STATUS_POLL_SECONDS, MAX_STATUS_POLL_SECONDS)
    private var panel: JPanel? = null

    private var initialUrl = ""
    private var initialFolder = ""
    private var initialMode = PermissionMode.DEFAULT
    private var initialPoll = DEFAULT_STATUS_POLL_SECONDS

    override fun getDisplayName(): String = "ATLAS"

    override fun getPreferredFocusedComponent(): JComponent = urlField

    override fun createComponent(): JComponent {
        // A subclass rather than SimpleListCellRenderer.create: the factory
        // methods are deprecated in 2026.2 (the Customizer overload as well as
        // the String one), while customize() is the class's own abstraction.
        modeBox.renderer =
            object : SimpleListCellRenderer<PermissionMode>() {
                override fun customize(
                    list: JList<out PermissionMode>,
                    value: PermissionMode?,
                    index: Int,
                    selected: Boolean,
                    hasFocus: Boolean,
                ) {
                    text = value?.wireName().orEmpty()
                }
            }

        val built =
            FormBuilder
                .createFormBuilder()
                .addLabeledComponent("Endpoint URL:", urlField)
                .addLabeledComponent("Installation folder:", folderField)
                .addTooltip("ATLAS runs atlas in this folder to get the key for the chat,")
                .addTooltip("to show the saved turns and to send a test message.")
                .addTooltip("When it is empty, ATLAS runs atlas in your home folder.")
                .addTooltip("The chat does not run atlas when ATLAS_API_KEY is set.")
                .addLabeledComponent("Permission mode:", modeBox)
                .addTooltip("default: each write, edit and deletion asks.")
                .addTooltip("accept-edits: writes and edits do not ask. Each deletion still asks.")
                .addTooltip("yolo: nothing asks.")
                .addTooltip("A change starts with the next message.")
                .addLabeledComponent("Status bar poll interval (seconds):", pollSpinner)
                .addComponentFillVertically(JPanel(), 0)
                .panel
        panel = built
        reset()
        return built
    }

    override fun isModified(): Boolean {
        if (panel == null) {
            return false
        }
        return urlField.text.trim() != initialUrl ||
            folderField.text.trim() != initialFolder ||
            modeBox.selectedItem != initialMode ||
            pollSpinner.number != initialPoll
    }

    override fun apply() {
        settings.proxyUrl = urlField.text
        settings.installationFolder = folderField.text
        settings.permissionMode = modeBox.selectedItem as PermissionMode
        settings.statusBarPollIntervalSec = pollSpinner.number

        settings.notifyChanged()
        reset()
    }

    override fun reset() {
        initialUrl = settings.resolvedProxyUrl()
        initialFolder = settings.installationFolder
        initialMode = settings.permissionMode
        initialPoll = settings.statusBarPollIntervalSec
        urlField.text = initialUrl
        folderField.text = initialFolder
        modeBox.selectedItem = initialMode
        pollSpinner.number = initialPoll
    }

    override fun disposeUIResources() {
        panel = null
    }
}
