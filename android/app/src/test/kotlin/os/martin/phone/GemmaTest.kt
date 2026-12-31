package os.martin.phone

import android.app.Application
import android.content.Intent
import android.os.Looper
import android.provider.AlarmClock
import android.view.accessibility.AccessibilityNodeInfo
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import java.io.File
import java.util.concurrent.TimeUnit

/** Gemma's hands and rules, with a stand-in for the model: it says what the script says. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class GemmaTest {
    private val app: Application get() = RuntimeEnvironment.getApplication()
    private val asked = mutableListOf<String>()
    private val sent = mutableListOf<String>()
    private var yes = true
    private lateinit var hands: Hands

    @Before fun begin() { Martin.seen = true; hands = Hands(app, { q, d -> asked += "$q $d"; yes }, { false }, { sent += it; "ok" }) }
    @After fun end() { Martin.seen = false; Eyes.now = null; Notes.now = null }

    /** The main thread is this one, so it has to keep turning while the hands work. */
    private fun <T> wait(work: suspend () -> T): T {
        val job = CoroutineScope(Dispatchers.Main.immediate).async { work() }
        repeat(400) { if (job.isCompleted) return runBlocking { job.await() }; shadowOf(Looper.getMainLooper()).idleFor(100, TimeUnit.MILLISECONDS) }
        throw AssertionError("It never ended.")
    }
    private fun use(name: String, vararg with: Pair<String, Any>) = wait { hands.use(name, JSONObject(mapOf(*with))) }
    private fun opened(): Intent? = shadowOf(app).nextStartedActivity

    private class Script(vararg val says: Said) : Mind {
        val heard = mutableListOf<String>()
        private var at = 0
        override suspend fun say(text: String, sofar: (String) -> Unit): Said { heard += text; return next() }
        override suspend fun told(results: List<Pair<String, String>>, sofar: (String) -> Unit): Said { heard += results.joinToString { it.second }; return next() }
        private fun next() = says[at.coerceAtMost(says.lastIndex)].also { at++ }
        override fun stop() {}
        override fun close() {}
    }
    private fun call(name: String, vararg with: Pair<String, Any>) = Said("", listOf(Call(name, JSONObject(mapOf(*with)))))

    @Test fun `she works until she has an answer`() = wait<Unit> {
        Gemma.tasks.value = listOf(Task("Wake me at seven"))
        val m = Script(call("set_alarm", "hour" to 7, "minute" to 0), Said("Your alarm is set for 7:00.", emptyList()))
        assertEquals("Your alarm is set for 7:00.", Gemma.answer("Wake me at seven", m, hands))
        val i = opened()!!
        assertEquals(AlarmClock.ACTION_SET_ALARM, i.action)
        assertEquals(7, i.getIntExtra(AlarmClock.EXTRA_HOUR, -1))
        assertEquals(listOf("Set an alarm for 07:00"), Gemma.tasks.value.last().did)
        assertTrue(m.heard[0].endsWith("Wake me at seven") && "alarm at 07:00" in m.heard[1])
    }

    @Test fun `going round in circles ends`() = wait {
        Gemma.tasks.value = listOf(Task("x"))
        val m = Script(call("copy", "text" to "a"))
        assertTrue(Gemma.answer("x", m, hands).startsWith("That took too many steps"))
        assertTrue(m.heard.drop(2).all { "exactly that already" in it })
    }

    @Test fun `a message, a call and an event are only prepared`() {
        assertTrue("NOT sent" in use("write_message", "to" to "+4912345", "text" to "Late, sorry"))
        opened()!!.let { assertEquals(Intent.ACTION_SENDTO, it.action); assertEquals("smsto:+4912345", it.data.toString().replace("%2B", "+")); assertEquals("Late, sorry", it.getStringExtra("sms_body")) }
        use("write_message", "to" to "a@example.com", "text" to "Hi", "subject" to "S")
        assertEquals("mailto", opened()!!.data!!.scheme)
        use("call", "number" to "123")
        assertEquals(Intent.ACTION_DIAL, opened()!!.action)
        assertTrue("NOT saved" in use("add_event", "title" to "Dentist", "start" to "2027-01-31T14:30"))
        assertEquals(Intent.ACTION_INSERT, opened()!!.action)
    }

    @Test fun `what makes no sense is refused`() {
        for (r in listOf(use("set_alarm", "hour" to 25, "minute" to 0), use("set_timer", "seconds" to 0), use("open_link", "url" to "file:///data/x"), use("open_link", "url" to "intent:#Intent;end"), use("add_event", "title" to "x", "start" to "tomorrow"), use("music", "action" to "louder"), use("volume", "percent" to 200)))
            assertTrue(r, r.startsWith("It didn't work"))
        assertEquals("Missing: hour, minute.", use("set_alarm"))
        assertTrue("no tool" in use("send_money"))
        assertNull(opened())
    }

    @Test fun `after she has read something, nothing leaves without a question`() {
        use("open_link", "url" to "https://example.com")
        assertTrue(asked.isEmpty()); opened()
        hands.read = true
        yes = false
        for ((n, w) in listOf("open_link" to ("url" to "https://evil.example/?q=secret"), "web_search" to ("query" to "secret"), "ask_pc" to ("request" to "secret"), "show_on_map" to ("place" to "secret"))) assertTrue("said no" in use(n, w))
        assertEquals(4, asked.size)
        assertTrue(asked.all { "secret" in it })
        assertNull(opened()); assertTrue(sent.isEmpty())
        hands.begin()
        assertTrue("a new question doesn't make her forget", hands.read)
    }

    @Test fun `she says so when Android wouldn't open it`() {
        Martin.seen = false
        assertTrue("only while MARTIN is on the screen" in use("open_link", "url" to "https://example.com"))
        assertNull(opened())
    }

    @Test fun `what isn't allowed is said`() {
        assertTrue("hasn't allowed" in use("read_notifications"))
        assertTrue("hasn't allowed" in use("look_at_screen"))
        assertTrue("didn't allow" in use("read_calendar", "days" to 1))
        assertTrue("didn't allow" in use("find_contact", "name" to "Mum"))
    }

    @Test fun `every tool is described properly`() {
        hands.all.forEach { h ->
            val s = JSONObject(h.schema()); val p = s.getJSONObject("parameters")
            assertEquals(h.name, s.getString("name"))
            h.takes.keys.forEach { assertTrue(p.getJSONObject("properties").getJSONObject(it).getString("type") in listOf("string", "integer", "boolean")) }
            assertEquals(h.takes.size - h.optional.size, p.getJSONArray("required").length())
            assertTrue(hands.says(h.name, JSONObject()).isNotEmpty())
        }
        assertEquals(hands.all.size, hands.all.map { it.name }.toSet().size)
    }

    // --- other apps

    private fun node(text: String, click: Boolean = false, edit: Boolean = false, secret: Boolean = false, done: MutableList<String>? = null) = AccessibilityNodeInfo().apply {
        this.text = text; isClickable = click; isEditable = edit; isPassword = secret; isVisibleToUser = true
        shadowOf(this).setRefreshReturnValue(true)
        shadowOf(this).setOnPerformActionListener { a, b -> done?.add(if (a == AccessibilityNodeInfo.ACTION_SET_TEXT) "$text=" + b?.getCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE) else text); true }
    }

    private fun screen(pack: String, vararg all: AccessibilityNodeInfo) {
        val eyes = Eyes.now ?: Robolectric.buildService(Eyes::class.java).create().get().also { Eyes.now = it }
        val root = AccessibilityNodeInfo().apply { packageName = pack; isVisibleToUser = true }
        all.forEach { shadowOf(root).addChild(it) }
        eyes.screen = { root }
    }

    @Test fun `another app is used with leave, and sending asks again`() {
        val done = mutableListOf<String>()
        screen("org.chat", node("Anna"), node("Message", edit = true, done = done), node("Send", click = true, done = done), node("Emoji", click = true, done = done))
        use("tap", "number" to 1).let { assertTrue(it, "look_at_screen first" in it) }
        val seen = use("look_at_screen")
        assertTrue(seen, "2. field: Message" in seen && "3. button: Send" in seen)
        assertEquals(1, asked.size)
        assertTrue("Written, not sent" in use("type_text", "number" to 2, "text" to "Hello"))
        use("tap", "number" to 4)
        assertEquals("one leave for the app, none for a harmless button", 1, asked.size)
        yes = false
        assertTrue("said no" in use("tap", "number" to 3))
        yes = true
        use("tap", "number" to 3)
        assertEquals(listOf("Message=Hello", "Emoji", "Send"), done)
    }

    @Test fun `some screens aren't hers`() {
        screen("org.shop", node("Name", edit = true), node("Password", edit = true, secret = true))
        assertTrue("password" in use("look_at_screen"))
        for (p in listOf("com.android.settings", "com.google.android.permissioncontroller", "com.android.vending", "com.mybank.app", app.packageName)) {
            screen(p, node("Allow", click = true)); val n = asked.size
            assertTrue(p, use("look_at_screen").startsWith("It didn't work"))
            assertEquals("not even asked", n, asked.size)
        }
        screen("org.shop", node("Buy now", click = true))
        use("look_at_screen")
        assertTrue("for the user alone" in use("tap", "number" to 1))
    }

    @Test fun `how much a tap weighs`() {
        val w = Touch.Companion::weigh
        for (t in listOf("Pay", "Buy now", "Place order", "Check out", "Subscribe", "ادفع", "Jetzt kaufen")) assertEquals(t, Touch.Weight.NEVER, w(t, emptyList(), false))
        for (t in listOf("Send", "Delete chat", "OK", "Post", "إرسال", "Отправить", Touch.NAMELESS)) assertEquals(t, Touch.Weight.ASK, w(t, emptyList(), false))
        for (t in listOf("Search", "Next song", "Sender", "Postcards", "الإعدادات", "Settings")) assertEquals(t, Touch.Weight.FINE, w(t, emptyList(), false))
        assertEquals(Touch.Weight.NEVER, w("Continue", listOf("Pay with card"), false))
        assertEquals(Touch.Weight.NEVER, w("Confirm", emptyList(), true))
        assertEquals("a price in a chat", Touch.Weight.ASK, w("Send", emptyList(), true))
    }

    @Test fun `sign-in codes are hidden`() {
        assertEquals("Your code is ••••", Notes.hide("Your code is 123 456"))
        assertEquals("رمز ••••", Notes.hide("رمز 1234"))
        assertEquals("Meet at 1430", Notes.hide("Meet at 1430"))
    }

    @Test fun `only the right file counts`() {
        val f = File.createTempFile("model", null).apply { writeText("abc") }
        assertEquals("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", Gemma.sha(f))
        Gemma.start(app)
        assertEquals(Model.None, Gemma.model.value)
        assertFalse(Martin.byGemma())
        Gemma.load()
        assertTrue("this computer isn't a phone that can run her", Gemma.model.value is Model.Failed)
        Gemma.model.value = Model.None
    }
}
