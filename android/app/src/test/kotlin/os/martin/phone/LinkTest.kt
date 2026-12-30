package os.martin.phone

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Assume.assumeTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.io.IOException

/** Against a real martin/remote.py, started by tests/android_link.py, which gives the address in MARTIN_LINK. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class LinkTest {
    @Test fun `pairs, asks, hears and refuses a stranger`() {
        val said = System.getenv("MARTIN_LINK").orEmpty()
        assumeTrue(said.isNotEmpty())
        val i = Invitation.read(said)!!

        try { Link(i.url, "00".repeat(32)).status(); fail("a certificate it doesn't know") } catch (e: javax.net.ssl.SSLException) { }
        try { Link(i.url, i.pin).status(); fail("no key") } catch (e: Refused) { assertEquals(401, e.code) }

        val pc = Pc(i.url, i.pin, Link(i.url, i.pin).pair(i.code, "Test phone"))
        val link = Link(pc)
        assertEquals("idle", link.status().text("state"))
        try { Link(i.url, i.pin).pair(i.code, "Second phone"); fail("a code is good once") } catch (e: Refused) { assertEquals(401, e.code) }

        var talk = Talk().asked("Hello")
        val pushed = mutableListOf<String>()
        link.command("ask", "text" to "Hello")
        try {
            link.events({}) { e ->
                talk = talk.take(e)
                if (e.text("type") == "push") { pushed += e.text("title"); throw IOException("enough") }
            }
        } catch (e: IOException) { assertEquals("enough", e.message) }
        assertEquals(listOf(Turn("Hello", "Hello to you.")), talk.turns)
        assertEquals(listOf("Build done"), pushed)

        talk = talk.handed(link.command("handoff", "action" to "give", "text" to "https://example.com"))
        assertEquals("https://example.com", talk.items.single().text)
        try { link.command("say", "text" to "no"); fail("not a command for phones") } catch (e: Refused) { assertEquals(400, e.code) }
    }
}
