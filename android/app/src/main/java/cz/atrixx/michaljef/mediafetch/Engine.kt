package cz.atrixx.michaljef.mediafetch

import android.app.Application
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Process
import android.provider.MediaStore
import android.provider.OpenableColumns
import android.util.Log
import android.webkit.MimeTypeMap
import androidx.compose.runtime.*
import androidx.core.content.ContextCompat
import androidx.core.net.toUri
import com.yausername.ffmpeg.FFmpeg
import com.yausername.youtubedl_android.YoutubeDL
import com.yausername.youtubedl_android.YoutubeDLRequest
import kotlinx.coroutines.*
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap

enum class State { WAITING, RUNNING, PAUSED, DONE, FAILED }

data class Job(
    val id: String, val kind: String, val source: String, val title: String, val thumb: String, val options: Options,
    val state: State = State.WAITING, val progress: Float? = null, val detail: String = "", val files: List<String> = emptyList(),
    val format: String = "", val clean: Boolean = false,
)

data class Entry(val url: String, val title: String, val by: String, val seconds: Int, val thumb: String)

data class Info(
    val url: String, val title: String, val by: String, val site: String, val seconds: Int, val views: Long, val thumb: String,
    val heights: List<Int>, val subs: List<String>, val entries: List<Entry>, val search: Boolean,
)

class App : Application() {
    override fun onCreate() {
        super.onCreate()
        Engine.start(this)
    }
}

/** Queue, yt-dlp and FFmpeg. Everything visible is changed on the main thread only. */
object Engine {
    private lateinit var app: Application
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private val ready = CompletableDeferred<Unit>()
    private val active = mutableSetOf<String>()
    private val programs = ConcurrentHashMap<String, java.lang.Process>()
    private val stopped = ConcurrentHashMap.newKeySet<String>()
    private val prefs by lazy { app.getSharedPreferences("settings", Context.MODE_PRIVATE) }
    private val store by lazy { File(app.filesDir, "jobs.json") }
    val cookies by lazy { File(app.filesDir, "cookies.txt") }

    val jobs = mutableStateListOf<Job>()
    var version by mutableStateOf("")
    var updating by mutableStateOf(false)
    var problem by mutableStateOf("")       // start-up problem, shown on the home page
    var theme by mutableStateOf("system")
    var language by mutableStateOf("auto")
    var parallel by mutableIntStateOf(2)
    var autoUpdate by mutableStateOf(true)
    var hasCookies by mutableStateOf(false)
    var last by mutableStateOf(Options())

    fun start(application: Application) {
        app = application
        language = prefs.getString("language", "auto")!!
        Texts.use(app, language)
        theme = prefs.getString("theme", "system")!!
        parallel = prefs.getInt("parallel", 2)
        autoUpdate = prefs.getBoolean("autoUpdate", true)
        hasCookies = cookies.exists()
        runCatching { last = options(JSONObject(prefs.getString("last", "{}")!!)).copy(meta = emptyMap(), items = "", from = "", to = "", playlist = false) }
        runCatching {
            val saved = JSONArray(store.readText())
            for (i in 0 until saved.length()) jobs += job(saved.getJSONObject(i))
        }
        scope.launch {
            try {
                withContext(Dispatchers.IO) {
                    YoutubeDL.getInstance().init(app)
                    FFmpeg.getInstance().init(app)
                }
                version = YoutubeDL.getInstance().versionName(app)?.removePrefix("yt-dlp ") ?: t("shipped with the app")
                ready.complete(Unit)
                if (autoUpdate && System.currentTimeMillis() - prefs.getLong("checked", 0) > 86_400_000L) update(false)
            } catch (e: Exception) {
                problem = t("yt-dlp could not be prepared: %1").arg(e.message)
                ready.completeExceptionally(e)
            }
        }
    }

    fun set(name: String, value: Any) {
        prefs.edit().apply {
            when (value) {
                is Boolean -> putBoolean(name, value)
                is Int -> putInt(name, value)
                is Long -> putLong(name, value)
                else -> putString(name, value.toString())
            }
        }.apply()
        when (name) {
            "theme" -> theme = value as String
            "language" -> { language = value as String; Texts.use(app, language) }
            "parallel" -> { parallel = value as Int; pump() }
            "autoUpdate" -> autoUpdate = value as Boolean
        }
    }

    // ---- yt-dlp update, inside the running application

