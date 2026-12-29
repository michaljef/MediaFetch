package cz.atrixx.michaljef.mediafetch

import android.Manifest
import android.content.ClipboardManager
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.IntentCompat
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import kotlin.collections.minus
import kotlin.collections.plus

/** What the screens share. Survives rotation because the activity handles it itself. */
class Screen {
    var page by mutableIntStateOf(0)
    var link by mutableStateOf("")
    var info by mutableStateOf<Info?>(null)
    var loading by mutableStateOf(false)
    var error by mutableStateOf("")
    var picked by mutableStateOf(setOf<Int>())
    var options by mutableStateOf(Options())
    var file by mutableStateOf<Uri?>(null)
    var work: kotlinx.coroutines.Job? = null
    val messages = SnackbarHostState()
}

class MainActivity : ComponentActivity() {
    private val screen = Screen()
    private val askNotifications = registerForActivityResult(ActivityResultContracts.RequestPermission()) { }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        if (savedInstanceState == null) take(intent)
        setContent { MediaFetchTheme { Root(screen) { if (Build.VERSION.SDK_INT >= 33) askNotifications.launch(Manifest.permission.POST_NOTIFICATIONS) } } }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        take(intent)
    }

    private fun take(intent: Intent?) {
        if (intent?.action != Intent.ACTION_SEND) return
        IntentCompat.getParcelableExtra(intent, Intent.EXTRA_STREAM, Uri::class.java)?.let { screen.file = it; screen.page = 2; return }
        Commands.link(intent.getStringExtra(Intent.EXTRA_TEXT) ?: "")?.let { screen.link = it; screen.info = null; screen.error = ""; screen.page = 0 }
    }
}

@Composable
fun Root(s: Screen, askNotifications: () -> Unit) {
    val pages = listOf(t("Home") to Icons.home, t("Queue") to Icons.queue, t("Tools") to Icons.tools, t("Settings") to Icons.settings)
    val open = Engine.jobs.count { it.state == State.RUNNING || it.state == State.WAITING }
    BackHandler(s.page != 0 || s.info != null) { if (s.page != 0) s.page = 0 else s.info = null }
    Scaffold(
        snackbarHost = { SnackbarHost(s.messages) },
        bottomBar = {
            NavigationBar {
                pages.forEachIndexed { i, (name, icon) ->
                    NavigationBarItem(s.page == i, { s.page = i }, { BadgedBox({ if (i == 1 && open > 0) Badge { Text("$open") } }) { Icon(icon, null) } }, label = { Text(name) })
                }
            }
        },
    ) { inner ->
        Box(Modifier.padding(inner).consumeWindowInsets(inner).imePadding().fillMaxSize()) {
            when (s.page) {
                0 -> Home(s, askNotifications)
                1 -> Queue(s)
                2 -> Tools(s, askNotifications)
                else -> Settings(s)
            }
        }
    }
}

@Composable
private fun Page(title: String, content: @Composable ColumnScope.() -> Unit) = Column(
    Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
    if (title.isNotEmpty()) Text(title, fontSize = 26.sp, fontWeight = FontWeight.Bold)
    content()
}

