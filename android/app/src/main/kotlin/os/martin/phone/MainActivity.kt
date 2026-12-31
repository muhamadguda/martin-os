package os.martin.phone

import android.Manifest
import android.annotation.SuppressLint
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.BitmapFactory
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.PowerManager
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.animateContentSize
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.IOException

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        Voice.prepare(this)
        setContent {
            Look {
                val here by Martin.here.collectAsState()
                Box(Modifier.fillMaxSize().background(c.back).safeDrawingPadding().imePadding()) {
                    AnimatedContent(here == Here.Unpaired, label = "screen") { if (it) Pairing() else Conversation(here) }
                }
            }
        }
    }

    override fun onStart() { super.onStart(); Martin.seen = true; Stay.begin(this) }
    override fun onStop() { super.onStop(); Martin.seen = false; if (Voice.hearing.value) Voice.cancel(); Voice.hush() }
}

private fun android.content.Context.may(what: String) = ContextCompat.checkSelfPermission(this, what) == PackageManager.PERMISSION_GRANTED

@Composable
internal fun Pairing() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var typed by rememberSaveable { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }
    var trouble by remember { mutableStateOf("") }
    fun use(text: String) = scope.launch {
        busy = true; trouble = ""
        try { Martin.pair(text) } catch (e: IOException) { trouble = Martin.why(e) }
        busy = false
    }
    // Asked before the first word to the PC: without them it isn't reached, or he has no way to say something.
    val ask = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { given ->
        if (given[LOCAL] == false) { trouble = "Without access to devices in your network the app can't reach your PC. You can allow it in the phone's settings."; return@rememberLauncherForActivityResult }
        typed?.takeIf { it.isNotBlank() }?.let { use(it); return@rememberLauncherForActivityResult }
        fun shut() { trouble = "The scanner didn't open. You can paste the link instead."; typed = "" }
        runCatching {
            GmsBarcodeScanning.getClient(context, GmsBarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).enableAutoZoom().build()).startScan()
                .addOnSuccessListener { it.rawValue?.let(::use) }
                .addOnFailureListener { shut() }
        }.onFailure { shut() }
    }
    fun begin() = ask.launch(buildList { if (Build.VERSION.SDK_INT >= 37) add(LOCAL); if (Build.VERSION.SDK_INT >= 33) add(Manifest.permission.POST_NOTIFICATIONS) }.toTypedArray())

    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(28.dp), Arrangement.Center, Alignment.CenterHorizontally) {
        Orb(if (busy) "thinking" else "idle", 132.dp)
        Spacer(Modifier.height(20.dp))
        Words("Pair with your PC", size = 24, bold = true)
        Spacer(Modifier.height(10.dp))
        Words("On your PC, tell MARTIN \"pair a phone\". Then scan the code he shows. Both need to be in the same network.", Modifier.widthIn(max = 340.dp), color = c.dim, middle = true)
        Spacer(Modifier.height(26.dp))
        AnimatedVisibility(typed != null) {
            Column { Field(typed.orEmpty(), { typed = it }, "https://…", Modifier.widthIn(max = 340.dp)) { begin() }; Spacer(Modifier.height(12.dp)) }
        }
        Pill(if (busy) "Pairing…" else if (typed.isNullOrBlank()) "Scan the code" else "Pair", Modifier.widthIn(min = 240.dp), true, if (typed.isNullOrBlank()) R.drawable.scan else null) { if (!busy) begin() }
        Spacer(Modifier.height(10.dp))
        Box(Modifier.press { typed = if (typed == null) "" else null }.heightIn(min = 48.dp).padding(horizontal = 16.dp), Alignment.Center) { Words(if (typed == null) "Paste the link instead" else "Scan instead", size = 15, color = c.dim) }
        if (trouble.isNotEmpty()) { Spacer(Modifier.height(12.dp)); Words(trouble, Modifier.widthIn(max = 340.dp), 14, c.bad, middle = true) }
    }
}

