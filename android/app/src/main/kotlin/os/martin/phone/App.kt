package os.martin.phone

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.Build
import android.provider.Settings
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.IOException

enum class Here { Unpaired, Reaching, Connected, Away }

class App : Application() {
    override fun onCreate() {
        super.onCreate()
        Martin.start(this)
        Gemma.start(this)
        Far.start(this)
        getSystemService(NotificationManager::class.java).createNotificationChannels(
            listOf(
                NotificationChannel(Stay.QUIET, "Connection to your PC", NotificationManager.IMPORTANCE_MIN).apply { setShowBadge(false) },
                NotificationChannel(Stay.SAY, "From MARTIN", NotificationManager.IMPORTANCE_DEFAULT),
                NotificationChannel(Stay.WORK, "Work on this phone", NotificationManager.IMPORTANCE_LOW).apply { setShowBadge(false) },
                NotificationChannel(Stay.ASK, "Questions before he does something", NotificationManager.IMPORTANCE_HIGH),
                NotificationChannel(Stay.URGENT, "Urgent, from MARTIN", NotificationManager.IMPORTANCE_HIGH),
            ),
        )
    }
}

class Boot : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED || intent.action == Intent.ACTION_MY_PACKAGE_REPLACED) Stay.begin(context)
    }
}

/** What the screen, the service and the share sheet have in common. */
object Martin {
    private lateinit var app: Context
    private val prefs get() = app.getSharedPreferences("martin", Context.MODE_PRIVATE)
    val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    val here = MutableStateFlow(Here.Unpaired)
    val talk = MutableStateFlow(Talk())
    /** One line for a moment: what went wrong, or what was done. */
    val word = MutableStateFlow("")
    val aloud = MutableStateFlow(false)
    var pc: Pc? = null
        private set
    /** The app is on the screen. */
    var seen = false
    /** This phone asked and waits for the answer. */
    var waiting = false

    fun start(context: Context) {
        app = context.applicationContext
        aloud.value = prefs.getBoolean("aloud", false)
        local.value = prefs.getBoolean("local", false)
        val url = prefs.getString("url", null)
        if (url != null) {
            pc = Pc(url, prefs.getString("pin", "")!!, prefs.getString("token", "")!!)
            here.value = Here.Reaching
        }
    }

    var speechAllowed: Boolean
        get() = prefs.getBoolean("speech", false)
        set(yes) = prefs.edit().putBoolean("speech", yes).apply()

    fun readAloud(on: Boolean) {
        aloud.value = on
        prefs.edit().putBoolean("aloud", on).apply()
    }

    /** Where the PC can be: at home, and from anywhere through its Tailscale address. The one that answered last comes first. */
    var ways: List<String>
        get() = prefs.getString("ways", "").orEmpty().split(" ").filter(String::isNotEmpty)
        set(all) = prefs.edit().putString("ways", all.filter { WAY.matches(it) }.take(6).joinToString(" ")).apply()
    val far get() = ways.any { it.contains("https://100.") || it.contains(".ts.net:") }
    private val WAY = Regex("https://(\\d{1,3}(\\.\\d{1,3}){3}|[a-z0-9-]+(\\.[a-z0-9-]+)+\\.ts\\.net):\\d{1,5}")

    /** The first address at which the PC answers. Whoever else is at one of them can't show its certificate, and gets no key. */
    fun reach(pc: Pc): Pair<Link, JSONObject> {
        var why: IOException? = null
        for (way in (listOf(pc.url) + ways).distinct()) try {
            val link = Link(pc.copy(url = way))
            val said = link.status()
            if (way != pc.url) { prefs.edit().putString("url", way).apply(); this.pc = pc.copy(url = way) }
            return link to said
        } catch (e: Refused) {
            throw e // that is the PC
        } catch (e: IOException) {
            why = why ?: e
        }
        throw why!!
    }

    suspend fun pair(text: String) {
        val i = Invitation.read(text) ?: throw Trouble("That isn't a code from MARTIN. A code from an older MARTIN doesn't work either: update him first.")
        val phone = (Settings.Global.getString(app.contentResolver, Settings.Global.DEVICE_NAME) ?: Build.MODEL).replace(Regex("[^\\w .-]"), "").trim().take(36).ifEmpty { "Phone" }
        val token = withContext(Dispatchers.IO) {
            val link = Link(i.url, i.pin)
            // A name can be used once; the code stays good until a name is taken.
            listOf("$phone app", "$phone app 2", "$phone app 3").firstNotNullOfOrNull { name ->
                try { link.pair(i.code, name) } catch (e: Refused) { if (e.code == 400) null else throw e }
            } ?: throw Trouble("This phone is on your PC's list already. Remove it there, then scan a new code.")
        }
        prefs.edit().putString("url", i.url).putString("pin", i.pin).putString("token", token).apply()
        pc = Pc(i.url, i.pin, token)
        talk.value = Talk()
        here.value = Here.Reaching
        Stay.begin(app)
    }

    fun forget() {
        Far.stop()
        prefs.edit().remove("url").remove("ways").remove("pin").remove("token").apply()
        pc = null
        waiting = false
        talk.value = Talk()
        here.value = Here.Unpaired
        Stay.end(app)
    }

    /** Runs [work] with the PC and says what went wrong. True when it worked. */
    suspend fun with(work: (Link) -> Unit): Boolean {
        val pc = pc ?: return false
        return try {
            withContext(Dispatchers.IO) { work(Link(pc)) }
            word.value = ""
            true
        } catch (e: IOException) {
            word.value = why(e)
            false
        }
    }

    /** Gemma answers here, by choice or because the PC can't. */
    val local = MutableStateFlow(false)
    fun answers(byGemma: Boolean) { local.value = byGemma; prefs.edit().putBoolean("local", byGemma).apply() }
    fun byGemma() = Gemma.model.value == Model.Ready && (local.value || here.value != Here.Connected || talk.value.locked)

    fun ask(text: String) {
        if (byGemma()) return Gemma.ask(text)
        val said = text.trim().take(8000)
        if (said.isEmpty()) return
        waiting = true
        talk.update { it.asked(said) }
        scope.launch {
            if (!with { it.command("ask", "text" to said) }) {
                waiting = false
                talk.update { t -> if (t.turns.lastOrNull() == Turn(said)) t.copy(turns = t.turns.dropLast(1) + Turn(said, "")) else t }
            }
        }
    }

    fun stop() { scope.launch { waiting = false; with { it.command("cancel") } } }

    suspend fun give(text: String) = handed("give", text.trim().take(4000))

    suspend fun handed(action: String, text: String = "") = with { link ->
        val e = link.command("handoff", "action" to action, "text" to text)
        talk.update { it.handed(e) }
    }

    fun why(e: IOException) = when (e) {
        is Trouble -> e.message!!
        is Refused -> if (e.code == 401) "Your PC doesn't know this phone any more. Pair it again." else e.message!!
        is javax.net.ssl.SSLException -> "This isn't the PC you paired, so nothing was sent to it."
        else -> "Your PC can't be reached. Is it on? " + if (far) "And is this phone online?" else "This phone has to be in the same network."
    }
}
