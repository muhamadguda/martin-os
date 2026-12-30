package os.martin.phone

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import com.github.takahirom.roborazzi.captureRoboImage
import org.json.JSONObject
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** Draws the screens without a phone, into build/shots, to be looked at. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [35], qualifiers = "w392dp-h873dp-420dpi")
class ShotsTest {
    @get:Rule val rule = createComposeRule()

    private fun show(night: Boolean = true, what: @Composable () -> Unit) {
        RuntimeEnvironment.setQualifiers(if (night) "+night" else "+notnight")
        rule.mainClock.autoAdvance = false
        rule.setContent { Look { Box(Modifier.fillMaxSize().background(c.back)) { what() } } }
        rule.mainClock.advanceTimeBy(1200)
    }

    private fun shot(name: String) = rule.onRoot().captureRoboImage("build/shots/$name.png")

    private val full = Talk(
        turns = listOf(
            Turn("Did the build pass?", "Yes, at ten past nine. All 41 checks were fine, and the release is on GitHub."),
            Turn("وما حالة الطقس غدًا؟", "غدًا مشمس، والحرارة العظمى 24 درجة."),
            Turn("Compare the three laptops we looked at", "The second one is the best fit: it is the lightest and lasts longest."),
        ),
        card = JSONObject("""{"title":"Laptops","subtitle":"Prices from this morning","blocks":[
            {"type":"table","columns":["Model","Weight","Battery","Price"],"rows":[["A 14","1.4 kg","11 h","$1,099"],["B 13","1.1 kg","15 h","$1,249"],["C 16","1.9 kg","9 h","$999"]]},
            {"type":"sources","items":[{"title":"Test of the B 13","url":"https://example.com"}]}]}"""),
        jobs = listOf(Job("Sort the scans", "Page 12 of 40")),
        items = listOf(Given("1", "https://example.com/article", true)),
    )

    @Test fun pairing() { show { Pairing() }; shot("pairing") }

    @Test fun conversation() {
        Martin.talk.value = full
        show { Conversation(Here.Connected) }
        shot("conversation")
    }

    @Test fun light() {
        Martin.talk.value = full.copy(card = null, items = emptyList(), state = "thinking", turns = full.turns.dropLast(1) + Turn("Compare the three laptops we looked at"), doing = "Reading three pages")
        show(false) { Conversation(Here.Connected) }
        shot("light-thinking")
    }

    @Test fun settings() {
        Martin.talk.value = Talk()
        show { Conversation(Here.Away) }
        rule.onNodeWithContentDescription("Settings").performClick()
        rule.mainClock.advanceTimeBy(1200)
        shot("settings-away")
    }

    @Test fun listening() {
        Martin.talk.value = full.copy(card = null, jobs = emptyList(), items = emptyList())
        Voice.hearing.value = true
        Voice.words.value = "Remind me tomorrow at"
        Voice.level.value = 0.7f
        show { Conversation(Here.Connected) }
        shot("listening")
        Voice.hearing.value = false
    }
}