private const val LOCAL = "android.permission.ACCESS_LOCAL_NETWORK"

@Composable
internal fun Conversation(here: Here) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val talk by Martin.talk.collectAsState()
    val word by Martin.word.collectAsState()
    val hearing by Voice.hearing.collectAsState()
    val level by Voice.level.collectAsState()
    val heard by Voice.words.collectAsState()
    var text by rememberSaveable { mutableStateOf("") }
    var more by rememberSaveable { mutableStateOf(false) }
    var consent by rememberSaveable { mutableStateOf(false) }
    val list = rememberLazyListState()
    val model by Gemma.model.collectAsState()
    val chosen by Martin.local.collectAsState()
    val tasks by Gemma.tasks.collectAsState()
    val doing by Gemma.doing.collectAsState()
    val question by Gemma.question.collectAsState()
    val far by Far.doing.collectAsState()
    val pc = here == Here.Connected && !talk.locked
    val gemma = model == Model.Ready && (chosen || !pc)
    val on = gemma || pc
    val busy = if (gemma) doing.isNotEmpty() else talk.state == "thinking" || talk.state == "speaking"
    var asks by remember { mutableStateOf<kotlinx.coroutines.CompletableDeferred<Boolean>?>(null) }
    val androids = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { asks?.complete(it) }
    androidx.compose.runtime.DisposableEffect(Unit) {
        Gemma.permit = { what -> if (!Martin.seen) false else kotlinx.coroutines.CompletableDeferred<Boolean>().also { asks = it; androids.launch(what) }.await() }
        onDispose { Gemma.permit = { false } }
    }
    BackHandler(more) { more = false }

    val microphone = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { ok ->
        if (ok) Voice.listen(context) else Martin.word.value = "MARTIN may not use the microphone. You can allow it in the phone's settings."
    }
    fun listen() {
        if (!Voice.possible(context)) Martin.word.value = "This phone has no speech recognition. Type instead."
        else if (!Voice.private(context) && !Martin.speechAllowed) consent = true
        else if (context.may(Manifest.permission.RECORD_AUDIO)) Voice.listen(context)
        else microphone.launch(Manifest.permission.RECORD_AUDIO)
    }
    fun send() { if (text.isNotBlank() && on) { Martin.ask(text); text = "" } }

    LaunchedEffect(word) { if (word.isNotEmpty()) { delay(7000); Martin.word.value = "" } }
    LaunchedEffect(talk.turns, talk.card, talk.items.size, tasks, question, gemma, far.isEmpty()) { if (list.layoutInfo.totalItemsCount > 0) list.animateScrollToItem(list.layoutInfo.totalItemsCount - 1, 100_000) }

    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().padding(start = 8.dp, end = 3.dp, top = 8.dp, bottom = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Orb(if (hearing) "listening" else if (gemma) (if (busy) "thinking" else "idle") else talk.state, 46.dp, level, !on)
            Column(Modifier.weight(1f).padding(start = 6.dp, end = 12.dp)) {
                Words(if (gemma) "Gemma" else talk.name, size = 20, bold = true)
                AnimatedContent(
                    when {
                        gemma && hearing -> "Listening"
                        gemma -> doing.ifEmpty { if (chosen) "On this phone" else if (talk.locked) "On this phone, as your PC is locked" else "On this phone, as your PC is away" }
                        here == Here.Reaching -> "Connecting to your PC…"
                        here == Here.Away -> "Your PC is away"
                        talk.locked -> "Your PC is locked"
                        hearing || talk.state == "listening" -> "Listening"
                        talk.state == "thinking" -> talk.doing.ifEmpty { "Thinking" }
                        talk.state == "speaking" -> "Speaking"
                        else -> "Ready"
                    }, label = "state",
                ) { Words(it, size = 13, color = c.dim, lines = 1) }
            }
            Round(R.drawable.more, if (more) "Close settings" else "Settings") { more = !more }
        }
        AnimatedVisibility(more) { Settings { more = false } }
        LazyColumn(Modifier.weight(1f).fillMaxWidth(), list, PaddingValues(16.dp, 8.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            if (gemma) {
                if (tasks.isEmpty()) item("hello") { Words("Ask me to set an alarm, find a number, write a message, read your notifications, or do something in another app. It all happens on this phone.", Modifier.padding(vertical = 24.dp), color = c.dim) }
                items(tasks.size, { "g$it" }) { Done(tasks[it], it == tasks.lastIndex && busy && question == null) }
                asks(question, far)
                return@LazyColumn
            }
            if (talk.turns.isEmpty() && talk.items.isEmpty()) item("empty") {
                Words(if (talk.locked) "While your PC is locked, nothing is shown here. Unlock it to talk to MARTIN." else "Ask him something, or give your PC a text or a link.", Modifier.padding(vertical = 24.dp), color = c.dim)
            }
            items(talk.turns.size, { "t$it" }) { Exchange(talk.turns[it], it == talk.turns.lastIndex && talk.state == "thinking") }
            talk.card?.let { card -> item("card") { Card(card) } }
            if (talk.jobs.isNotEmpty()) item("jobs") {
                Panel("Under way") { talk.jobs.forEach { Row(Modifier.padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) { Words(it.title, Modifier.weight(1f), 15); Words(it.status, Modifier.padding(start = 12.dp).widthIn(max = 150.dp), 13, c.dim, lines = 2); if (it.here) Small("Stop") { Far.stop(true) } } } }
            }
            if (talk.items.isNotEmpty()) item("items") {
                Panel("From your PC") {
                    talk.items.forEach { g ->
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Words(g.text, Modifier.weight(1f).padding(vertical = 8.dp), 15, lines = 4)
                            Small(if (g.link) "Open" else "Copy") {
                                if (g.link) open(context, g.text) else context.getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("MARTIN", g.text))
                            }
                            Small("Done") { scope.launch { Martin.handed("taken", g.id) } }
                        }
                    }
                }
            }
            asks(question, far)
        }
        AnimatedVisibility(word.isNotEmpty()) { Words(word, Modifier.padding(horizontal = 16.dp, vertical = 6.dp), 14, c.dim) }
        AnimatedVisibility(consent) {
            Column(Modifier.padding(16.dp, 6.dp)) {
                Panel("Speech recognition") {
                    Words("This phone can't understand speech by itself. Its speech service may send what you say to its maker, such as Google. Typing goes only to your PC.", Modifier.padding(vertical = 6.dp), 15, c.dim)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Pill("Not now") { consent = false }
                        Pill("Use it", main = true) { consent = false; Martin.speechAllowed = true; listen() }
                    }
                }
            }
        }
        if (model == Model.Ready) Row(Modifier.padding(16.dp, 2.dp), Arrangement.spacedBy(8.dp)) {
            Tab("Your PC", !gemma) { Martin.answers(false); if (!pc) Martin.word.value = "Your PC can't answer right now, so Gemma does." }
            Tab("This phone", gemma) { Martin.answers(true) }
        }
        Row(Modifier.fillMaxWidth().padding(16.dp, 6.dp, 16.dp, 12.dp), Arrangement.spacedBy(6.dp), Alignment.Bottom) {
            AnimatedVisibility(text.isNotBlank() && !hearing && !gemma) {
                Round(R.drawable.pc, "Give this text to your PC", fill = c.card, on = on) {
                    scope.launch { if (Martin.give(text)) { text = ""; Martin.word.value = "Your PC has it." } }
                }
            }
            if (hearing) Box(Modifier.weight(1f).heightIn(min = 48.dp).clip(RoundedCornerShape(24.dp)).background(c.card).padding(18.dp, 12.dp)) { Words(heard.ifEmpty { "I'm listening…" }, color = if (heard.isEmpty()) c.faint else c.text) }
            else Field(text, { text = it }, "Message ${if (gemma) "Gemma" else talk.name}", Modifier.weight(1f)) { send() }
            when {
                hearing -> { Round(R.drawable.stop, "Cancel", fill = c.card) { Voice.cancel() }; Round(R.drawable.send, "Send what I said", fill = c.accent, ink = c.onAccent) { Voice.enough() } }
                text.isNotBlank() -> Round(R.drawable.send, "Send", fill = c.accent, ink = c.onAccent, on = on) { send() }
                busy -> Round(R.drawable.stop, "Stop", fill = c.card, ink = c.text) { Voice.hush(); if (gemma) Gemma.stop() else Martin.stop() }
                else -> Round(R.drawable.mic, "Talk to MARTIN", fill = c.accent, ink = c.onAccent, on = on) { listen() }
            }
        }
    }
}

