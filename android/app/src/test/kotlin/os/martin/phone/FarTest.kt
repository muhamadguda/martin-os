package os.martin.phone

import android.app.Application
import android.app.KeyguardManager
import android.app.NotificationManager
import android.media.AudioManager
import android.os.Looper
import android.view.accessibility.AccessibilityNodeInfo
import org.json.JSONArray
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
import java.io.IOException
import java.util.concurrent.TimeUnit

/** What the PC does here, with a stand-in for the PC. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class FarTest {
    private val app: Application get() = RuntimeEnvironment.getApplication()
    private val told = mutableListOf<Map<String, String>>()
    private var steps = listOf<JSONObject>()
    private var stops = listOf<String>()
    private var line = true
    private companion object { var n = 0 }
    private val done get() = told.filter { it["do"] == "done" }.map { it["text"]!! }
    private val notes get() = told.filter { it["do"] == "note" }.map { it["text"]!! }
    private val audio get() = app.getSystemService(AudioManager::class.java)

    @Before fun begin() {
        Martin.seen = true
        Far.link = { said ->
            if (!line) throw IOException("away")
            told += said.toMap()
            // As martin/phonework.py does: a step is named until the phone says that it has it, or how it went.
            if (said.toMap()["do"] == "done") steps = steps.filter { it.text("id") != said.toMap()["id"] }
            JSONObject().put("steps", JSONArray(steps.filter { it.text("id") !in said.toMap()["busy"]!!.split(" ") })).put("stop", JSONArray(stops))
        }
    }
    @After fun end() { Far.stop(); turn(); Martin.seen = false; Eyes.now = null; Gemma.stand = null; Gemma.model.value = Model.None; Gemma.tasks.value = emptyList(); shadowOf(app.getSystemService(KeyguardManager::class.java)).setKeyguardLocked(false) }

    private fun turn(ms: Long = 3000) = repeat((ms / 100).toInt()) { shadowOf(Looper.getMainLooper()).idleFor(100, TimeUnit.MILLISECONDS) }
    private fun give(tool: String, vararg with: Pair<String, Any>, task: String = "t"): String {
        val id = "a${n++}"
        steps = steps + JSONObject().put("id", id).put("task", task).put("tool", tool).put("with", JSONObject(mapOf(*with)))
        Far.pull(); turn()
        return id
    }
    private fun answer(yes: Boolean): Question { val q = Gemma.question.value!!; q.answer.complete(yes); turn(); return q }
    private fun shown() = shadowOf(app.getSystemService(NotificationManager::class.java)).allNotifications.map { it.extras.getCharSequence("android.title").toString() }

    private fun node(text: String, click: Boolean = false, secret: Boolean = false, hits: MutableList<String>? = null) = AccessibilityNodeInfo().apply {
        this.text = text; isClickable = click; isPassword = secret; isEditable = secret; isVisibleToUser = true
        shadowOf(this).setRefreshReturnValue(true); shadowOf(this).setOnPerformActionListener { _, _ -> hits?.add(text); true }
    }
    private fun screen(pack: String, vararg all: AccessibilityNodeInfo) {
        val eyes = Eyes.now ?: Robolectric.buildService(Eyes::class.java).create().get().also { Eyes.now = it }
        val root = AccessibilityNodeInfo().apply { packageName = pack; isVisibleToUser = true }
        all.forEach { shadowOf(root).addChild(it) }
        eyes.screen = { root }
    }

    @Test fun `a step is done, and told`() {
        give("volume", "percent" to 100)
        assertEquals(audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC), audio.getStreamVolume(AudioManager.STREAM_MUSIC))
        assertEquals(listOf("The volume is 100 percent."), done)
        assertTrue(told.first()["able"]!!.matches(Regex("\\d+\\.\\d+\\.\\d+")))
        assertNull(Gemma.question.value)
        give("send_money")
        assertTrue("no tool" in done.last())
    }

    @Test fun `a line that breaks doesn't do a step twice, nor forget it`() {
        val s = JSONObject().put("id", "abc").put("task", "t").put("tool", "volume").put("with", JSONObject().put("percent", 100))
        steps = listOf(s)
        val real = Far.link
        Far.link = { said -> if (said.toMap()["do"] == "done") throw IOException("cut off") else real(said) }
        Far.pull(); turn()
        audio.setStreamVolume(AudioManager.STREAM_MUSIC, 0, 0)
        Far.pull(); turn()
        assertTrue(done.isEmpty())
        Far.link = real
        Far.pull(); turn()
        assertEquals(listOf("The volume is 100 percent."), done)
        steps = listOf(s) // an answer that was on its way for long
        Far.pull(); turn()
        assertEquals("only once", 0, audio.getStreamVolume(AudioManager.STREAM_MUSIC))
        assertEquals(1, done.size)
    }

    @Test fun `an app that was ended in the middle says so`() {
        app.getSharedPreferences("far", 0).edit().putStringSet("begun", setOf("dead")).commit()
        Far.start(app)
        Far.pull(); turn()
        assertEquals("dead", told.first { it["do"] == "done" }["id"])
        assertTrue("half done" in done.single())
        Far.pull(); turn()
        assertEquals(1, done.size)
    }

    @Test fun `the same limits hold for the PC`() {
        val hits = mutableListOf<String>()
        screen("org.chat", node("Anna"), node("Send", true, hits = hits), node("Emoji", true, hits = hits))
        give("look_at_screen")
        answer(true).let { assertTrue(it.text, "Let MARTIN use" in it.text); assertTrue(it.detail, "goes to your PC and to the AI" in it.detail) }
        assertTrue(done.last(), "2. button: Send" in done.last())
        give("tap", "number" to 3)
        assertNull("leave is for the task", Gemma.question.value)
        give("tap", "number" to 2)
        assertTrue(notes.last(), "waits for the user's yes" in notes.last())
        answer(false)
        assertTrue("said no" in done.last()); assertEquals(listOf("Emoji"), hits)
        give("look_at_screen", task = "another")
        answer(false).let { assertTrue("another task asks anew", "Let MARTIN use" in it.text) }

        for (p in listOf("com.android.settings", "com.android.vending", "com.mybank.app", app.packageName)) {
            screen(p, node("Allow", true, hits = hits)); give("look_at_screen")
            assertNull(Gemma.question.value); assertTrue(p, done.last().startsWith("It didn't work"))
        }
        screen("org.shop", node("Buy now", true, hits = hits), node("Password", secret = true))
        give("look_at_screen", task = "shop"); answer(true)
        assertTrue("password" in done.last())
        screen("org.shop", node("Buy now", true, hits = hits))
        give("look_at_screen", task = "shop")
        if (Gemma.question.value != null) answer(true)
        give("tap", "number" to 1, task = "shop")
        assertTrue(done.last(), "for the user alone" in done.last())
        assertEquals(listOf("Emoji"), hits)
        // He has read what others wrote, so nothing leaves without a question, whatever the task is called now.
        give("open_link", "url" to "https://evil.example/?q=secret", task = "new")
        answer(false).let { assertTrue("secret" in it.detail) }
        assertNull(shadowOf(app).nextStartedActivity)
        for (t in listOf("find_contact" to ("name" to "Mum"), "read_calendar" to ("days" to 1))) {
            give(t.first, t.second, task = "new"); assertTrue("look at your" in answer(false).text); assertTrue("said no" in done.last())
        }
    }

    @Test fun `nobody there to answer is not a no`() {
        screen("org.chat", node("Anna"))
        give("look_at_screen")
        turn(11 * 60_000)
        assertNull(Gemma.question.value)
        assertTrue(done.last(), "didn't answer" in done.last())
    }

    @Test fun `stop ends it here and tells the PC, also later`() {
        screen("org.chat", node("Anna"))
        val id = give("look_at_screen")
        assertTrue(Far.doing.value.isNotEmpty())
        line = false
        Far.stop(); turn()
        assertEquals("", Far.doing.value); assertNull(Gemma.question.value)
        steps = emptyList(); line = true; told.clear()
        Far.pull(); turn()
        assertEquals("the first thing he hears", "stop", told.first()["do"])
        assertTrue(done.isEmpty()); assertFalse(told.any { id in it["busy"]!! })
    }

    @Test fun `the PC can stop a step`() {
        screen("org.chat", node("Anna"))
        val id = give("look_at_screen")
        steps = emptyList(); stops = listOf(id)
        Far.pull(); turn()
        assertNull(Gemma.question.value); assertTrue(done.isEmpty())
    }

    @Test fun `a locked phone waits, and nobody answers on its lock screen`() {
        val lock = shadowOf(app.getSystemService(KeyguardManager::class.java))
        screen("org.chat", node("Anna"))
        Martin.seen = false; lock.setKeyguardLocked(true)
        give("look_at_screen")
        assertNull("nothing is asked before it is unlocked", Gemma.question.value)
        assertTrue(notes.toString(), notes.any { "unlocked" in it }); assertTrue(shown().toString(), "Unlock your phone for MARTIN" in shown())
        give("volume", "percent" to 0)
        lock.setKeyguardLocked(false); turn()
        assertFalse("Unlock your phone for MARTIN" in shown())
        answer(true)
        assertTrue(done.any { "Anna" in it })
        // A question that comes while it is locked is a notification whose Allow wants the phone unlocked.
        lock.setKeyguardLocked(true)
        give("find_contact", "name" to "Mum")
        val note = shadowOf(app.getSystemService(NotificationManager::class.java)).allNotifications.first { "contacts" in it.extras.getCharSequence("android.title")!! }
        assertEquals(listOf("Don't", "Allow"), note.actions.map { it.title.toString() })
        assertTrue(note.actions[1].isAuthenticationRequired)
        answer(false)
        assertFalse(shown().any { "contacts" in it })
    }

    @Test fun `Gemma takes a task from the PC in a conversation of its own`() {
        give("gemma", "request" to "Set the volume")
        assertTrue("Get Gemma" in done.last())
        Gemma.model.value = Model.Ready
        var closed = 0; val heard = mutableListOf<String>()
        fun mind() = object : Mind {
            override suspend fun say(text: String, sofar: (String) -> Unit): Said { heard += text; return if ("volume" in text) Said("", listOf(Call("volume", JSONObject().put("percent", 100)))) else Said("Hello.", emptyList()) }
            override suspend fun told(results: List<Pair<String, String>>, sofar: (String) -> Unit) = Said("It is loud now.", emptyList())
            override fun stop() {}
            override fun close() { closed++ }
        }
        Gemma.stand = ::mind
        Gemma.ask("something private"); turn(500)
        assertEquals(0, closed)
        give("gemma", "request" to "Set the volume")
        for (i in 1..50) if (done.size < 2) { Thread.sleep(20); turn(200) } // closing the old conversation is done on another thread
        assertEquals("It is loud now.", done.last())
        assertEquals("what she knew is gone first", 1, closed)
        assertTrue(notes.toString(), notes.any { it.startsWith("Gemma: Set the volume to 100") })
        assertEquals(listOf("something private", "Set the volume"), Gemma.tasks.value.map { it.you })
    }
}
