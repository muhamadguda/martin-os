package os.martin.phone

import android.app.Notification
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.RemoteInput
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.drawable.Icon
import android.net.ConnectivityManager
import android.net.Network
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import org.json.JSONObject
import java.io.IOException
import javax.net.ssl.HttpsURLConnection

/** Holds the line to the PC, so that MARTIN can say something while the app is closed. */
class Stay : Service() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val wake = Channel<Unit>(Channel.CONFLATED)
    private var line: Job? = null
    @Volatile private var open: HttpsURLConnection? = null
    private val notes by lazy { getSystemService(NotificationManager::class.java) }

    private val network = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(network: Network) { wake.trySend(Unit) }
        override fun onLost(network: Network) { open?.disconnect() }
    }

    override fun onBind(intent: Intent?) = null

    override fun onCreate() {
        super.onCreate()
        startForeground(1, standing("Connecting to your PC"), ServiceInfo.FOREGROUND_SERVICE_TYPE_REMOTE_MESSAGING)
        getSystemService(ConnectivityManager::class.java).registerDefaultNetworkCallback(network)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, id: Int): Int {
        intent?.let { RemoteInput.getResultsFromIntent(it)?.getCharSequence(ANSWER) }?.let { said ->
            Martin.ask(said.toString())
            notes.notify(REPLY, note(SAY, "You", said.toString()).setTimeoutAfter(1500).build()) // ends the spinner of the reply field
        }
        when (intent?.getStringExtra(TAP)) {
            "stop" -> { Far.stop(); Gemma.stop() }
            // Only the question the notification was made for: another may have come since.
            "yes", "no" -> Gemma.question.value?.takeIf { System.identityHashCode(it) == intent.getIntExtra("which", 0) }?.answer?.complete(intent.getStringExtra(TAP) == "yes")
        }
        if (Martin.pc == null) { stopSelf(); return START_NOT_STICKY }
        if (line?.isActive != true) line = scope.launch { hold() } else wake.trySend(Unit)
        return START_STICKY
    }

    override fun onDestroy() {
        getSystemService(ConnectivityManager::class.java).unregisterNetworkCallback(network)
        scope.cancel()
        open?.let { c -> Thread { c.disconnect() }.start() }
        super.onDestroy()
    }

    private suspend fun hold() {
        var pause = 2_000L
        while (scope.isActive) {
            val pc = Martin.pc ?: return
            try {
                if (Martin.here.value != Here.Connected) Martin.here.value = Here.Reaching
                val (link, said) = Martin.reach(pc)
                take(said)
                Martin.here.value = Here.Connected
                Martin.word.value = ""
                stand("Connected to your PC")
                items(link)
                Far.pull()
                link.events({ open = it }) { e ->
                    pause = 2_000L
                    if (e.text("type") == "at") { Martin.ways = e.optJSONArray("at").texts(); return@events }
                    take(e)
                    if (e.text("type") == "handoff") items(link)
                    if (e.text("type") == "hands") Far.pull()
                }
                continue // the PC ends a line after a quarter of an hour
            } catch (e: Refused) {
                if (e.code == 401) {
                    Martin.here.value = Here.Away
                    Martin.word.value = Martin.why(e)
                    stand("Pair this phone again")
                    return
                }
            } catch (e: javax.net.ssl.SSLException) {
                Martin.word.value = Martin.why(e)
            } catch (e: IOException) {
                // away: the header says so
            } catch (e: org.json.JSONException) {
                // half a line, cut off
            } finally {
                open = null
            }
            Martin.here.value = Here.Away
            stand("Your PC is away")
            // Quick at first, then every five minutes; a network that comes back, or the app being opened, asks at once.
            if (withTimeoutOrNull(pause) { wake.receive() } != null) pause = 2_000L else pause = (pause * 2).coerceAtMost(300_000L)
        }
    }

    private fun items(link: Link) {
        try {
            val e = link.command("handoff", "action" to "list")
            Martin.talk.update { it.handed(e) }
        } catch (_: Refused) {
            // locked: it comes with the next one
        }
    }

    private fun take(e: JSONObject) {
        val before = Martin.talk.value.state
        val locked = Martin.talk.value.locked
        Martin.talk.update { it.take(e) }
        val now = Martin.talk.value
        when (e.text("type")) {
            "push" -> notes.notify(e.text("title").hashCode() or 0x1000, note(if (e.text("urgency") == "urgent") URGENT else SAY, e.text("title"), e.text("body")).build())
            "state" -> {
                if (locked && !now.locked) Far.pull() // what waited for the PC to be unlocked
                val answer = now.turns.lastOrNull()?.martin.orEmpty()
                if (Martin.waiting && before != "idle" && now.state == "idle" && answer.isNotEmpty()) {
                    Martin.waiting = false
                    if (Martin.seen) Martin.scope.launch { Voice.answer(answer) }
                    else notes.notify(REPLY, note(SAY, now.name, answer).addAction(answerField()).build())
                }
            }
        }
    }

    private fun screen() = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)

    private fun answerField(): Notification.Action {
        val to = PendingIntent.getService(this, 1, Intent(this, Stay::class.java), PendingIntent.FLAG_MUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        return Notification.Action.Builder(Icon.createWithResource(this, R.drawable.send), "Reply", to)
            .addRemoteInput(RemoteInput.Builder(ANSWER).setLabel("Say something to MARTIN").build()).setAllowGeneratedReplies(false).build()
    }

    private fun note(channel: String, title: String, text: String) = Notification.Builder(this, channel)
        .setSmallIcon(R.drawable.small).setContentTitle(title).setContentText(text).setStyle(Notification.BigTextStyle().bigText(text))
        .setContentIntent(screen()).setAutoCancel(true).setVisibility(Notification.VISIBILITY_PRIVATE)

    private fun standing(text: String) = note(QUIET, text, "").setOngoing(true).setAutoCancel(false).build()
    private fun stand(text: String) { if (scope.isActive) notes.notify(1, standing(text)) }

    companion object {
        const val QUIET = "stay"
        const val SAY = "say"
        const val URGENT = "urgent"
        const val WORK = "work"
        const val ASK = "ask"
        private const val TAP = "tap"
        private const val ANSWER = "answer"
        private const val REPLY = 2

        /** For what Gemma has to say while the app is closed. */
        fun say(context: Context, title: String, text: String, id: Int = 3) = context.getSystemService(NotificationManager::class.java).notify(
            id, Notification.Builder(context, SAY).setSmallIcon(R.drawable.small).setContentTitle(title).setContentText(text).setStyle(Notification.BigTextStyle().bigText(text)).setAutoCancel(true).setVisibility(Notification.VISIBILITY_PRIVATE)
                .setContentIntent(PendingIntent.getActivity(context, 0, Intent(context, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)).build(),
        )
        fun unsay(context: Context) = context.getSystemService(NotificationManager::class.java).cancel(6)

        private fun tap(context: Context, what: String, label: String, which: Int = 0) = Notification.Action.Builder(
            Icon.createWithResource(context, R.drawable.small), label,
            PendingIntent.getService(context, what.hashCode(), Intent(context, Stay::class.java).putExtra(TAP, what).putExtra("which", which), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT),
        ).apply { if (android.os.Build.VERSION.SDK_INT >= 31) setAuthenticationRequired(what == "yes") }.build()

        private fun line(context: Context, channel: String, title: String, text: String) = Notification.Builder(context, channel).setSmallIcon(R.drawable.small).setContentTitle(title).setContentText(text)
            .setStyle(Notification.BigTextStyle().bigText(text)).setVisibility(Notification.VISIBILITY_PRIVATE).setContentIntent(PendingIntent.getActivity(context, 0, Intent(context, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE))

        /** What is done on this phone right now, with a way to stop it. */
        fun works(context: Context, text: String) = context.getSystemService(NotificationManager::class.java).let {
            if (text.isEmpty()) it.cancel(4) else it.notify(4, line(context, WORK, "MARTIN works on this phone", text).setOngoing(true).setOnlyAlertOnce(true).addAction(tap(context, "stop", "Stop")).build())
        }

        /** A question while no screen of ours can ask it. "Allow" wants the phone unlocked. */
        fun asks(context: Context, q: Question?) = context.getSystemService(NotificationManager::class.java).let {
            if (q == null) it.cancel(5) else System.identityHashCode(q).let { which -> it.notify(5, line(context, ASK, q.text, q.detail).addAction(tap(context, "no", "Don't", which)).addAction(tap(context, "yes", "Allow", which)).build()) }
        }
        fun begin(context: Context) { if (Martin.pc != null) context.startForegroundService(Intent(context, Stay::class.java)) }
        fun end(context: Context) { context.stopService(Intent(context, Stay::class.java)) }
    }
}
