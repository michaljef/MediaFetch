package cz.atrixx.michaljef.mediafetch

import android.graphics.BitmapFactory
import android.util.LruCache
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.LocalActivity
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.addPathNodes
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.net.HttpURLConnection
import java.net.URL

private val Orange = Color(0xFFFFA04D)
private val Ink = Color(0xFF1D1206)
private val Dark = darkColorScheme(
    primary = Orange, onPrimary = Ink, secondaryContainer = Color(0xFF3A3A40), onSecondaryContainer = Orange, background = Color(0xFF121214), onBackground = Color(0xFFF4F4F6),
    surface = Color(0xFF121214), onSurface = Color(0xFFF4F4F6), surfaceVariant = Color(0xFF303035), onSurfaceVariant = Color(0xFFA3A3AB), surfaceContainer = Color(0xFF1C1C1F),
    surfaceContainerHigh = Color(0xFF242428), surfaceContainerHighest = Color(0xFF303035), outline = Color(0xFF55555D), outlineVariant = Color(0xFF35353B), error = Color(0xFFFF8A80),
)
private val Light = lightColorScheme(
    primary = Color(0xFFA84F00), onPrimary = Color.White, secondaryContainer = Color(0xFFFFE3CC), onSecondaryContainer = Ink, background = Color(0xFFF8F8FA), onBackground = Color(0xFF19191C),
    surface = Color(0xFFF8F8FA), onSurface = Color(0xFF19191C), surfaceVariant = Color(0xFFEFEFF3), onSurfaceVariant = Color(0xFF5D5D66), surfaceContainer = Color(0xFFEDEDF0),
    surfaceContainerHigh = Color.White, surfaceContainerHighest = Color(0xFFEFEFF3), outline = Color(0xFF9A9AA3), outlineVariant = Color(0xFFDADAE1), error = Color(0xFFB3261E),
)

@Composable
fun MediaFetchTheme(content: @Composable () -> Unit) {
    val dark = when (Engine.theme) { "dark" -> true; "light" -> false; else -> isSystemInDarkTheme() }
    // The clock and the battery icon must follow the app's theme, not the system's.
    val activity = LocalActivity.current
    if (activity is ComponentActivity) SideEffect {
        val bars = SystemBarStyle.auto(android.graphics.Color.TRANSPARENT, android.graphics.Color.TRANSPARENT) { dark }
        activity.enableEdgeToEdge(bars, bars)
    }
    MaterialTheme(if (dark) Dark else Light, content = content)
}

/** The same outline icons as the desktop application. */
object Icons {
    private fun icon(path: String) = ImageVector.Builder(defaultWidth = 24.dp, defaultHeight = 24.dp, viewportWidth = 24f, viewportHeight = 24f)
        .addPath(addPathNodes(path), stroke = SolidColor(Color.Black), strokeLineWidth = 1.7f, strokeLineCap = StrokeCap.Round, strokeLineJoin = StrokeJoin.Round).build()

    val home = icon("M4 11 L12 4 L20 11 M6 9.5 V20 H18 V9.5 M10 20 V14 H14 V20")
    val queue = icon("M4 6 H20 M4 12 H20 M4 18 H13 M17 15.5 V20.5 L21 18 Z")
    val tools = icon("M4 4 H10 V10 H4 Z M14 4 H20 V10 H14 Z M4 14 H10 V20 H4 Z M14 14 H20 V20 H14 Z")
    val settings = icon("M4 7 H13 M19 7 H20 M16 9.5 A2.5 2.5 0 1 1 16 4.5 A2.5 2.5 0 1 1 16 9.5 M4 17 H5 M11 17 H20 M8 19.5 A2.5 2.5 0 1 1 8 14.5 A2.5 2.5 0 1 1 8 19.5")
    val download = icon("M12 4 V15 M7 10.5 L12 15.5 L17 10.5 M5 20 H19")
    val search = icon("M10.5 17 A6.5 6.5 0 1 1 10.5 4 A6.5 6.5 0 1 1 10.5 17 M15.5 15.5 L20 20")
    val close = icon("M6 6 L18 18 M18 6 L6 18")
    val paste = icon("M8.5 8.5 H19.5 V20 H8.5 Z M15.5 8.5 V4 H4.5 V15.5 H8.5")
    val pause = icon("M9 5 V19 M15 5 V19")
    val play = icon("M7 5 L19 12 L7 19 Z")
    val retry = icon("M19.5 12 A7.5 7.5 0 1 1 17 6.4 M17.5 3 V7 H13.5")
    val share = icon("M12 15 V4 M7.5 8 L12 3.5 L16.5 8 M5 13 V20 H19 V13")
    val up = icon("M6 14.5 L12 8.5 L18 14.5")
    val down = icon("M6 9.5 L12 15.5 L18 9.5")
    val folder = icon("M3.5 6 H9.5 L11.5 8.5 H20.5 V19 H3.5 Z")
}