    /** Returns a message for the user, null when it was a silent check. */
    suspend fun update(nightly: Boolean): String {
        if (active.isNotEmpty()) return t("Let the downloads finish first.")
        if (updating) return ""
        updating = true
        return try {
            ready.await()
            val channel = if (nightly) YoutubeDL.UpdateChannel._NIGHTLY else YoutubeDL.UpdateChannel._STABLE
            withContext(Dispatchers.IO) { YoutubeDL.getInstance().updateYoutubeDL(app, channel) }
            version = YoutubeDL.getInstance().versionName(app)?.removePrefix("yt-dlp ") ?: version
            set("checked", System.currentTimeMillis())
            t("yt-dlp is up to date: %1").arg(version)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            t("The update failed: %1").arg(e.message)
        } finally {
            updating = false
            pump()
        }
    }

    // ---- looking at a link

    suspend fun analyze(text: String, playlist: Boolean): Info {
        ready.await()
        val link = Commands.link(text)
        fun request(quick: Boolean) = YoutubeDLRequest(link ?: "ytsearch15:${text.trim()}").apply {
            addCommands(listOf("--dump-single-json", "--flat-playlist", "--no-warnings", "--socket-timeout", "20", if (playlist) "--yes-playlist" else "--no-playlist"))
            if (cookies.exists()) addCommands(listOf("--cookies", cookies.path))
            if (quick) addCommands(Commands.QUICK)
        }
        stopAnalysis().join()  // must be over before the new one starts, or it would end that one
        return try {
            withContext(Dispatchers.IO) { info(JSONObject(quickly(link ?: "") { YoutubeDL.getInstance().execute(request(it), "analysis").out }), link == null) }
        } catch (e: CancellationException) {
            throw e
        } catch (e: YoutubeDL.CanceledException) {
            throw CancellationException()
        } catch (e: Exception) {
            throw Exception(readable(e.message ?: ""))
        }
    }

    /** Tries the quick way first where there is one. A sign-in needs the complete way. */
    private fun <R> quickly(link: String, work: (Boolean) -> R): R {
        if (!Commands.youtube(link) || cookies.exists()) return work(false)
        return try {
            work(true)
        } catch (e: YoutubeDL.CanceledException) {
            throw e
        } catch (e: Exception) {
            Log.w("MediaFetch", "Quick way failed: " + e.message?.lines()?.lastOrNull { it.isNotBlank() }?.take(300))
            work(false)
        }
    }

    fun stopAnalysis() = scope.launch(Dispatchers.IO) { end("analysis", "--dump-single-json") }

    private fun JSONObject.text(name: String) = if (isNull(name)) "" else optString(name)
    private fun JSONObject.picture() = text("thumbnail").ifEmpty { optJSONArray("thumbnails")?.let { it.optJSONObject(it.length() - 1)?.text("url") } ?: "" }

    private fun info(j: JSONObject, search: Boolean): Info {
        val heights = sortedSetOf<Int>()
        j.optJSONArray("formats")?.let { f ->
            for (i in 0 until f.length()) f.getJSONObject(i).let { if (it.text("vcodec") !in setOf("none", "") && it.optInt("height") > 0) heights += it.optInt("height") }
        }
        val entries = j.optJSONArray("entries")?.let { a ->
            (0 until a.length()).mapNotNull { a.optJSONObject(it) }.map {
                Entry(it.text("url").ifEmpty { it.text("webpage_url") }, it.text("title").ifEmpty { it.text("id") }, it.text("channel").ifEmpty { it.text("uploader") }, it.optDouble("duration", 0.0).toInt(), it.picture())
            }
        } ?: emptyList()
        return Info(
            j.text("webpage_url").ifEmpty { j.text("original_url") }, j.text("title"), j.text("artist").ifEmpty { j.text("channel").ifEmpty { j.text("uploader") } },
            j.text("extractor_key"), j.optDouble("duration", 0.0).toInt(), j.optLong("view_count"), j.picture(),
            heights.sortedDescending(), j.optJSONObject("subtitles")?.keys()?.asSequence()?.filter { it != "live_chat" }?.toList() ?: emptyList(), entries, search,
        )
    }

    // ---- queue

    fun download(url: String, title: String, thumb: String, options: Options) {
        last = options.copy(meta = emptyMap(), items = "", from = "", to = "", playlist = false)
        set("last", json(options).toString())
        add(Job(UUID.randomUUID().toString(), "download", url, options.meta["title"]?.ifBlank { null } ?: title, thumb, options))
    }

