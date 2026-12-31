package os.martin.phone

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.graphics.Path
import android.graphics.PixelFormat
import android.graphics.Rect
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.service.notification.NotificationListenerService
import android.view.Gravity
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.LinearLayout
import android.widget.TextView
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext

/** Sees and touches other apps. It does nothing by itself: only [Touch] uses it, while Gemma or MARTIN on the PC works on something. */
class Eyes : AccessibilityService() {
    private var over: LinearLayout? = null
    /** What is in front; the tests put something here. */
    var screen: () -> AccessibilityNodeInfo? = { rootInActiveWindow }

    override fun onServiceConnected() { now = this }
    override fun onAccessibilityEvent(e: AccessibilityEvent?) {}
    override fun onInterrupt() {}
    override fun onUnbind(i: android.content.Intent?): Boolean { away(); now = null; return super.onUnbind(i) }

    fun touch(x: Float, y: Float) = dispatchGesture(GestureDescription.Builder().addStroke(GestureDescription.StrokeDescription(Path().apply { moveTo(x, y) }, 0, 60)).build(), null, null)

    /** A small sheet over the other app: what is going on, or a question. Main thread. */
    fun show(text: String, detail: String, vararg buttons: Pair<String, () -> Unit>) {
        away()
        val d = resources.displayMetrics.density
        fun words(t: String, size: Float, color: Int) = TextView(this).apply { this.text = t; textSize = size; setTextColor(color); setPadding((6 * d).toInt(), (4 * d).toInt(), (6 * d).toInt(), (4 * d).toInt()) }
        over = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = GradientDrawable().apply { cornerRadius = 20 * d; setColor(0xFF1A1D23.toInt()); setStroke(d.toInt().coerceAtLeast(1), 0x33FFFFFF) }
            setPadding((14 * d).toInt(), (10 * d).toInt(), (14 * d).toInt(), (6 * d).toInt())
            addView(words(text, 16f, 0xFFF6F6F8.toInt()))
            if (detail.isNotEmpty()) addView(words(detail, 14f, 0xA8FFFFFF.toInt()).apply { maxLines = 4 })
            addView(LinearLayout(this@Eyes).apply {
                gravity = Gravity.END
                buttons.forEach { (label, does) -> addView(words(label, 15f, 0xFF79A8FF.toInt()).apply { minHeight = (48 * d).toInt(); gravity = Gravity.CENTER; setPadding((16 * d).toInt(), 0, (16 * d).toInt(), 0); setOnClickListener { does() } }) }
            })
        }
        val at = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL or WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON, PixelFormat.TRANSLUCENT,
        ).apply { gravity = Gravity.TOP; y = (40 * d).toInt(); horizontalMargin = 0.03f }
        getSystemService(WindowManager::class.java).addView(over, at)
    }

    fun away() { over?.let { runCatching { getSystemService(WindowManager::class.java).removeView(it) } }; over = null }

    companion object { @Volatile var now: Eyes? = null }
}

/** One line of what is on the screen. */
class Thing(val label: String, val kind: String, val node: AccessibilityNodeInfo)

/** Tapping and typing in other apps, one step at a time, with the questions that belong to it. */
class Touch(private val allow: suspend (String, String) -> Boolean, private val who: String = "Gemma", private val full: String = who, private val goes: () -> String = { "" }) {
    private val allowed = mutableSetOf<String>()
    private var things = emptyList<Thing>()
    private var app = ""

    fun begin() { allowed.clear(); things = emptyList(); app = "" }
    fun named(what: String, number: Int) = things.getOrNull(number - 1)?.let { "$what “${it.label.take(40)}”" } ?: "$what $number"

    private fun eyes() = Eyes.now ?: throw Cannot("The user hasn't allowed this. They can: in this app's settings, “Use other apps”.")

    suspend fun look(): String = withContext(Dispatchers.Main) {
        val e = eyes()
        val root = front() ?: throw Cannot("The screen can't be read right now. Try again.")
        app = root.packageName?.toString().orEmpty()
        val name = runCatching { e.packageManager.run { getApplicationLabel(getApplicationInfo(app, 0)) }.toString() }.getOrDefault(app)
        if (app == e.packageName) throw Cannot("This is MARTIN's own app. Open another app first.")
        if (OFF.any { it in app }) throw Cannot("$name is off limits: settings, installing, banks and passwords are for the user alone.")
        if (app !in allowed) { if (!allow("Let $who use $name?", "$full reads the screen there and can tap and type until this task is done. ${goes()}".trim())) throw Cannot(Hands.NO); allowed += app }
        things = read(root)
        if (things.any { it.kind == SECRET }) { things = emptyList(); throw Cannot("This screen asks for a password. The user has to do that alone.") }
        "$name shows:\n" + things.mapIndexed { i, t -> "${i + 1}. ${t.kind}: ${t.label}" }.joinToString("\n").ifEmpty { "nothing that can be read" }
    }

