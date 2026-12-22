package com.inferstep.atlas.settings

import com.intellij.testFramework.fixtures.BasePlatformTestCase
import com.intellij.ui.components.JBTextField
import com.intellij.util.ui.UIUtil

/**
 * The settings page is mostly wiring, but the wiring is the part that can fail
 * before the user sees it: the application service and the Swing form. The
 * test framework supplies the application, so this runs without an IDE window.
 */
class AtlasConfigurableTest : BasePlatformTestCase() {
    fun testSettingsPageBuildsAndResets() {
        val configurable = AtlasConfigurable()

        assertNotNull("the settings component must build", configurable.createComponent())
        assertFalse("a freshly reset page has no changes", configurable.isModified())
        assertEquals("ATLAS", configurable.displayName)

        configurable.disposeUIResources()
    }

    fun testApplyKeepsTheInstallationFolder() {
        val settings = AtlasSettings.getInstance()
        val previous = settings.installationFolder
        settings.installationFolder = "/opt/atlas"
        val configurable = AtlasConfigurable()
        try {
            val page = configurable.createComponent()
            val field =
                UIUtil.findComponentsOfType(page, JBTextField::class.java).single {
                    it.text == "/opt/atlas"
                }

            field.text = " /srv/atlas "
            assertTrue("a changed folder must enable Apply", configurable.isModified())
            configurable.apply()

            assertEquals("/srv/atlas", settings.installationFolder)
            assertFalse("an applied page has no changes", configurable.isModified())
        } finally {
            configurable.disposeUIResources()
            // The settings service is application-wide.
            settings.installationFolder = previous
        }
    }
}