    fun convert(uri: Uri, title: String, format: String, options: Options, clean: Boolean) {
        scope.launch {
            val id = UUID.randomUUID().toString()
            // The permission to read a picked or shared file ends with this screen, so take a private copy now.
            val copied = runCatching {
                withContext(Dispatchers.IO) {
                    val target = File(work(id).apply { mkdirs() }, "input." + title.substringAfterLast('.', "bin").filter { it.isLetterOrDigit() })
                    app.contentResolver.openInputStream(uri)!!.use { i -> target.outputStream().use { i.copyTo(it) } }
                    target.path
                }
            }
            val job = Job(id, "convert", copied.getOrDefault(""), title, "", options, format = format, clean = clean)
            add(if (copied.isSuccess) job else job.copy(state = State.FAILED, detail = t("The file cannot be read.")))
        }
    }

    private fun add(job: Job) {
        jobs.add(0, job)
        save()
        pump()
    }

    fun pause(id: String) = halt(id, State.PAUSED)

    fun resume(id: String) {
        change(id) { it.copy(state = State.WAITING, detail = "", progress = null) }
        save()
        pump()
    }

    fun remove(id: String) {
        halt(id, State.PAUSED)
        jobs.removeAll { it.id == id }
        save()
        if (id !in active) scope.launch(Dispatchers.IO) { work(id).deleteRecursively() }  // our own temporary folder
    }

    fun pauseAll() = jobs.filter { it.state == State.RUNNING || it.state == State.WAITING }.forEach { pause(it.id) }
    fun clearDone() { jobs.removeAll { it.state == State.DONE }; save() }
    fun busy() = jobs.any { it.state == State.RUNNING || it.state == State.WAITING }

    private fun halt(id: String, state: State) {
        change(id) { if (it.state == State.RUNNING || it.state == State.WAITING) it.copy(state = state, detail = "") else it }
        if (id in active) {
            stopped += id
            kill(id)
        }
        save()
    }

    private fun kill(id: String) {
        programs[id]?.destroy()
        scope.launch(Dispatchers.IO) { end(id, id) }
    }

    /** Ends yt-dlp and also the programs it started (ffmpeg, qjs), which would otherwise go on in the background. */
    private fun end(process: String, mark: String) {
        val mine = File("/proc").listFiles().orEmpty().mapNotNull { it.name.toIntOrNull() }.filter { it != Process.myPid() }.mapNotNull { pid ->
            runCatching {
                val parent = File("/proc/$pid/stat").readText().substringAfterLast(") ").split(" ")[1].toInt()
                Triple(pid, parent, File("/proc/$pid/cmdline").readText().split('\u0000'))
            }.getOrNull()
        }
        val doomed = mine.filter { (_, _, line) -> line.any { if (mark.startsWith("-")) it == mark else mark in it } }.map { it.first }.toMutableSet()
        while (doomed.addAll(mine.filter { it.second in doomed }.map { it.first })) Unit
        YoutubeDL.getInstance().destroyProcessById(process)
        doomed.forEach { Process.killProcess(it) }
    }

    private fun change(id: String, how: (Job) -> Job) {
        val i = jobs.indexOfFirst { it.id == id }
        if (i >= 0) jobs[i] = how(jobs[i])
    }

    private fun pump() {
        if (updating) return
        while (active.size < parallel) {
            val job = jobs.lastOrNull { it.state == State.WAITING && it.id !in active } ?: break
            active += job.id
            stopped -= job.id
            change(job.id) { it.copy(state = State.RUNNING, detail = t("Preparing")) }
            scope.launch { run(job) }
        }
        if (active.isNotEmpty()) {
            // Android lets a download live with the screen off only next to a visible notification.
            runCatching { ContextCompat.startForegroundService(app, Intent(app, WorkService::class.java)) }
        }
    }

    private suspend fun run(job: Job) {
        try {
            ready.await()
            val files = withContext(Dispatchers.IO) {
                val out = File(work(job.id), "out").apply { mkdirs() }
                if (job.kind == "convert") convert(job, out) else download(job, out)
                val made = out.walk().filter { it.isFile && it.extension !in setOf("part", "ytdl", "temp") }.toList()
                if (made.isEmpty()) throw Exception(t("Nothing was downloaded."))
                made.map { publish(it).toString() }.also { work(job.id).deleteRecursively() }
            }
            change(job.id) { it.copy(state = State.DONE, progress = 1f, files = files, detail = "") }
        } catch (e: Exception) {
            if (job.id !in stopped) change(job.id) { it.copy(state = State.FAILED, detail = readable(e.message ?: e.toString())) }
        } finally {
            active -= job.id
            if (jobs.none { it.id == job.id }) withContext(NonCancellable + Dispatchers.IO) { work(job.id).deleteRecursively() }
            save()
            pump()
        }
    }

