package os.martin.phone

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlin.random.Random

/** The colours of Smooth, on solid ground instead of glass. */
class Colors(val back: Color, val card: Color, val raised: Color, val text: Color, val dim: Color, val faint: Color, val line: Color, val accent: Color, val onAccent: Color, val bad: Color)

private val Dark = Colors(Color(0xFF101216), Color(0xFF1A1D23), Color(0xFF282C34), Color(0xFFF6F6F8), Color(0xA8FFFFFF), Color(0x6BFFFFFF), Color(0x17FFFFFF), Color(0xFF79A8FF), Color(0xFF101014), Color(0xFFF87171))
private val Light = Colors(Color(0xFFF2F3F6), Color(0xFFFFFFFF), Color(0xFFE6E8ED), Color(0xFF16161A), Color(0x9E000000), Color(0x80000000), Color(0x14000000), Color(0xFF2F6FDE), Color(0xFFFFFFFF), Color(0xFFDC2626))
val LocalColors = staticCompositionLocalOf { Dark }
val c: Colors @Composable get() = LocalColors.current

@Composable
fun Look(content: @Composable () -> Unit) = CompositionLocalProvider(LocalColors provides if (isSystemInDarkTheme()) Dark else Light, content = content)

@Composable
fun Words(text: String, modifier: Modifier = Modifier, size: Int = 16, color: Color = c.text, bold: Boolean = false, lines: Int = Int.MAX_VALUE, middle: Boolean = false) = BasicText(
    text, modifier, maxLines = lines, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis,
    style = TextStyle(color = color, fontSize = size.sp, lineHeight = (size * 1.42f).sp, fontWeight = if (bold) FontWeight.SemiBold else FontWeight.Normal, textDirection = TextDirection.Content, textAlign = if (middle) TextAlign.Center else TextAlign.Start),
)

/** Everything that can be pressed gives way a little and is felt. */
@Composable
fun Modifier.press(label: String? = null, on: Boolean = true, action: () -> Unit): Modifier {
    val source = remember { MutableInteractionSource() }
    val down by source.collectIsPressedAsState()
    val size by animateFloatAsState(if (down) 0.95f else 1f, spring(0.6f, Spring.StiffnessMedium), label = "press")
    val feel = LocalHapticFeedback.current
    return scale(size).let { if (label != null) it.semantics { contentDescription = label } else it }
        .clickable(source, null, enabled = on, role = Role.Button) { feel.performHapticFeedback(HapticFeedbackType.ContextClick); action() }
}

@Composable
fun Picture(id: Int, color: Color = c.text, size: Dp = 22.dp) =
    androidx.compose.foundation.Image(painterResource(id), null, Modifier.size(size), colorFilter = ColorFilter.tint(color))

@Composable
fun Round(id: Int, label: String, modifier: Modifier = Modifier, fill: Color = Color.Transparent, ink: Color = c.dim, on: Boolean = true, action: () -> Unit) =
    Box(modifier.press(label, on, action).size(48.dp).clip(CircleShape).background(if (on || fill == Color.Transparent) fill else c.raised), Alignment.Center) { Picture(id, if (on) ink else c.faint) }

@Composable
fun Pill(text: String, modifier: Modifier = Modifier, main: Boolean = false, picture: Int? = null, action: () -> Unit) {
    val shape = RoundedCornerShape(16.dp)
    Row(
        modifier.press(action = action).clip(shape).background(if (main) c.accent else c.card).border(1.dp, if (main) Color.Transparent else c.line, shape)
            .defaultMinSize(minHeight = 48.dp).padding(horizontal = 18.dp),
        androidx.compose.foundation.layout.Arrangement.Center, Alignment.CenterVertically,
    ) {
        val ink = if (main) c.onAccent else c.text
        if (picture != null) { Picture(picture, ink, 20.dp); Box(Modifier.size(10.dp)) }
        Words(text, size = 15, color = ink, bold = main)
    }
}

/**
 * MARTIN's orb, as in Smooth: a ring with a dot. It listens with a wave in the ring, thinks with a turning arc and speaks with a
 * beating dot; at rest it blinks or looks about now and then.
 */
@Composable
fun Orb(mood: String, size: Dp, level: Float = 0f, away: Boolean = false) {
    val color by androidx.compose.animation.animateColorAsState(if (away) c.faint else c.accent, tween(300), label = "colour")
    val listening by animateFloatAsState(if (mood == "listening") 1f else 0f, spring(0.8f, 300f), label = "listening")
    val thinking by animateFloatAsState(if (mood == "thinking") 1f else 0f, spring(0.8f, 300f), label = "thinking")
    val loud by animateFloatAsState(level, spring(0.7f, 600f), label = "loud")
    val lid = remember { Animatable(1f) }
    val x = remember { Animatable(0f) }
    val y = remember { Animatable(0f) }
    val busy = mood == "thinking" || mood == "speaking"
    LaunchedEffect(mood, away) {
        x.snapTo(0f); y.snapTo(0f); lid.snapTo(1f)
        if (mood != "idle" || away) return@LaunchedEffect
        while (true) {
            delay(Random.nextLong(2500, 8000))
            when (Random.nextInt(3)) {
                0 -> { x.animateTo(Random.nextFloat() * 6f - 3f, spring(0.7f, 180f)); delay(500); x.animateTo(0f, spring(0.7f, 180f)) }
                1 -> { y.animateTo(-3f, spring(0.7f, 180f)); delay(350); y.animateTo(0f, spring(0.5f, 220f)) }
                else -> repeat(Random.nextInt(1, 3)) { lid.animateTo(0.12f, tween(70)); lid.animateTo(1f, tween(130)) }
            }
        }
    }
    // Nothing turns while there is nothing to turn for.
    val turn = if (busy) rememberInfiniteTransition(label = "turn").animateFloat(0f, 360f, infiniteRepeatable(tween(1100, easing = LinearEasing)), "turn").value else 0f
    val beat = if (mood == "speaking") rememberInfiniteTransition(label = "beat").animateFloat(1f, 1.35f, infiniteRepeatable(tween(420), RepeatMode.Reverse), "beat").value else 1f
    Canvas(Modifier.size(size)) {
        val u = this.size.width / 44f
        fun ink(share: Float) = color.copy(alpha = color.alpha * share)
        val middle = center
        drawCircle(ink(0.2f * maxOf(listening, thinking, if (mood == "speaking") 1f else 0f)), (17f + 4f * loud) * u)
        val ring = Stroke(2.5f * u, cap = StrokeCap.Round)
        val box = Size(26f * u, 26f * u)
        val corner = Offset(middle.x - 13f * u, middle.y - 13f * u)
        drawArc(ink(1f - 0.75f * thinking), 0f, 360f, false, corner, box, style = ring)
        if (thinking > 0.01f) drawArc(ink(thinking), turn, 100f, false, corner, box, style = ring)
        if (listening < 0.99f) {
            val at = Offset(middle.x + x.value * u, middle.y + y.value * u)
            scale(1f, lid.value, at) { drawCircle(ink(1f - listening), 5.5f * u * beat * (if (busy) 1.15f else 1f), at) }
        }
        if (listening > 0.01f) for (i in -2..2) {
            val tall = (2.2f + loud * (7f - 1.6f * kotlin.math.abs(i))) * u
            drawLine(ink(listening), Offset(middle.x + i * 3.4f * u, middle.y - tall), Offset(middle.x + i * 3.4f * u, middle.y + tall), 2f * u, StrokeCap.Round)
        }
    }
}
