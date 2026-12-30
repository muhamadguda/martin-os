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
                val link = Link(pc)
                if (Martin.here.value != Here.Connected) Martin.here.value = Here.Reaching
                take(link.status())
                Martin.here.value = Here.Connected
                Martin.word.value = ""
                stand("Connected to your PC")
                items(link)
                link.events({ open = it }) { e ->
                    pause = 2_000L
                    take(e)
                    if (e.text("type") == "handoff") items(link)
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
        Martin.talk.update { it.take(e) }
        val now = Martin.talk.value
        when (e.text("type")) {
            "push" -> notes.notify(e.text("title").hashCode() or 0x1000, note(if (e.text("urgency") == "urgent") URGENT else SAY, e.text("title"), e.text("body")).build())
            "state" -> {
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
        private const val ANSWER = "answer"
        private const val REPLY = 2

        fun begin(context: Context) { if (Martin.pc != null) context.startForegroundService(Intent(context, Stay::class.java)) }
        fun end(context: Context) { context.stopService(Intent(context, Stay::class.java)) }
    }
}
