package os.martin.phone

import android.Manifest
import android.app.SearchManager
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.media.AudioManager
import android.net.Uri
import android.os.BatteryManager
import android.provider.AlarmClock
import android.provider.CalendarContract
import android.provider.ContactsContract
import android.provider.Settings
import android.view.KeyEvent
import kotlinx.coroutines.delay
import kotlinx.coroutines.withTimeoutOrNull
import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter

/** One thing that can be done here. [about] is written for Gemma, [says] for the person who reads along. */
class Hand(val name: String, val about: String, val takes: Map<String, String> = emptyMap(), val optional: Set<String> = emptySet(), val says: (JSONObject) -> String, val does: suspend (JSONObject) -> String) {
    fun schema() = JSONObject().put("name", name).put("description", about).put(
        "parameters",
        JSONObject().put("type", "object").put("properties", JSONObject(takes.mapValues { (_, v) -> JSONObject().put("type", v.substringBefore(":")).put("description", v.substringAfter(":")) }))
            .put("required", JSONArray((takes.keys - optional).toList())),
    ).toString()
}

/** What she can't do, said so that she can pass it on. */
class Cannot(text: String) : Exception(text)

/**
 * Everything Gemma, and MARTIN on the PC, can do on this phone. A message, a call, or an event only opens the app that does it,
 * filled in: the last tap is the person's. [allow] asks them, [permit] asks Android's own question, [ready] waits for a screen
 * that is off or locked. [goes] says where it goes what is read here, when it leaves the phone.
 */