    private fun download(job: Job, out: File) {
        var shown = 0L
        val answer = runCatching { quickly(job.source) { quick ->
            if (job.id in stopped) throw YoutubeDL.CanceledException()
            Commands.unfinished(out.list().orEmpty().toList(), job.options).forEach { File(out, it).delete() }
            val request = YoutubeDLRequest(job.source).addCommands(Commands.download(job.options, out.path, cookies.path.takeIf { cookies.exists() }))
            if (quick) request.addCommands(Commands.QUICK)
            YoutubeDL.getInstance().execute(request, job.id) { _, _, line ->
                if (job.id in stopped) end(job.id, job.id)
                val now = System.currentTimeMillis()
                if (line.startsWith(PROGRESS)) {
                    if (now - shown > 300) {
                        shown = now
                        val (percent, speed, eta) = (line.removePrefix(PROGRESS).split("|") + listOf("", "", "")).map { it.trim() }
                        post(job.id, percent.removeSuffix("%").toFloatOrNull()?.div(100), listOf(speed, eta).filter { it.isNotEmpty() && "N/A" !in it && it != "NA" }.joinToString(" · "))
                    }
                } else if (Regex("""^\[(Merger|ExtractAudio|Metadata|EmbedThumbnail|VideoRemuxer|ModifyChapters)]""").containsMatchIn(line)) {
                    post(job.id, null, t("Processing"))
                }
            }
        } }
        // One broken item of a playlist must not throw away the rest.
        answer.exceptionOrNull()?.let { if (!job.options.playlist || job.id in stopped || out.walk().none { f -> f.isFile && f.extension !in setOf("part", "ytdl") }) throw it }
    }

    private fun convert(job: Job, out: File) {
        val base = job.title.substringBeforeLast('.').ifEmpty { "media" }.replace(Regex("""[\\/:*?"<>|]"""), "_")
        val ext = if (job.format == "copy") job.title.substringAfterLast('.', "mp4") else job.format
        val o = job.options
        val command = listOf(File(app.applicationInfo.nativeLibraryDir, "libffmpeg.so").path) +
            Commands.convert(job.source, File(out, "$base.$ext").path, job.format, o.meta, job.clean, o.from, o.to)
        val packages = File(app.noBackupFilesDir, "youtubedl-android/packages")
        val process = ProcessBuilder(command).redirectErrorStream(true).apply {
            environment()["LD_LIBRARY_PATH"] = listOf("python", "ffmpeg").joinToString(":") { File(packages, "$it/usr/lib").path }
            environment()["TMPDIR"] = app.cacheDir.path
        }.start()
        programs[job.id] = process
        try {
            process.outputStream.close()
            post(job.id, null, t("Converting"))
            val tail = ArrayDeque<String>()
            process.inputStream.bufferedReader().forEachLine { tail += it; if (tail.size > 6) tail.removeFirst() }
            val code = process.waitFor()
            if (code != 0 || job.id in stopped) throw Exception(tail.lastOrNull() ?: "FFmpeg $code")
        } finally {
            programs.remove(job.id)
        }
    }

    private fun post(id: String, progress: Float?, detail: String) {
        scope.launch(Dispatchers.Main) { change(id) { if (it.state == State.RUNNING) it.copy(progress = progress, detail = detail) else it } }
    }

    private fun work(id: String) = File(app.getExternalFilesDir(null) ?: app.filesDir, "work/$id")