@Composable
fun Panel(modifier: Modifier = Modifier, content: @Composable ColumnScope.() -> Unit) = Column(
    modifier.fillMaxWidth().clip(RoundedCornerShape(18.dp)).background(MaterialTheme.colorScheme.surfaceContainerHigh)
        .border(1.dp, MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(18.dp)).padding(16.dp),
    verticalArrangement = Arrangement.spacedBy(12.dp), content = content)

@Composable
fun Heading(text: String, note: String = "") = Column {
    Text(text, fontWeight = FontWeight.SemiBold, fontSize = 16.sp)
    if (note.isNotEmpty()) Dim(note)
}

@Composable
fun Dim(text: String, lines: Int = Int.MAX_VALUE) =
    Text(text, color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 13.sp, lineHeight = 18.sp, maxLines = lines, overflow = TextOverflow.Ellipsis)

@Composable
fun Fold(title: String, note: String, content: @Composable ColumnScope.() -> Unit) {
    var open by remember { mutableStateOf(false) }
    Panel {
        Row(Modifier.fillMaxWidth().clickable { open = !open }, verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.weight(1f)) { Heading(title, note) }
            Icon(if (open) Icons.up else Icons.down, if (open) t("Collapse") else t("Expand"))
        }
        if (open) content()
    }
}

@Composable
fun <T> Choice(label: String, options: List<Pair<T, String>>, value: T, onPick: (T) -> Unit) = Column {
    if (label.isNotEmpty()) Dim(label)
    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        for ((key, name) in options) FilterChip(key == value, { onPick(key) }, { Text(name) }, colors = FilterChipDefaults.filterChipColors(
            selectedContainerColor = MaterialTheme.colorScheme.primary, selectedLabelColor = MaterialTheme.colorScheme.onPrimary))
    }
}

@Composable
fun Toggle(text: String, value: Boolean, note: String = "", onChange: (Boolean) -> Unit) =
    Row(Modifier.fillMaxWidth().clickable { onChange(!value) }, verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f).padding(end = 12.dp)) { Text(text); if (note.isNotEmpty()) Dim(note) }
        Switch(value, onChange)
    }

@Composable
fun Field(label: String, value: String, hint: String = "", modifier: Modifier = Modifier, onChange: (String) -> Unit) = OutlinedTextField(
    value, onChange, modifier.fillMaxWidth(), label = { Text(label) }, placeholder = { if (hint.isNotEmpty()) Text(hint, maxLines = 1, overflow = TextOverflow.Ellipsis) },
    singleLine = true, shape = RoundedCornerShape(12.dp), keyboardOptions = KeyboardOptions(imeAction = ImeAction.Next))

@Composable
fun MetaFields(names: List<String>, value: Map<String, String>, hints: Map<String, String> = emptyMap(), onChange: (Map<String, String>) -> Unit) {
    val labels = mapOf("title" to t("Title"), "artist" to t("Artist"), "album" to "Album", "album_artist" to t("Album artist"),
        "date" to t("Year"), "genre" to t("Genre"), "track" to t("Track number"), "comment" to t("Comment"))
    for (name in names) Field(labels.getValue(name), value[name] ?: "", hints[name] ?: "") { onChange(value + (name to it)) }
}

private val pictures = LruCache<String, ImageBitmap>(60)

@Composable
fun Picture(url: String, modifier: Modifier) {
    var image by remember(url) { mutableStateOf(pictures[url]) }
    LaunchedEffect(url) {
        if (image == null && url.startsWith("http")) image = withContext(Dispatchers.IO) {
            runCatching {
                val bytes = (URL(url).openConnection() as HttpURLConnection).run { connectTimeout = 10000; readTimeout = 10000; inputStream.use { it.readBytes() } }
                val size = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                BitmapFactory.decodeByteArray(bytes, 0, bytes.size, size)
                val options = BitmapFactory.Options().apply { inSampleSize = (size.outWidth / 700).coerceAtLeast(1) }
                BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options).asImageBitmap().also { pictures.put(url, it) }
            }.getOrNull()
        }
    }
    Box(modifier.clip(RoundedCornerShape(12.dp)).background(MaterialTheme.colorScheme.surfaceContainerHighest)) {
        image?.let { Image(it, null, Modifier.matchParentSize(), contentScale = ContentScale.Crop) }
    }
}

fun clock(seconds: Int) = if (seconds >= 3600) "%d:%02d:%02d".format(seconds / 3600, seconds / 60 % 60, seconds % 60) else "%d:%02d".format(seconds / 60, seconds % 60)