@Composable
fun Home(s: Screen, askNotifications: () -> Unit) {
    val scope = rememberCoroutineScope()
    val focus = LocalFocusManager.current
    val clipboard = LocalContext.current.getSystemService(ClipboardManager::class.java)
    fun load(playlist: Boolean = false) {
        if (s.link.isBlank()) return
        focus.clearFocus()
        s.work?.cancel()
        s.work = scope.launch {
            s.loading = true
            s.error = ""
            s.info = null
            try {
                s.info = Engine.analyze(s.link, playlist)
                s.options = Engine.last
                s.picked = if (s.info!!.search) emptySet() else s.info!!.entries.indices.toSet()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                s.error = e.message ?: ""
            } finally {
                s.loading = false
            }
        }
    }
    val info = s.info
    Page("") {
        if (info == null) Column(Modifier.fillMaxWidth().padding(top = 70.dp, bottom = 10.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(t("What shall we download?"), fontSize = 30.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center)
            Dim(t("Paste a link or type what you are looking for."))
        }
        OutlinedTextField(s.link, { s.link = it }, Modifier.fillMaxWidth(), placeholder = { Text(t("https://… or a title")) }, singleLine = true,
            shape = RoundedCornerShape(16.dp), keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search), keyboardActions = KeyboardActions(onSearch = { load() }),
            trailingIcon = {
                if (s.link.isEmpty()) IconButton({ s.link = clipboard.primaryClip?.getItemAt(0)?.text?.toString()?.trim() ?: "" }) { Icon(Icons.paste, t("Paste")) }
                else IconButton({ s.work?.cancel(); Engine.stopAnalysis(); s.link = ""; s.info = null; s.error = ""; s.loading = false }) { Icon(Icons.close, t("Clear")) }
            })
        Button({ load() }, Modifier.fillMaxWidth().height(50.dp), enabled = s.link.isNotBlank() && !s.loading, shape = RoundedCornerShape(16.dp)) {
            Text(if (Commands.link(s.link) != null || s.link.isBlank()) t("Load") else t("Search"))
        }
        if (s.loading) LinearProgressIndicator(Modifier.fillMaxWidth())
        for (text in listOf(s.error, Engine.problem)) if (text.isNotEmpty()) Panel { Text(text, color = MaterialTheme.colorScheme.error) }
        if (info != null) Result(s, info, { load(true) }) {
            askNotifications()
            val o = s.options
            if (info.search) s.picked.sorted().forEach { info.entries[it].let { e -> Engine.download(e.url, e.title, e.thumb, o.copy(meta = o.meta - "title")) } }
            else if (info.entries.isNotEmpty()) Engine.download(info.url, info.title, info.thumb.ifEmpty { info.entries.first().thumb },
                o.copy(playlist = true, items = if (s.picked.size == info.entries.size) "" else Commands.ranges(s.picked.map { it + 1 }), meta = o.meta - "title"))
            else Engine.download(info.url, info.title, info.thumb, o)
            s.info = null
            s.link = ""
            s.page = 1
        }
    }
}

