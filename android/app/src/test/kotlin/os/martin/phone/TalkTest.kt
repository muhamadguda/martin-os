package os.martin.phone

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class TalkTest {
    private fun state(now: String, heard: String = "", reply: String = "", more: String = "") =
        JSONObject("""{"type":"state","state":"$now","name":"MARTIN","heard":"$heard","reply":"$reply"$more}""")

    @Test fun `a question asked here gets its answer and is not shown twice`() {
        val t = Talk().asked("What time is it?").take(state("thinking", "What time is it?")).take(state("speaking", "What time is it?", "Ten"))
            .take(state("idle", "What time is it?", "Ten past nine."))
        assertEquals(listOf(Turn("What time is it?", "Ten past nine.")), t.turns)
    }

    @Test fun `the answer before is not taken for the new one`() {
        val t = Talk().take(state("idle", "One", "First.")).take(state("thinking", "Two", "First."))
        assertEquals(listOf(Turn("One", "First."), Turn("Two")), t.turns)
        assertEquals("Second.", t.take(state("idle", "Two", "Second.")).turns.last().martin)
    }

    @Test fun `the same question again is a new one`() {
        val t = Talk().take(state("idle", "Again", "Yes.")).take(state("thinking", "Again")).take(state("idle", "Again", "No."))
        assertEquals(listOf(Turn("Again", "Yes."), Turn("Again", "No.")), t.turns)
    }

    @Test fun `a locked PC takes nothing away and shows nothing new`() {
        val t = Talk().take(state("idle", "One", "First.")).take(state("thinking", more = ""","locked":true,"artifact":null"""))
        assertEquals(1, t.turns.size)
        assertEquals(true, t.locked)
        assertNull(t.card)
    }

    @Test fun `what lies ready is read`() {
        val t = Talk().handed(JSONObject("""{"items":[{"id":"a","text":"https://x.test","link":true}],"tasks":[{"title":"Notes","status":"running"}]}"""))
        assertEquals(Given("a", "https://x.test", true), t.items.single())
        assertEquals(Job("Notes", "running"), t.jobs.single())
    }

    @Test fun `only a whole code from MARTIN is accepted`() {
        val pin = "ab".repeat(32)
        val code = "x".repeat(43)
        assertNotNull(Invitation.read("https://192.0.2.7:47801/#pair=$code&fp=$pin"))
        assertNull(Invitation.read("http://192.0.2.7:47801/#pair=$code&fp=$pin"))
        assertNull(Invitation.read("https://192.0.2.7:47801/#pair=$code"))
        assertNull(Invitation.read("https://192.0.2.7:47801/#pair=$code&fp=abc"))
        assertNull(Invitation.read("hello"))
    }
}