class Hands(
    private val context: Context, private val allow: suspend (String, String) -> Boolean, private val permit: suspend (String) -> Boolean, private val pc: suspend (String) -> String,
    who: String = "Gemma", full: String = who, private val goes: () -> String = { "" }, private val ready: suspend (String) -> Unit = {},
) {
    /** She has read something others wrote. As long as she remembers it, nothing leaves the phone without a question. */
    var read = false
    private val touch = Touch(allow, who, full, goes)
    private val leave = mutableSetOf<String>()

    fun begin() { touch.begin(); leave.clear() }

    val all = listOf(
        Hand("open_app", "Open an app on this phone.", mapOf("name" to "string:The app's name, such as Maps"), says = { "Open ${it.text("name")}" }) { open(it.text("name")) },
        Hand("web_search", "Search the web in the browser. The results are shown to the user, not to you.", mapOf("query" to "string:What to search for"), says = { "Search for “${it.text("query")}”" }) {
            leaves("Search the web?", it.text("query"))
            start(Intent(Intent.ACTION_WEB_SEARCH).putExtra(SearchManager.QUERY, it.text("query")), "No app here searches the web."); "The results are on screen."
        },
        Hand("open_link", "Open a web address in the browser.", mapOf("url" to "string:The full address, starting with https://"), says = { "Open ${it.text("url")}" }) {
            val uri = Uri.parse(it.text("url"))
            if (uri.scheme !in listOf("https", "http")) throw Cannot("Only addresses that start with https:// can be opened.")
            leaves("Open this address?", it.text("url"))
            start(Intent(Intent.ACTION_VIEW, uri), "No app opens this address."); "It is open."
        },
        Hand("set_alarm", "Set an alarm.", mapOf("hour" to "integer:0 to 23", "minute" to "integer:0 to 59", "label" to "string:What it is for"), setOf("label"), { "Set an alarm for %02d:%02d".format(it.optInt("hour"), it.optInt("minute")) }) {
            val (h, m) = it.optInt("hour", -1) to it.optInt("minute", 0)
            if (h !in 0..23 || m !in 0..59) throw Cannot("That isn't a time of day.")
            start(Intent(AlarmClock.ACTION_SET_ALARM).putExtra(AlarmClock.EXTRA_HOUR, h).putExtra(AlarmClock.EXTRA_MINUTES, m).putExtra(AlarmClock.EXTRA_MESSAGE, it.text("label")).putExtra(AlarmClock.EXTRA_SKIP_UI, true), "This phone has no clock app that takes alarms.")
            "The clock app was asked for an alarm at %02d:%02d.".format(h, m)
        },
        Hand("set_timer", "Start a timer.", mapOf("seconds" to "integer:How long, in seconds", "label" to "string:What it is for"), setOf("label"), { "Start a timer for ${span(it.optInt("seconds"))}" }) {
            val s = it.optInt("seconds")
            if (s !in 1..86400) throw Cannot("A timer can run from one second to a day.")
            start(Intent(AlarmClock.ACTION_SET_TIMER).putExtra(AlarmClock.EXTRA_LENGTH, s).putExtra(AlarmClock.EXTRA_MESSAGE, it.text("label")).putExtra(AlarmClock.EXTRA_SKIP_UI, true), "This phone has no clock app that takes timers.")
            "The clock app was asked for a timer of ${span(s)}."
        },
        Hand("read_calendar", "Read the user's appointments.", mapOf("days" to "integer:How many days from now, 1 to 31"), says = { "Look at the calendar" }) { calendar(it.optInt("days", 1).coerceIn(1, 31)) },
        Hand("add_event", "Open a new calendar entry, filled in. The user saves it.", mapOf("title" to "string:What it is", "start" to "string:Local date and time like 2027-01-31T14:30", "minutes" to "integer:How long", "place" to "string:Where"), setOf("minutes", "place"), { "Prepare “${it.text("title")}” for the calendar" }) {
            val from = runCatching { LocalDateTime.parse(it.text("start").take(16)) }.getOrElse { throw Cannot("The start has to look like 2027-01-31T14:30.") }.atZone(ZoneId.systemDefault()).toInstant().toEpochMilli()
            start(
                Intent(Intent.ACTION_INSERT, CalendarContract.Events.CONTENT_URI).putExtra(CalendarContract.Events.TITLE, it.text("title")).putExtra(CalendarContract.Events.EVENT_LOCATION, it.text("place"))
                    .putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, from).putExtra(CalendarContract.EXTRA_EVENT_END_TIME, from + it.optInt("minutes", 60).coerceIn(1, 10080) * 60_000L),
                "This phone has no calendar app.",
            )
            "The entry is open and filled in. It is NOT saved yet: the user has to tap Save."
        },
        Hand("find_contact", "Find somebody's phone number and mail address.", mapOf("name" to "string:Their name"), says = { "Look up ${it.text("name")}" }) { contact(it.text("name")) },
        Hand("write_message", "Open a new text message or mail, filled in. The user sends it.", mapOf("to" to "string:A phone number or a mail address", "text" to "string:The message", "subject" to "string:For a mail"), setOf("subject"), { "Prepare a message to ${it.text("to")}" }) {
            val mail = "@" in it.text("to")
            start(
                Intent(Intent.ACTION_SENDTO, Uri.fromParts(if (mail) "mailto" else "smsto", it.text("to"), null)).putExtra("sms_body", it.text("text")).putExtra(Intent.EXTRA_TEXT, it.text("text")).putExtra(Intent.EXTRA_SUBJECT, it.text("subject")),
                if (mail) "This phone has no mail app." else "This phone has no app for text messages.",
            )
            "The message is open and filled in. It is NOT sent yet: the user has to tap Send."
        },
        Hand("call", "Open the phone app with a number. The user starts the call.", mapOf("number" to "string:The phone number"), says = { "Get ${it.text("number")} ready to call" }) {
            start(Intent(Intent.ACTION_DIAL, Uri.fromParts("tel", it.text("number"), null)), "This device can't call."); "The number is entered. The user has to tap Call."
        },
        Hand("show_on_map", "Show a place or the way to it.", mapOf("place" to "string:A place or an address"), says = { "Show ${it.text("place")} on the map" }) {
            leaves("Look this up on the map?", it.text("place"))
            start(Intent(Intent.ACTION_VIEW, Uri.parse("geo:0,0?q=" + Uri.encode(it.text("place")))), "This phone has no app for maps."); "It is on the map."
        },
        Hand("music", "Control what is playing.", mapOf("action" to "string:play, pause, next or previous"), says = { "Music: ${it.text("action")}" }) {
            val key = mapOf("play" to KeyEvent.KEYCODE_MEDIA_PLAY, "pause" to KeyEvent.KEYCODE_MEDIA_PAUSE, "next" to KeyEvent.KEYCODE_MEDIA_NEXT, "previous" to KeyEvent.KEYCODE_MEDIA_PREVIOUS)[it.text("action").lowercase()] ?: throw Cannot("It can play, pause, go to the next or the previous one.")
            val a = context.getSystemService(AudioManager::class.java)
            a.dispatchMediaKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, key)); a.dispatchMediaKeyEvent(KeyEvent(KeyEvent.ACTION_UP, key)); "Done."
        },
        Hand("volume", "Set how loud music and videos are.", mapOf("percent" to "integer:0 to 100"), says = { "Set the volume to ${it.optInt("percent")} %" }) {
            val a = context.getSystemService(AudioManager::class.java); val p = it.optInt("percent", -1)
            if (p !in 0..100) throw Cannot("It goes from 0 to 100.")
            a.setStreamVolume(AudioManager.STREAM_MUSIC, (a.getStreamMaxVolume(AudioManager.STREAM_MUSIC) * p + 50) / 100, 0); "The volume is $p percent."
        },
        Hand("flashlight", "Switch the flashlight on or off.", mapOf("on" to "boolean:true for on"), says = { if (it.optBoolean("on")) "Flashlight on" else "Flashlight off" }) {
            val m = context.getSystemService(CameraManager::class.java)
            val lamp = m.cameraIdList.firstOrNull { id -> m.getCameraCharacteristics(id).get(CameraCharacteristics.FLASH_INFO_AVAILABLE) == true } ?: throw Cannot("This phone has no flashlight.")
            m.setTorchMode(lamp, it.optBoolean("on")); if (it.optBoolean("on")) "It is on." else "It is off."
        },
        Hand("copy", "Put a text on the phone's clipboard.", mapOf("text" to "string:The text"), says = { "Copy a text" }) {
            context.getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("MARTIN", it.text("text"))); "It is copied."
        },
        Hand("phone_state", "Battery, volume and whether the PC can be reached.", says = { "Check the phone" }) {
            val b = context.getSystemService(BatteryManager::class.java); val a = context.getSystemService(AudioManager::class.java)
            "Battery ${b.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)} percent${if (b.isCharging) ", charging" else ""}. Volume ${a.getStreamVolume(AudioManager.STREAM_MUSIC) * 100 / a.getStreamMaxVolume(AudioManager.STREAM_MUSIC).coerceAtLeast(1)} percent. The PC is ${if (Martin.here.value == Here.Connected) "connected" else "away"}."
        },
        Hand("read_notifications", "Read the notifications on this phone.", says = { "Read the notifications" }) {
            val shown = Notes.now ?: throw Cannot("The user hasn't allowed this. They can: in this app's settings, “Read notifications”.")
            if (!allow("Read your notifications?", goes().ifEmpty { "They stay on this phone." })) throw Cannot(NO)
            read = true
            shown.lines().ifEmpty { "There are none." }
        },
        Hand("look_at_screen", "See the app that is open: its texts and buttons, each with a number for tap and type_text. Look again after every step.", says = { "Look at the screen" }) { read = true; touch.look() },
        Hand("tap", "Tap something you saw with look_at_screen.", mapOf("number" to "integer:Its number"), says = { touch.named("Tap", it.optInt("number")) }) { touch.tap(it.optInt("number", -1)) },
        Hand("type_text", "Write into a field you saw with look_at_screen.", mapOf("number" to "integer:Its number", "text" to "string:What to write"), says = { "Write “${it.text("text").take(40)}”" }) { touch.type(it.optInt("number", -1), it.text("text")) },
        Hand("scroll", "Scroll the open app.", mapOf("direction" to "string:down or up"), says = { "Scroll ${it.text("direction")}" }) { touch.scroll(it.text("direction") != "up") },
        Hand("go_back", "Go back one screen.", says = { "Go back" }) { touch.back() },
        Hand("ask_pc", "Hand something over to MARTIN on the user's PC. He knows their files, mail, memory and the web, and is much cleverer than you.", mapOf("request" to "string:What he should do or answer"), says = { "Ask the PC" }) {
            leaves("Hand this to your PC?", it.text("request")); pc(it.text("request"))
        },
    )

    suspend fun use(name: String, with: JSONObject): String {
        val hand = all.find { it.name == name } ?: return "There is no tool called $name."
        val lacks = hand.takes.keys - hand.optional - with.keys().asSequence().toSet()
        if (lacks.isNotEmpty()) return "Missing: ${lacks.joinToString()}."
        return try { if (name in SCREEN) ready(says(name, with)); hand.does(with) } catch (e: Cannot) { "It didn't work: ${e.message}" } catch (e: SecurityException) { "It didn't work: Android doesn't allow it." }
    }

    fun says(name: String, with: JSONObject) = runCatching { all.find { it.name == name }?.says?.invoke(with) }.getOrNull() ?: name

    private suspend fun leaves(question: String, what: String) { if (read && !allow(question, what)) throw Cannot(NO) }

    private fun start(i: Intent, none: String) {
        // While another app is in front, only the service Android itself started may open something.
        val from = Eyes.now ?: context.takeIf { Martin.seen } ?: throw Cannot("Android lets MARTIN open something only while MARTIN is on the screen, or when “Use other apps” is allowed in this app's settings.")
        try { from.startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) } catch (_: android.content.ActivityNotFoundException) { throw Cannot(none) }
    }

    private fun open(name: String): String {
        val pm = context.packageManager
        val apps = pm.queryIntentActivities(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0).associate { it.loadLabel(pm).toString() to it.activityInfo.packageName }
        val hit = apps.keys.find { it.equals(name, true) } ?: apps.keys.filter { it.contains(name, true) || name.contains(it, true) }.minByOrNull { it.length } ?: throw Cannot("There is no app called $name on this phone.")
        start(pm.getLaunchIntentForPackage(apps.getValue(hit)) ?: throw Cannot("$hit can't be opened."), "$hit can't be opened.")
        return "$hit is open."
    }

    /** What leaves the phone needs a yes of its own, once for a task. */
    private suspend fun may(what: String, why: String, question: String) {
        if (goes().isNotEmpty() && question !in leave) { if (!allow(question, goes())) throw Cannot(NO); leave += question }
        if (context.checkSelfPermission(what) != PackageManager.PERMISSION_GRANTED && !permit(what)) throw Cannot(if (Martin.seen) why else "Android asks for this only while the MARTIN app is open on the phone. Ask the user to open it, then try again.")
    }

    private suspend fun contact(name: String): String {
        may(Manifest.permission.READ_CONTACTS, "The user didn't allow looking at the contacts.", "Let MARTIN look at your contacts?")
        val found = linkedMapOf<String, MutableList<String>>()
        for ((table, value) in listOf(ContactsContract.CommonDataKinds.Phone.CONTENT_URI to ContactsContract.CommonDataKinds.Phone.NUMBER, ContactsContract.CommonDataKinds.Email.CONTENT_URI to ContactsContract.CommonDataKinds.Email.ADDRESS))
            context.contentResolver.query(table, arrayOf(ContactsContract.Contacts.DISPLAY_NAME, value), "${ContactsContract.Contacts.DISPLAY_NAME} LIKE ?", arrayOf("%$name%"), null)?.use { c ->
                while (c.moveToNext() && found.size < 6) found.getOrPut(c.getString(0) ?: continue) { mutableListOf() }.let { v -> c.getString(1)?.let { x -> if (x !in v) v += x } }
            }
        return if (found.isEmpty()) "Nobody called $name is in the contacts." else found.entries.joinToString("\n") { "${it.key}: ${it.value.joinToString()}" }
    }

    private suspend fun calendar(days: Int): String {
        may(Manifest.permission.READ_CALENDAR, "The user didn't allow looking at the calendar.", "Let MARTIN look at your calendar?")
        read = true // an invitation can come from anybody
        val from = System.currentTimeMillis(); val at = DateTimeFormatter.ofPattern("EEE d MMM HH:mm"); val out = mutableListOf<String>()
        val span = CalendarContract.Instances.CONTENT_URI.buildUpon().appendPath("$from").appendPath("${from + days * 86_400_000L}").build()
        context.contentResolver.query(span, arrayOf(CalendarContract.Instances.TITLE, CalendarContract.Instances.BEGIN, CalendarContract.Instances.ALL_DAY, CalendarContract.Instances.EVENT_LOCATION), null, null, CalendarContract.Instances.BEGIN)?.use { c ->
            while (c.moveToNext() && out.size < 30) {
                val t = java.time.Instant.ofEpochMilli(c.getLong(1)).atZone(if (c.getInt(2) == 1) ZoneId.of("UTC") else ZoneId.systemDefault())
                out += (if (c.getInt(2) == 1) t.format(DateTimeFormatter.ofPattern("EEE d MMM")) + ", all day" else t.format(at)) + ": " + (c.getString(0) ?: "Untitled") + (c.getString(3)?.takeIf { it.isNotBlank() }?.let { ", $it" } ?: "")
            }
        }
        return out.joinToString("\n").ifEmpty { "Nothing is planned." }
    }

    companion object {
        const val NO = "The user said no. Don't try it another way."
        /** These need a screen that is on and unlocked. */
        val SCREEN = setOf("open_app", "look_at_screen", "tap", "type_text", "scroll", "go_back", "open_link", "web_search", "show_on_map", "add_event", "write_message", "call")
        /** What these answer was written by others. */
        val READS = setOf("look_at_screen", "tap", "type_text", "scroll", "go_back", "read_calendar", "read_notifications")

        /** Asks the person to unlock and waits for it. False when they didn't within [limit]. */
        suspend fun unlocked(context: Context, who: String, what: String, limit: Long): Boolean {
            if (!context.asleep()) return true
            Stay.say(context, "Unlock your phone for $who", "Then this goes on: $what", 6)
            val yes = withTimeoutOrNull(limit) { while (context.asleep()) delay(1000); true } ?: false
            Stay.unsay(context)
            return yes
        }
        fun span(s: Int) = listOfNotNull((s / 3600).takeIf { it > 0 }?.let { "$it h" }, (s % 3600 / 60).takeIf { it > 0 }?.let { "$it min" }, (s % 60).takeIf { it > 0 }?.let { "$it s" }).joinToString(" ")
        fun settings(what: String) = Intent(what).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        const val NOTES = Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS
        const val TOUCH = Settings.ACTION_ACCESSIBILITY_SETTINGS
    }
}