/** What is done here for the PC, and whatever needs a yes. */
private fun androidx.compose.foundation.lazy.LazyListScope.asks(question: Question?, far: String) {
    if (far.isNotEmpty() && question == null) item("far") {
        Panel("MARTIN works on this phone") { Row(verticalAlignment = Alignment.CenterVertically) { Words(far, Modifier.weight(1f), 15, lines = 2); Small("Stop") { Far.stop() } } }
    }
    question?.let { q -> item("question") {
        Panel("") {
            Words(q.text, size = 17, bold = true)
            Words(q.detail, Modifier.padding(top = 4.dp, bottom = 12.dp), 15, c.dim)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) { Pill("Don't") { q.answer.complete(false) }; Pill("Allow", main = true) { q.answer.complete(true) } }
        }
    } }
}

@Composable
private fun Field(text: String, change: (String) -> Unit, hint: String, modifier: Modifier = Modifier, done: () -> Unit) = BasicTextField(
    text, change, modifier.heightIn(min = 48.dp).clip(RoundedCornerShape(24.dp)).background(c.card).border(1.dp, c.line, RoundedCornerShape(24.dp)).padding(18.dp, 12.dp),
    textStyle = TextStyle(color = c.text, fontSize = 16.sp, lineHeight = 22.sp, textDirection = TextDirection.Content), cursorBrush = SolidColor(c.accent), maxLines = 6,
    keyboardOptions = KeyboardOptions(KeyboardCapitalization.Sentences, imeAction = ImeAction.Send), keyboardActions = KeyboardActions(onSend = { done() }),
    decorationBox = { inner -> Box(contentAlignment = Alignment.CenterStart) { if (text.isEmpty()) Words(hint, Modifier.padding(start = 3.dp), color = c.faint, lines = 1); inner() } },
)