@Composable
private fun Result(s: Screen, info: Info, wholePlaylist: () -> Unit, download: () -> Unit) {
    val o = s.options
    fun set(value: Options) { s.options = value }
    val many = info.entries.isNotEmpty()
    Panel {
        if (info.thumb.isNotEmpty() && !info.search) Picture(info.thumb, Modifier.fillMaxWidth().aspectRatio(16f / 9))
        Heading(if (info.search) t("Search results") else info.title,
            listOf(info.by, info.site, if (info.seconds > 0) clock(info.seconds) else "").filter { it.isNotEmpty() && !info.search }.joinToString(" · "))
        if (!many && Regex("[?&]list=").containsMatchIn(s.link)) OutlinedButton(wholePlaylist) { Text(t("Load the whole playlist")) }
        if (many) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.weight(1f)) { Dim(t("%1 of %2 selected").arg(s.picked.size, info.entries.size)) }
                TextButton({ s.picked = info.entries.indices.toSet() }) { Text(t("All")) }
                TextButton({ s.picked = emptySet() }) { Text(t("None", "select nothing")) }
            }
            LazyColumn(Modifier.heightIn(max = 380.dp)) {
                items(info.entries.size) { i ->
                    val e = info.entries[i]
                    val flip = { s.picked = if (i in s.picked) s.picked - i else s.picked + i }
                    Row(Modifier.fillMaxWidth().clickable { flip() }.padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                        Checkbox(i in s.picked, { flip() })
                        Picture(e.thumb, Modifier.size(80.dp, 45.dp))
                        Column(Modifier.padding(start = 10.dp)) {
                            Text(e.title, maxLines = 2, overflow = TextOverflow.Ellipsis, fontSize = 14.sp, lineHeight = 18.sp)
                            Dim(listOf(e.by, if (e.seconds > 0) clock(e.seconds) else "").filter { it.isNotEmpty() }.joinToString(" · "), 1)
                        }
                    }
                }
            }
        }
    }
    Panel {
        Choice("", listOf("video" to "Video", "audio" to t("Audio"), "extras" to t("Extras only")), o.mode) { set(o.copy(mode = it)) }
        if (o.mode == "video") {
            val heights = info.heights.ifEmpty { listOf(2160, 1440, 1080, 720, 480, 360) }.filter { it >= 240 }
            Choice(t("Quality"), listOf(0 to t("Best")) + heights.map { it to "${it}p" }, if (o.height in heights) o.height else 0) { set(o.copy(height = it)) }
            Choice(t("File"), listOf("mp4" to "MP4", "mkv" to "MKV", "webm" to "WebM"), o.container) { set(o.copy(container = it)) }
        }
        if (o.mode == "audio") {
            Choice(t("Format"), listOf("best" to t("Original"), "m4a" to "M4A", "mp3" to "MP3", "opus" to "Opus", "flac" to "FLAC", "wav" to "WAV"), o.audio) { set(o.copy(audio = it)) }
            if (o.audio in setOf("flac", "wav")) Dim(t("The source is usually lossy. FLAC and WAV make the file larger, not better."))
        }
    }
    if (o.mode != "extras") Fold(t("Edit metadata before downloading"), t("An empty field keeps the value from the source.")) {
        MetaFields(if (many) listOf("artist", "album", "album_artist", "date", "genre") else META, o.meta, if (many) emptyMap() else mapOf("title" to info.title, "artist" to info.by)) { set(o.copy(meta = it)) }
    }
    Fold(t("Subtitles and extras"), info.subs.take(12).joinToString(", ")) {
        Toggle(t("Subtitles"), o.subs) { set(o.copy(subs = it)) }
        if (o.subs) {
            Toggle(t("Automatic subtitles too"), o.autoSubs) { set(o.copy(autoSubs = it)) }
            Field(t("Languages"), o.subLangs, "cs,en") { set(o.copy(subLangs = it)) }
        }
        Toggle(t("Thumbnail as a picture"), o.thumbnail) { set(o.copy(thumbnail = it)) }
        Toggle(t("Description as a file"), o.description) { set(o.copy(description = it)) }
    }
    if (o.mode != "extras") Fold(t("Trim and more options"), t("Part of the video, tags, cover, SponsorBlock")) {
        if (!many) {
            Field(t("From"), o.from, "0:00") { set(o.copy(from = it)) }
            Field(t("To"), o.to, clock(info.seconds)) { set(o.copy(to = it)) }
        }
        Toggle(t("Save tags to the file"), o.tags) { set(o.copy(tags = it)) }
        Toggle(t("Embed cover"), o.cover) { set(o.copy(cover = it)) }
        Toggle(t("Cut out sponsors"), o.sponsors, "SponsorBlock") { set(o.copy(sponsors = it)) }
    }
    val times = listOf(o.from, o.to).all { it.isBlank() || Regex("""\d+(:\d{1,2}){0,2}(\.\d+)?""").matches(it.trim()) }
    val nothing = o.mode == "extras" && !o.subs && !o.thumbnail && !o.description
    if (!times) Text(t("Write the time as 1:23 or 1:02:03."), color = MaterialTheme.colorScheme.error)
    if (nothing) Dim(t("Choose at least one extra."))
    Button(download, Modifier.fillMaxWidth().height(54.dp), enabled = times && !nothing && (!many || s.picked.isNotEmpty()), shape = RoundedCornerShape(16.dp)) {
        Icon(Icons.download, null)
        Text(if (many) t("Download (%1)").arg(s.picked.size) else t("Download"), Modifier.padding(start = 8.dp), fontSize = 16.sp)
    }
}

