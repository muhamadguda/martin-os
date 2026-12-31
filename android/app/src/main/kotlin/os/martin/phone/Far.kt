package os.martin.phone

import android.app.KeyguardManager
import android.content.Context
import android.os.PowerManager
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.IOException

/** The screen is off or locked, so nothing can be seen or opened. */
fun Context.asleep() = !getSystemService(PowerManager::class.java).isInteractive || getSystemService(KeyguardManager::class.java).isKeyguardLocked

/**
 * What MARTIN on the PC does on this phone, with the same [Hands] and the same questions as Gemma. The steps are fetched from
 * martin/phonework.py; each has an id and is done once at most, whatever happens to the line. Everything here runs on the main thread.
 */
object Far {
    private const val GOES = "What he reads goes to your PC and to the AI he uses there, such as Claude."
    private const val ENDED = "It didn't work: Android ended the app in the middle of this, so it may be half done. Look before going on."
    private const val PAUSE = 60_000L
    private const val PATIENCE = 10 * 60_000L
    private const val NIGHT = 30 * 60_000L
    private const val TASK = 15 * 60_000L
    private const val MEMORY = 2 * 3600_000L

    private lateinit var app: Context
    private val prefs get() = app.getSharedPreferences("far", Context.MODE_PRIVATE)
    private val wake by lazy { app.getSystemService(PowerManager::class.java).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "martin:far").apply { setReferenceCounted(false) } }
    lateinit var hands: Hands
        private set

    /** What he does on the screen here; empty when he doesn't. */
    val doing = MutableStateFlow("")
    private val running = linkedMapOf<String, Job>()
    /** What was begun already: an answer of the PC's that was under way for long may name it again. */
    private val known = linkedSetOf<String>()
    /** How steps ended that the PC hasn't heard of yet. */
    private val ended = linkedMapOf<String, String>()
    private val one = Mutex()
    private var line: Job? = null
    private var rest: Job? = null
    private var again = false
    private var halt = false
    private var task = ""
    private var used = 0L
    private var read = 0L
    /** The tests put a PC here. */
    var link: suspend (Array<Pair<String, String>>) -> JSONObject = { said -> val pc = Martin.pc ?: throw IOException(); withContext(Dispatchers.IO) { Link(pc).command("hands", *said) } }

    fun start(context: Context) {
        app = context.applicationContext
        hands = Hands(app, ::allow, { Gemma.permit(it) }, { throw Cannot("You are the PC.") }, "MARTIN", "MARTIN on your PC", { GOES }) { unlocked(it) }
        line?.cancel(); running.clear(); ended.clear(); halt = false
        begun().forEach { ended[it] = ENDED }
    }

    private fun begun() = prefs.getStringSet("begun", emptySet())!!.toSet()
    private fun mark(change: (Set<String>) -> Set<String>) { prefs.edit().putStringSet("begun", change(begun())).commit() }

    private fun able() = listOfNotNull(app.packageManager.getPackageInfo(app.packageName, 0).versionName ?: "0", "gemma".takeIf { Gemma.model.value == Model.Ready }, "screen".takeIf { Eyes.now != null }, "notes".takeIf { Notes.now != null }).joinToString(" ")

    /** Looks what there is to do. Called whenever the line is there again, and when the PC says so. */
    fun pull() {
        Martin.scope.launch {
            again = true
            if (line?.isActive == true) return@launch
            line = launch { while (again) { again = false; settle() } }
        }
    }

    /** Everything the PC hasn't heard, then the question for more. */
    private suspend fun settle() {
        if (halt) { if (!tell("stop")) return; halt = false }
        for ((id, text) in ended.toList()) { if (!tell("done", id, text)) return; ended.remove(id); mark { it - id } }
        tell("next")
    }

    private suspend fun tell(what: String, id: String = "", text: String = ""): Boolean {
        val e = try {
            link(arrayOf("do" to what, "id" to id, "text" to text.take(12_000), "busy" to (running.keys + ended.keys - (if (what == "done") setOf(id) else emptySet())).take(3).joinToString(" "), "able" to able()))
        } catch (_: IOException) { return false } catch (_: org.json.JSONException) { return false }
        e.optJSONArray("stop").texts().forEach { gone -> running.remove(gone)?.cancel(); if (ended.remove(gone) != null) mark { it - gone } }
        e.optJSONArray("steps").objects().forEach(::begin)
        return true
    }

    private fun begin(s: JSONObject) {
        val id = s.text("id")
        if (id.isEmpty() || id in ended || !known.add(id)) return
        if (known.size > 200) known.remove(known.first())
        mark { it + id }
        // Started only when it is in the list, because a quick one is over before launch returns.
        val job = Martin.scope.launch(start = CoroutineStart.LAZY) {
            val said = try {
                if (s.text("tool") == "gemma") gemma(id, s) else step(id, s)
            } catch (e: CancellationException) {
                mark { it - id }; throw e
            } catch (e: Exception) {
                "It didn't work: ${e.javaClass.simpleName}."
            }
            running.remove(id)
            ended[id] = said
            pull()
        }
        running[id] = job
        job.start()
    }

    private suspend fun step(id: String, s: JSONObject): String = one.withLock { act(id, s) }

    private suspend fun act(id: String, s: JSONObject): String {
        val name = s.text("tool"); val with = s.optJSONObject("with") ?: JSONObject()
        val now = System.currentTimeMillis()
        // A leave given for one task doesn't hold for the next. What he has read he remembers, whatever the task is called.
        if (s.text("task") != task || now - used > TASK) hands.begin()
        task = s.text("task"); used = now
        if (now - read > MEMORY) hands.read = false
        wake.acquire(PATIENCE)
        try {
            if (name in Hands.SCREEN) {
                if (Gemma.doing.value.isNotEmpty()) return "It didn't work: Gemma is using this phone right now. Try again when she is done."
                val says = hands.says(name, with)
                here = id
                show(says)
            }
            return hands.use(name, with).also { if (name in Hands.READS) read = System.currentTimeMillis() }
        } finally {
            here = ""
            used = System.currentTimeMillis()
            wake.acquire(PAUSE)
            if (doing.value.isNotEmpty()) pause()
        }
    }

    private var here = ""

    private fun show(says: String) {
        rest?.cancel()
        doing.value = says
        Stay.works(app, says)
        if (!Martin.seen && !app.asleep()) Eyes.now?.show("MARTIN: $says", "", "Stop" to { stop() })
    }

    /** He thinks between two steps. The sheet stays for that long, which also keeps the screen on. */
    private fun pause() { rest?.cancel(); rest = Martin.scope.launch { delay(PAUSE); quiet() } }
    private fun quiet() { doing.value = ""; Stay.works(app, ""); if (Gemma.doing.value.isEmpty()) Eyes.now?.away() }

    private suspend fun gemma(id: String, s: JSONObject): String {
        if (Gemma.model.value != Model.Ready) return "It didn't work: Gemma isn't on this phone yet. In this app: menu, Get Gemma."
        while (doing.value.isNotEmpty()) delay(1000)
        val said = try { Gemma.forPc(s.optJSONObject("with")?.text("request").orEmpty()) { step ->
            wake.acquire(PATIENCE)
            Stay.works(app, step.ifEmpty { "Gemma is at it" })
            if (step.isNotEmpty()) Martin.scope.launch { tell("note", id, "Gemma: $step") }
        } } finally { Stay.works(app, "") }
        return if (said == Gemma.STOPPED) "The user stopped Gemma on the phone." else said
    }

    /** The person's Stop ([all]: also what only waits or thinks on the PC): everything the PC does here ends now, and the PC is told as soon as it can be. */
    fun stop(all: Boolean = false) {
        halt = halt || all || running.isNotEmpty() || doing.value.isNotEmpty()
        running.values.toList().forEach { it.cancel() }
        running.clear()
        rest?.cancel()
        quiet()
        pull()
    }

    private suspend fun allow(text: String, detail: String): Boolean {
        val id = here.ifEmpty { running.keys.lastOrNull().orEmpty() }
        Martin.scope.launch { tell("note", id, "waits for the user's yes on the phone: $text") }
        val said = Gemma.put(text, detail, "MARTIN", PATIENCE) ?: throw Cannot("The user didn't answer on the phone. Ask them where they talk to you, before you try it again.")
        if (doing.value.isNotEmpty()) show(doing.value)
        return said
    }

    private suspend fun unlocked(what: String) {
        if (!app.asleep()) return
        val id = here
        Martin.scope.launch { tell("note", id, "waits until the phone is unlocked") }
        if (!Hands.unlocked(app, "MARTIN", what, NIGHT)) throw Cannot("The phone stayed locked for half an hour.")
        show(what)
    }
}