    /** The app in front. For a moment after a question that is still the question itself. */
    private suspend fun front(): AccessibilityNodeInfo? {
        repeat(10) { eyes().screen()?.takeIf { it.packageName?.toString() != eyes().packageName }?.let { return it }; delay(100) }
        return eyes().screen()
    }

    private fun at(number: Int) = things.getOrNull(number - 1) ?: throw Cannot("There is no number $number. Use look_at_screen first.")

    /** What is on the screen may have changed since it was looked at, and then the numbers mean something else. */
    private suspend fun same(t: Thing) {
        if (front()?.packageName?.toString() != app || !t.node.refresh()) throw Cannot("The screen has changed. Use look_at_screen again.")
    }

    suspend fun tap(number: Int): String = withContext(Dispatchers.Main) {
        val t = at(number)
        same(t)
        when (weigh(t.label, things.filter { it.kind == "button" }.map { it.label }, things.any { MONEY.containsMatchIn(it.label) })) {
            Weight.NEVER -> throw Cannot("Paying and buying are for the user alone. Tell them that everything is ready for them.")
            Weight.ASK -> if (!allow("Tap “${t.label.take(60)}”?", "$full wants to do this in the open app.")) throw Cannot(Hands.NO)
            Weight.FINE -> {}
        }
        same(t)
        val button = generateSequence(t.node) { it.parent }.take(5).firstOrNull { it.isClickable }
        if (button?.performAction(AccessibilityNodeInfo.ACTION_CLICK) != true) Rect().also { t.node.getBoundsInScreen(it) }.let { eyes().away(); eyes().touch(it.exactCenterX(), it.exactCenterY()) }
        after("Tapped.")
    }