@Composable
fun Queue(s: Screen) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    fun open(job: Job, share: Boolean) {
        runCatching { Engine.view(job, share)?.let(context::startActivity) }.onFailure { scope.launch { s.messages.showSnackbar(t("The file cannot be opened.")) } }
    }
    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(t("Queue"), Modifier.weight(1f), fontSize = 26.sp, fontWeight = FontWeight.Bold)
                if (Engine.busy()) TextButton(Engine::pauseAll) { Text(t("Pause all")) }
                else if (Engine.jobs.any { it.state == State.DONE }) TextButton(Engine::clearDone) { Text(t("Clear finished")) }
            }
        }
        if (Engine.jobs.isEmpty()) item { Dim(t("Your downloads and conversions appear here and in Downloads/MediaFetch.")) }
        items(Engine.jobs, key = { it.id }) { job ->
            Panel(if (job.state == State.DONE) Modifier.clickable { open(job, false) } else Modifier) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    if (job.thumb.isNotEmpty()) Picture(job.thumb, Modifier.padding(end = 12.dp).size(88.dp, 50.dp))
                    Column(Modifier.weight(1f)) {
                        Text(job.title, fontWeight = FontWeight.SemiBold, maxLines = 2, overflow = TextOverflow.Ellipsis)
                        val state = when (job.state) {
                            State.WAITING -> t("Waiting"); State.RUNNING -> job.progress?.let { "${(it * 100).toInt()} %" } ?: ""
                            State.PAUSED -> t("Paused"); State.DONE -> t("Done"); State.FAILED -> t("Failed")
                        }
                        Text(listOf(state, if (job.state == State.DONE) t("Saved to Downloads/MediaFetch") else job.detail).filter { it.isNotEmpty() }.joinToString(" · "), fontSize = 13.sp, lineHeight = 18.sp,
                            color = if (job.state == State.FAILED) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                if (job.state == State.RUNNING) job.progress?.let { p -> LinearProgressIndicator({ p }, Modifier.fillMaxWidth()) } ?: LinearProgressIndicator(Modifier.fillMaxWidth())
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                    when (job.state) {
                        State.RUNNING, State.WAITING -> IconButton({ Engine.pause(job.id) }) { Icon(Icons.pause, t("Pause")) }
                        State.PAUSED -> IconButton({ Engine.resume(job.id) }) { Icon(Icons.play, t("Resume")) }
                        State.FAILED -> IconButton({ Engine.resume(job.id) }) { Icon(Icons.retry, t("Try again")) }
                        State.DONE -> {
                            IconButton({ open(job, false) }) { Icon(Icons.play, t("Open")) }
                            IconButton({ open(job, true) }) { Icon(Icons.share, t("Share")) }
                        }
                    }
                    IconButton({ Engine.remove(job.id) }) { Icon(Icons.close, t("Remove from the list")) }
                }
            }
        }
    }
}

