package os.martin.phone

import android.os.Looper
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Assume.assumeTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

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
        // Away from home its old address leads nowhere, or to a stranger, who gets no key; the other one is taken and kept.
        val app = org.robolectric.RuntimeEnvironment.getApplication()
        val asked = java.util.concurrent.atomic.AtomicInteger()
        val stranger = java.net.ServerSocket(0, 5, java.net.InetAddress.getByName("127.0.0.1"))
        thread(isDaemon = true) { runCatching { while (true) stranger.accept().use { asked.incrementAndGet() } } }
        app.getSharedPreferences("martin", 0).edit().putString("url", "https://127.0.0.1:${stranger.localPort}").putString("pin", pc.pin).putString("token", pc.token).commit()
        Martin.start(app)
        Martin.ways = listOf("https://127.0.0.1:1", i.url, "http://127.0.0.1:2", "https://evil.example:3", "https://ts.net.evil.example:443", "https://pc.tail1.ts.net:443")
        assertEquals(listOf("https://127.0.0.1:1", i.url, "https://pc.tail1.ts.net:443"), Martin.ways)
        assertEquals("idle", Martin.reach(Martin.pc!!).second.text("state"))
        assertTrue(asked.get() > 0); assertEquals(i.url, Martin.pc!!.url)
        stranger.close()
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
        // The PC wants the volume at 100: fetched, done, and told over the same line.
        val audio = org.robolectric.RuntimeEnvironment.getApplication().getSystemService(android.media.AudioManager::class.java)
        Far.link = { more -> link.command("hands", *more) }
        fun told() = runCatching { link.command("hands", "do" to "next").optJSONArray("steps") }.getOrNull()
        for (i in 1..60) { Far.pull(); shadowOf(Looper.getMainLooper()).idleFor(200, TimeUnit.MILLISECONDS); if (audio.getStreamVolume(3) == audio.getStreamMaxVolume(3)) break; Thread.sleep(100) }
        assertEquals(audio.getStreamMaxVolume(3), audio.getStreamVolume(3))
        shadowOf(Looper.getMainLooper()).idleFor(2, TimeUnit.SECONDS)
        assertEquals("and nothing is left to do", 0, told()!!.length())

        try { link.command("say", "text" to "no"); fail("not a command for phones") } catch (e: Refused) { assertEquals(400, e.code) }
        Martin.forget()                                      // the other tests begin without a PC
    }
}