@Composable
private fun Exchange(t: Turn, thinking: Boolean) = Column(Modifier.fillMaxWidth().animateContentSize(), Arrangement.spacedBy(10.dp)) {
    if (t.you.isNotEmpty()) Box(Modifier.fillMaxWidth().padding(start = 48.dp), Alignment.CenterEnd) {
        SelectionContainer(Modifier.clip(RoundedCornerShape(20.dp, 20.dp, 6.dp, 20.dp)).background(c.raised).padding(15.dp, 10.dp)) { Words(t.you) }
    }
    if (t.martin.isNotEmpty()) SelectionContainer { Words(t.martin, Modifier.fillMaxWidth()) }
    else if (thinking) Orb("thinking", 26.dp)
}

/** A task of Gemma's: what was asked, each step, and what she says to it. */
@Composable
private fun Done(t: Task, thinking: Boolean) = Column(Modifier.fillMaxWidth().animateContentSize(), Arrangement.spacedBy(10.dp)) {
    Box(Modifier.fillMaxWidth().padding(start = 48.dp), Alignment.CenterEnd) {
        SelectionContainer(Modifier.clip(RoundedCornerShape(20.dp, 20.dp, 6.dp, 20.dp)).background(c.raised).padding(15.dp, 10.dp)) { Words(t.you) }
    }
    if (t.did.isNotEmpty()) Column { t.did.forEach { Words(it, size = 14, color = c.dim, lines = 2) } }
    if (t.answer.isNotEmpty()) SelectionContainer { Words(t.answer, Modifier.fillMaxWidth()) } else if (thinking) Orb("thinking", 26.dp)
}