@Composable
fun Tools(s: Screen, askNotifications: () -> Unit) {
    var format by remember { mutableStateOf("mp3") }
    var meta by remember { mutableStateOf(mapOf<String, String>()) }
    var clean by remember { mutableStateOf(false) }
    var from by remember { mutableStateOf("") }
    var to by remember { mutableStateOf("") }
    val pick = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { if (it != null) s.file = it }
    val name = remember(s.file) { s.file?.let(Engine::nameOf) ?: "" }
    Page(t("Tools")) {
        Panel {
            Heading(t("Converter and tag editor"), t("The original stays, the result goes to Downloads/MediaFetch."))
            OutlinedButton({ pick.launch(arrayOf("video/*", "audio/*")) }, Modifier.fillMaxWidth()) {
                Icon(Icons.folder, null)
                Text(name.ifEmpty { t("Choose a video or music") }, Modifier.padding(start = 8.dp), maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
        if (s.file != null) {
            Panel {
                Choice(t("Convert to"), listOf("copy" to t("Keep format"), "mp3" to "MP3", "m4a" to "M4A", "opus" to "Opus", "flac" to "FLAC", "wav" to "WAV", "mp4" to "MP4", "gif" to "GIF"), format) { format = it }
                Field(t("From"), from, "0:00") { from = it }
                Field(t("To"), to, t("end")) { to = it }
            }
            Fold("Metadata", t("An empty field keeps the original value.")) {
                MetaFields(META, meta) { meta = it }
                Toggle(t("Remove all other metadata"), clean) { clean = it }
            }
            val times = listOf(from, to).all { it.isBlank() || Regex("""\d+(:\d{1,2}){0,2}(\.\d+)?""").matches(it.trim()) }
            if (!times) Text(t("Write the time as 1:23 or 1:02:03."), color = MaterialTheme.colorScheme.error)
            Button({
                askNotifications()
                Engine.convert(s.file!!, name, format, Options(meta = meta, from = from.trim(), to = to.trim()), clean)
                s.file = null
                meta = emptyMap(); clean = false; from = ""; to = ""
                s.page = 1
            }, Modifier.fillMaxWidth().height(54.dp), enabled = times, shape = RoundedCornerShape(16.dp)) { Text(if (format == "copy") t("Save a copy") else t("Convert"), fontSize = 16.sp) }
        }
    }
}

@Composable
fun Settings(s: Screen) {
    val scope = rememberCoroutineScope()
    val pick = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri -> if (uri != null) scope.launch { s.messages.showSnackbar(Engine.useCookies(uri)) } }
    fun update(nightly: Boolean) { scope.launch { Engine.update(nightly).let { if (it.isNotEmpty()) s.messages.showSnackbar(it) } } }
    Page(t("Settings")) {
        Panel {
            Heading("yt-dlp ${Engine.version}", t("When a site stops working, an update usually helps. No new version of the app is needed."))
            if (Engine.updating) LinearProgressIndicator(Modifier.fillMaxWidth())
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button({ update(false) }, enabled = !Engine.updating) { Text(t("Update")) }
                OutlinedButton({ update(true) }, enabled = !Engine.updating) { Text("Nightly") }
            }
            Toggle(t("Update automatically"), Engine.autoUpdate, t("At most once a day, when the app is opened")) { Engine.set("autoUpdate", it) }
        }
        Panel {
            Choice(t("Appearance"), listOf("system" to t("Follow system"), "dark" to t("Dark", "colour theme"), "light" to t("Light", "colour theme")), Engine.theme) { Engine.set("theme", it) }
            val context = LocalContext.current
            Choice(t("Language"), remember(Engine.language) { Texts.choices(context) }, Engine.language) { Engine.set("language", it) }
            if (Texts.percent < 100) Dim(t("This translation is unfinished (%1 %). The missing texts are shown in English.").arg(Texts.percent))
            Choice(t("Jobs at once"), listOf(1 to "1", 2 to "2", 3 to "3"), Engine.parallel) { Engine.set("parallel", it) }
        }
        Panel {
            Heading(t("Signing in to websites"), t("For private playlists and age-restricted videos. The cookies.txt file stays inside the app. Whoever gets it is signed in as you."))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton({ pick.launch(arrayOf("*/*")) }) { Text(if (Engine.hasCookies) t("Replace cookies.txt") else t("Choose cookies.txt")) }
                if (Engine.hasCookies) TextButton({ val text = Engine.useCookies(null); scope.launch { s.messages.showSnackbar(text) } }) { Text(t("Remove")) }
            }
        }
        Dim(t("MediaFetch %1. Only an unfinished download runs in the background, with a visible notification. Contains youtubedl-android (GPL-3.0), yt-dlp and FFmpeg.").arg(BuildConfig.VERSION_NAME))
    }
}