    suspend fun type(number: Int, text: String): String = withContext(Dispatchers.Main) {
        val t = at(number)
        same(t)
        if (!t.node.isEditable) throw Cannot("Number $number isn't a field to write in.")
        if (!t.node.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, Bundle().apply { putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, text) })) throw Cannot("This field takes no text.")
        after("Written, not sent.")
    }

    suspend fun scroll(down: Boolean): String = withContext(Dispatchers.Main) {
        val root = front()
        if (root?.packageName?.toString() != app || app !in allowed) throw Cannot("Use look_at_screen first.")
        val list = all(root).filter { it.isScrollable }.maxByOrNull { Rect().also(it::getBoundsInScreen).run { width() * height() } } ?: throw Cannot("Nothing here scrolls.")
        if (!list.performAction(if (down) AccessibilityNodeInfo.ACTION_SCROLL_FORWARD else AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD)) throw Cannot("It doesn't go any further.")
        after("Scrolled.")
    }

    suspend fun back(): String = withContext(Dispatchers.Main) { eyes().performGlobalAction(AccessibilityService.GLOBAL_ACTION_BACK); after("Went back.") }

    /** Saves her a step: what it looks like now. */
    private suspend fun after(done: String): String { delay(1200); return done + " " + try { look() } catch (e: Cannot) { e.message } }

    enum class Weight { FINE, ASK, NEVER }

    companion object {
        const val SECRET = "password field"
        /** Where nobody but the person has anything to do. */
        private val OFF = listOf("com.android.settings", "permissioncontroller", "packageinstaller", "com.android.vending", "com.android.systemui", "bank", "wallet", "paypal", "nbu.paisa", "authenticator", "bitwarden", "lastpass", "onepassword", "keepass")
        private fun words(vararg w: String) = Regex(w.joinToString("|", "(?iu)(?<![\\p{L}])(", ")(?![\\p{L}])"))
        private val PAY = words("pay", "payment", "buy", "purchase", "checkout", "check out", "place (your )?order", "order now", "subscribe", "donate", "transfer", "withdraw", "bid", "bet", "kaufen", "bezahlen", "zahlen", "bestellen", "überweisen", "payer", "acheter", "commander", "pagar", "comprar", "ادفع", "دفع", "شراء", "اشتر", "تحويل", "اطلب")
        val MONEY = Regex("[$€£¥]\\s?\\d|\\d\\s?(€|£|USD|EUR|GBP|AED|SAR|EGP|QAR|KWD)")
        private val TALK = words("send", "post", "share", "reply", "senden", "envoyer", "enviar", "إرسال", "ارسال", "نشر", "مشاركة")
        private val HEAVY = words("send", "post", "publish", "share", "reply", "submit", "confirm", "accept", "agree", "allow", "ok", "yes", "continue", "delete", "remove", "discard", "clear", "block", "report", "call", "install", "uninstall", "sign out", "log out", "sign in", "log in", "join", "book", "save", "apply", "senden", "löschen", "teilen", "bestätigen", "envoyer", "supprimer", "enviar", "eliminar", "إرسال", "ارسال", "حذف", "نشر", "مشاركة", "تأكيد", "موافق", "نعم", "اتصال", "حفظ")

        /** How much a tap on [label] weighs, on a screen with these [buttons] and perhaps [prices]. What has no name, or one these lists can't know, is asked about. */
        fun weigh(label: String, buttons: List<String>, prices: Boolean = false) = when {
            PAY.containsMatchIn(label) -> Weight.NEVER
            label == NAMELESS -> Weight.ASK
            TALK.containsMatchIn(label) -> Weight.ASK
            HEAVY.containsMatchIn(label) -> if (prices || buttons.any { PAY.containsMatchIn(it) }) Weight.NEVER else Weight.ASK
            label.any { it.isLetter() && Character.UnicodeScript.of(it.code) !in listOf(Character.UnicodeScript.LATIN, Character.UnicodeScript.ARABIC, Character.UnicodeScript.COMMON) } -> Weight.ASK
            else -> Weight.FINE
        }

        const val NAMELESS = "without a name"

        private fun all(n: AccessibilityNodeInfo): Sequence<AccessibilityNodeInfo> = sequence { yield(n); for (i in 0 until n.childCount) n.getChild(i)?.let { yieldAll(all(it)) } }

        fun read(root: AccessibilityNodeInfo): List<Thing> {
            val out = mutableListOf<Thing>()
            for (n in all(root)) {
                if (!n.isVisibleToUser || out.size >= 70) continue
                if (n.isPassword) { out.add(0, Thing("hidden", SECRET, n)); continue }
                val own = (n.text ?: n.contentDescription ?: n.hintText)?.toString().orEmpty()
                // A row without words of its own is called what stands in it.
                val label = own.ifBlank { if (n.isClickable) all(n).drop(1).mapNotNull { (it.text ?: it.contentDescription)?.toString()?.takeIf(String::isNotBlank) }.take(3).joinToString(", ") else "" }.replace(Regex("\\s+"), " ").trim().take(120)
                val kind = when { n.isEditable -> "field"; n.isCheckable -> if (n.isChecked) "switch, on" else "switch, off"; n.isClickable -> "button"; else -> "text" }
                if (label.isEmpty() && kind == "text") continue
                if (kind == "text" && out.lastOrNull()?.let { label in it.label } == true) continue
                out += Thing(label.ifEmpty { if (kind == "field") "empty" else NAMELESS }, kind, n)
            }
            return out
        }
    }
}

/** The notifications, for when Gemma is asked about them. Nothing is kept. */
class Notes : NotificationListenerService() {
    override fun onListenerConnected() { now = this }
    override fun onListenerDisconnected() { now = null }

    fun lines(): String = activeNotifications.orEmpty().filter { !it.isOngoing && it.packageName != packageName }.sortedByDescending { it.postTime }.mapNotNull { n ->
        val e = n.notification.extras
        val (title, text) = listOf("android.title", "android.text").map { e.getCharSequence(it)?.toString().orEmpty().replace('\n', ' ').take(200) }
        if (title.isBlank() && text.isBlank()) null
        else runCatching { packageManager.run { getApplicationLabel(getApplicationInfo(n.packageName, 0)) } }.getOrDefault(n.packageName).toString() + ": " + hide(listOf(title, text).filter { it.isNotBlank() }.joinToString(": "))
    }.distinct().take(25).joinToString("\n")

    companion object {
        @Volatile var now: Notes? = null
        /** Codes for signing in are nobody's business but the person's. */
        fun hide(t: String) = if (Regex("(?i)code|otp|passcode|verif|bestätig|رمز|كود|تحقق").containsMatchIn(t)) t.replace(Regex("\\d[\\d -]{2,9}\\d"), "••••") else t
    }
}

/** Asks on this app's own screen, over the app that is in front, or in a notification: never on a lock screen, where anybody could answer. */
suspend fun overlaid(context: android.content.Context, q: Question) = withContext(Dispatchers.Main) {
    val eyes = Eyes.now
    if (Martin.seen) Unit
    else if (eyes != null && !context.asleep()) eyes.show(q.text, q.detail, "Don't" to { q.answer.complete(false) }, "Allow" to { q.answer.complete(true) })
    else Stay.asks(context, q)
}
