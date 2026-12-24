package com.inferstep.atlas.ui

import com.inferstep.atlas.client.AtlasStatus
import com.intellij.testFramework.fixtures.BasePlatformTestCase

/**
 * The tooltip names the endpoint's state, and it is HTML, so markup in its
 * text must read as text. `XmlStringUtil` needs the platform, hence the
 * fixture rather than plain JUnit.
 */
class AtlasStatusBarTooltipTest : BasePlatformTestCase() {
    fun testStartingSaysThatTheEngineDoesNotAnswerYet() {
        assertEquals(
            "<html>ATLAS endpoint: starting, the engine does not answer yet<br>" +
                "Click for actions.</html>",
            statusTooltip(detail = AtlasStatus.STARTING.detail, running = false),
        )
    }

    fun testTooltipEscapesMarkup() {
        assertEquals(
            "<html>ATLAS endpoint: &lt;engine&gt; &amp; more<br>Click for actions.</html>",
            statusTooltip(detail = "<engine> & more", running = false),
        )
    }
}