@Composable
private fun Tab(text: String, on: Boolean, action: () -> Unit) = Box(
    Modifier.press(action = action).heightIn(min = 40.dp).clip(RoundedCornerShape(20.dp)).background(if (on) c.raised else androidx.compose.ui.graphics.Color.Transparent).padding(horizontal = 16.dp), Alignment.Center,
) { Words(text, size = 14, color = if (on) c.text else c.dim, bold = on) }

@Composable
private fun Panel(title: String, content: @Composable () -> Unit) = Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(18.dp)).background(c.card).border(1.dp, c.line, RoundedCornerShape(18.dp)).padding(16.dp, 14.dp)) {
    if (title.isNotEmpty()) Words(title, Modifier.padding(bottom = 4.dp), 14, c.dim, true)
    content()
}

@Composable
private fun Small(text: String, action: () -> Unit) = Box(Modifier.press(action = action).heightIn(min = 48.dp).padding(horizontal = 10.dp), Alignment.Center) { Words(text, size = 14, color = c.accent, bold = true) }

private fun open(context: android.content.Context, link: String) {
    val uri = Uri.parse(link)
    if (uri.scheme !in listOf("https", "http")) return
    runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, uri)) }.onFailure { Martin.word.value = "No app opens this link." }
}

/** One of his answers with more in it than words. */
@Composable
private fun Card(card: JSONObject) {
    val context = LocalContext.current
    Panel("") {
        Words(card.text("title"), size = 18, bold = true)
        card.text("subtitle").takeIf { it.isNotEmpty() }?.let { Words(it, size = 14, color = c.dim) }
        card.optJSONArray("blocks").objects().forEach { b ->
            Spacer(Modifier.height(10.dp))
            when (b.text("type")) {
                "text" -> SelectionContainer { Words(b.text("text"), size = 15) }
                "sources" -> b.optJSONArray("items").objects().forEach { s ->
                    Box(Modifier.press { open(context, s.text("url")) }.heightIn(min = 44.dp), Alignment.CenterStart) { Words(s.text("title").ifEmpty { s.text("url") }, size = 15, color = c.accent, lines = 2) }
                }
                "table" -> {
                    val rows = listOf(b.optJSONArray("columns").texts()) + (0 until (b.optJSONArray("rows")?.length() ?: 0)).map { b.getJSONArray("rows").optJSONArray(it).texts() }
                    Row(Modifier.horizontalScroll(rememberScrollState()), Arrangement.spacedBy(18.dp)) {
                        for (column in 0 until rows.maxOf { it.size }) Column { rows.forEachIndexed { i, row -> Words(row.getOrElse(column) { "" }, Modifier.widthIn(max = 220.dp).padding(vertical = 5.dp), 14, if (i == 0) c.dim else c.text, i == 0, 1) } }
                    }
                }
                "image" -> {
                    val src = b.text("src")
                    val picture by produceState<ImageBitmap?>(null, src) {
                        val pc = Martin.pc
                        if (pc != null && src.startsWith("/api/image?")) value = withContext(Dispatchers.IO) { runCatching { Link(pc).image(src).let { BitmapFactory.decodeByteArray(it, 0, it.size) }?.asImageBitmap() }.getOrNull() }
                    }
                    picture?.let { androidx.compose.foundation.Image(it, b.text("caption"), Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)), contentScale = androidx.compose.ui.layout.ContentScale.FillWidth) }
                    b.text("caption").takeIf { it.isNotEmpty() }?.let { Words(it, Modifier.padding(top = 4.dp), 13, c.dim) }
                }
            }
        }
    }
}