    /** Copies a finished file to Downloads/MediaFetch. A taken name gets a number from the system. */
    private fun publish(file: File): Uri {
        val resolver = app.contentResolver
        val values = ContentValues().apply {
            put(MediaStore.Downloads.DISPLAY_NAME, file.name)
            put(MediaStore.Downloads.MIME_TYPE, MimeTypeMap.getSingleton().getMimeTypeFromExtension(file.extension.lowercase()) ?: "application/octet-stream")
            put(MediaStore.Downloads.RELATIVE_PATH, "Download/MediaFetch")
            put(MediaStore.Downloads.IS_PENDING, 1)
        }
        val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values) ?: throw Exception(t("Downloads cannot be written to."))
        try {
            resolver.openOutputStream(uri)!!.use { o -> file.inputStream().use { it.copyTo(o) } }
            resolver.update(uri, ContentValues().apply { put(MediaStore.Downloads.IS_PENDING, 0) }, null, null)
        } catch (e: Exception) {
            resolver.delete(uri, null, null)  // the unfinished entry created a moment ago
            throw e
        }
        return uri
    }

    fun nameOf(uri: Uri): String = runCatching {
        app.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { if (it.moveToFirst()) it.getString(0) else null }
    }.getOrNull() ?: uri.lastPathSegment ?: "media"

    fun view(job: Job, share: Boolean): Intent? {
        val uri = job.files.firstOrNull()?.toUri() ?: return null
        val type = app.contentResolver.getType(uri) ?: "*/*"
        val intent = if (share) Intent(Intent.ACTION_SEND).setType(type).putExtra(Intent.EXTRA_STREAM, uri) else Intent(Intent.ACTION_VIEW).setDataAndType(uri, type)
        return Intent.createChooser(intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), null)
    }

    /** Cookies stay in the private folder of the application and are never shown. */
    fun useCookies(uri: Uri?): String {
        if (uri == null) cookies.delete()
        else {
            val text = runCatching { app.contentResolver.openInputStream(uri)!!.use { it.readBytes().decodeToString() } }.getOrDefault("")
            if (text.lines().none { !it.startsWith("# ") && it.count { c -> c == '\t' } >= 6 }) return t("This is not a cookies.txt file.")
            cookies.writeText(text)
        }
        hasCookies = cookies.exists()
        return if (hasCookies) t("Sign-in saved") else t("Sign-in removed")
    }

    private fun readable(message: String): String {
        val known = listOf(
            "Sign in to confirm|login required|Private video|members-only" to t("The source requires signing in. Add cookies.txt in Settings."),
            "Unsupported URL" to t("yt-dlp does not support this page."),
            "DRM" to t("The content is protected by DRM."),
            "HTTP Error 403|unable to extract|nsig" to t("The site has changed. Update yt-dlp in Settings."),
            "HTTP Error 429" to t("The server limits requests. Try again later."),
            "resolve host|timed out|Network is unreachable|No address" to t("No internet connection."),
            "No space left" to t("The phone is out of space."),
        ).firstOrNull { Regex(it.first, RegexOption.IGNORE_CASE).containsMatchIn(message) }?.second
        val line = message.lines().lastOrNull { "ERROR" in it } ?: message.lines().lastOrNull { it.isNotBlank() } ?: ""
        return known ?: line.removePrefix("ERROR: ").take(300).ifEmpty { t("Unknown error") }
    }

    // ---- saving

    private fun save() {
        val text = JSONArray(jobs.take(200).map { json(it) }).toString()
        scope.launch(Dispatchers.IO) {
            synchronized(store) {
                val fresh = File(store.path + ".new")
                fresh.writeText(text)
                fresh.renameTo(store)
            }
        }
    }

    private fun json(o: Options) = JSONObject(mapOf(
        "mode" to o.mode, "height" to o.height, "container" to o.container, "audio" to o.audio, "subs" to o.subs, "autoSubs" to o.autoSubs, "subLangs" to o.subLangs,
        "tags" to o.tags, "cover" to o.cover, "sponsors" to o.sponsors, "thumbnail" to o.thumbnail, "description" to o.description, "from" to o.from, "to" to o.to,
        "playlist" to o.playlist, "items" to o.items, "meta" to JSONObject(o.meta as Map<*, *>)))

    private fun options(j: JSONObject) = Options().let { d ->
        Options(j.optString("mode", d.mode), j.optInt("height"), j.optString("container", d.container), j.optString("audio", d.audio), j.optBoolean("subs"), j.optBoolean("autoSubs"),
            j.optString("subLangs", d.subLangs), j.optBoolean("tags", true), j.optBoolean("cover", true), j.optBoolean("sponsors"), j.optBoolean("thumbnail"), j.optBoolean("description"),
            j.optString("from"), j.optString("to"), j.optBoolean("playlist"), j.optString("items"),
            j.optJSONObject("meta")?.let { m -> m.keys().asSequence().associateWith { m.getString(it) } } ?: emptyMap())
    }

    private fun json(j: Job) = JSONObject(mapOf("id" to j.id, "kind" to j.kind, "source" to j.source, "title" to j.title, "thumb" to j.thumb, "options" to json(j.options),
        "state" to j.state.name, "detail" to j.detail, "files" to JSONArray(j.files), "format" to j.format, "clean" to j.clean))

    private fun job(j: JSONObject): Job {
        val state = State.valueOf(j.getString("state")).let { if (it == State.RUNNING || it == State.WAITING) State.PAUSED else it }  // nothing starts by itself
        val files = j.getJSONArray("files").let { a -> (0 until a.length()).map(a::getString) }
        return Job(j.getString("id"), j.getString("kind"), j.getString("source"), j.getString("title"), j.optString("thumb"), options(j.getJSONObject("options")), state,
            null, j.optString("detail"), files, j.optString("format"), j.optBoolean("clean"))
    }
}