@SuppressLint("BatteryLife") // the line to the PC is what this app is for, and it isn't sold in a store
@Composable
private fun Settings(close: () -> Unit) {
    val context = LocalContext.current
    val aloud by Martin.aloud.collectAsState()
    var sure by remember { mutableStateOf(false) }
    var gone by remember { mutableStateOf(false) }
    // What Android allows is changed in its settings, so it is looked at again on the way back.
    var notes by remember { mutableStateOf(false) }
    var eyes by remember { mutableStateOf(false) }
    androidx.lifecycle.compose.LifecycleResumeEffect(Unit) { notes = Notes.now != null; eyes = Eyes.now != null; onPauseOrDispose {} }
    val model by Gemma.model.collectAsState()
    val free = context.getSystemService(PowerManager::class.java).isIgnoringBatteryOptimizations(context.packageName)
    Column(Modifier.heightIn(max = 520.dp).verticalScroll(rememberScrollState()).padding(16.dp, 4.dp), Arrangement.spacedBy(10.dp)) {
        Panel("Gemma on this phone") {
            when (val m = model) {
                Model.None -> Choice("Get Gemma", "2.5 GB, over Wi-Fi, once. Then this phone can answer and do things by itself.") { Gemma.load() }
                is Model.Failed -> Choice("Get Gemma", m.why, c.bad) { Gemma.load() }
                is Model.Coming -> Choice("Getting Gemma: ${(m.share * 100).toInt()} %", if (m.waits) "Waiting for Wi-Fi. Tap to stop." else "You can close the app. Tap to stop.") { Gemma.remove() }
                Model.Checking -> Choice("Checking Gemma", "This takes a few seconds.") {}
                Model.Ready -> Choice(if (gone) "Tap again to delete Gemma" else "Delete Gemma", "Frees 2.5 GB", if (gone) c.bad else c.text) { if (gone) { gone = false; Gemma.remove() } else gone = true }
            }
        }
        Panel("For MARTIN on your PC, and Gemma") {
            val ways = "If Android refuses: App info, the three dots, “Allow restricted settings”."
            Choice("Use other apps", if (eyes) "Allowed. You are asked for each app." else "Not allowed yet. $ways") { context.startActivity(Hands.settings(Hands.TOUCH)) }
            Choice("Read notifications", if (notes) "Allowed. You are asked each time." else "Not allowed yet. $ways") { context.startActivity(Hands.settings(Hands.NOTES)) }
        }
        Panel("") {
            Choice("Read answers aloud", if (aloud) "On" else "Only when you asked by voice") { Martin.readAloud(!aloud) }
            Choice("Reach me when the app is closed", if (free) "Allowed" else "Android may cut the line to save power. Tap to allow it.") {
                if (!free) context.startActivity(Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + context.packageName)))
            }
            Choice("Away from home", if (Martin.far) "Your PC is reached through Tailscale, while that is on here too. Tap to open it." else "Works once Tailscale is on your PC and on this phone. Tap to get it.") {
                val app = "com.tailscale.ipn"
                context.packageManager.getLaunchIntentForPackage(app)?.let(context::startActivity) ?: open(context, "https://play.google.com/store/apps/details?id=$app")
            }
            Choice("Notifications", "What MARTIN may show, and how loud") { context.startActivity(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, context.packageName)) }
            Choice(if (sure) "Tap again to unpair" else "Unpair from this PC", Martin.pc?.url?.removePrefix("https://").orEmpty(), if (sure) c.bad else c.text) { if (sure) { close(); Martin.forget() } else sure = true }
        }
    }
}

@Composable
private fun Choice(title: String, text: String, color: Color = c.text, action: () -> Unit) = Column(Modifier.fillMaxWidth().press(action = action).padding(vertical = 9.dp)) {
    Words(title, size = 16, color = color)
    Words(text, size = 13, color = c.dim)
}
