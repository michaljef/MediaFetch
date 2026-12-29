package cz.atrixx.michaljef.mediafetch

/** What to do with a link or a file. Plain data, so the arguments can be tested without a phone. */
data class Options(
    val mode: String = "video",          // video, audio, extras
    val height: Int = 0,                 // 0 = best
    val container: String = "mp4",
    val audio: String = "m4a",           // best = no conversion
    val subs: Boolean = false,
    val autoSubs: Boolean = false,
    val subLangs: String = "cs,en",
    val tags: Boolean = true,
    val cover: Boolean = true,
    val sponsors: Boolean = false,
    val thumbnail: Boolean = false,
    val description: Boolean = false,
    val from: String = "",
    val to: String = "",
    val playlist: Boolean = false,
    val items: String = "",
    val meta: Map<String, String> = emptyMap(),
)

val META = listOf("title", "artist", "album", "album_artist", "date", "genre", "track", "comment")
const val PROGRESS = "MF|"

object Commands {
    /** This YouTube client offers the same pictures without the JavaScript puzzle, which takes half a minute on a phone. */
    val QUICK = listOf("--extractor-args", "youtube:player_client=visionos")

    private val SOURCES = setOf("webm", "mp4", "m4a", "mkv", "mov", "flv", "3gp", "ts", "ogg", "opus", "mp3", "aac", "wav", "flac", "avi")

    /**
     * Results of an interrupted conversion. yt-dlp deletes the source once the result is complete,
     * so a result lying next to its source is cut short, yet yt-dlp would take it for a finished one.
     */
    fun unfinished(names: List<String>, o: Options): List<String> {
        val target = if (o.mode == "audio") o.audio else o.container
        val sources = names.filter { it.substringAfterLast('.') in SOURCES && !it.endsWith(".$target") }.map { it.substringBeforeLast('.') }.toSet()
        return names.filter { it.endsWith(".$target") && it.substringBeforeLast('.') in sources }
    }

    fun youtube(link: String) = Regex("""https?://([\w-]+\.)*(youtube\.com|youtu\.be)/""").containsMatchIn(link)

    /** Arguments for yt-dlp, without the link. */
    fun download(o: Options, folder: String, cookies: String?): List<String> = buildList {
        fun opt(vararg s: String) = addAll(s)
        opt("--newline", "--no-mtime", "-P", folder)
        opt("--progress-template", "download:$PROGRESS%(progress._percent_str)s|%(progress._speed_str)s|%(progress._eta_str)s")
        if (o.playlist) {
            opt("--yes-playlist", "--ignore-errors", "-o", "%(playlist_index)02d - %(title).140B [%(id)s].%(ext)s")
            if (o.items.isNotBlank()) opt("-I", o.items.replace(" ", ""))
        } else opt("--no-playlist", "-o", "%(title).150B [%(id)s].%(ext)s")
        when (o.mode) {
            "audio" -> {
                opt("-f", if (o.audio == "m4a") "ba[ext=m4a]/ba/b" else "ba/b", "-x", "--audio-format", o.audio, "--audio-quality", "0")
            }
            "extras" -> opt("--skip-download")
            else -> {
                val sort = if (o.container == "mp4") listOf(if (o.height > 0) "res:${o.height}" else "res", "fps", "vcodec:h264", "acodec:aac")  // plays on every phone
                    else listOfNotNull(if (o.height > 0) "res:${o.height}" else null)
                opt("-f", "bv*+ba/b")
                if (sort.isNotEmpty()) opt("-S", sort.joinToString(","))
                opt("--merge-output-format", o.container, "--remux-video", o.container)
            }
        }
        if (o.subs) {
            opt("--write-subs", "--sub-langs", o.subLangs.replace(" ", "").ifEmpty { "all" })
            if (o.autoSubs) opt("--write-auto-subs")
            if (o.mode == "video") opt("--embed-subs", "--compat-options", "no-keep-subs") else opt("--convert-subs", "srt")
        }
        if (o.mode != "extras") {
            if (o.tags) opt("--embed-metadata")
            if (o.cover && !(o.mode == "video" && o.container == "webm") && !(o.mode == "audio" && o.audio == "wav"))
                opt("--embed-thumbnail", "--convert-thumbnails", "jpg")
            if (o.sponsors) opt("--sponsorblock-remove", "sponsor,selfpromo,interaction")
            if (o.from.isNotBlank() || o.to.isNotBlank())
                opt("--download-sections", "*${o.from.ifBlank { "0" }}-${o.to.ifBlank { "inf" }}", "--force-keyframes-at-cuts")
        }
        if (o.thumbnail) opt("--write-thumbnail", "--convert-thumbnails", "jpg")
        if (o.description) opt("--write-description")
        for ((name, value) in o.meta) {
            if (name !in META || value.isBlank()) continue
            // The field gets some text first (every video has an id) and then the wanted value, which needs no quoting this way.
            val field = if (name == "title") "title" else "meta_$name".also { opt("--parse-metadata", "%(id)s:%($it)s") }
            opt("--replace-in-metadata", field, "(?s)^.+$", value.trim().replace("\\", "\\\\"))
        }
        if (cookies != null) opt("--cookies", cookies)
    }

    /** Arguments for FFmpeg. "copy" keeps the streams and changes the tags only. */
    fun convert(input: String, output: String, format: String, meta: Map<String, String>, clean: Boolean, from: String, to: String): List<String> = buildList {
        fun opt(vararg s: String) = addAll(s)
        opt("-hide_banner", "-y", "-i", input)
        if (from.isNotBlank()) opt("-ss", from)
        if (to.isNotBlank()) opt("-to", to)
        when (format) {
            "copy" -> opt("-map", "0", "-c", "copy")
            "mp4" -> opt("-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart")
            "gif" -> opt("-an", "-vf", "fps=12,scale=480:-2:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse")
            "mp3" -> opt("-vn", "-c:a", "libmp3lame", "-q:a", "0")
            "m4a" -> opt("-vn", "-c:a", "aac", "-b:a", "256k")
            "opus" -> opt("-vn", "-c:a", "libopus", "-b:a", "160k")
            "flac" -> opt("-vn", "-c:a", "flac")
            "wav" -> opt("-vn", "-c:a", "pcm_s16le")
        }
        if (clean) opt("-map_metadata", "-1")
        for ((name, value) in meta) if (name in META && value.isNotBlank()) opt("-metadata", "$name=${value.trim()}")
        add(output)
    }

    /** "1,2,3,7" -> "1-3,7" */
    fun ranges(numbers: List<Int>): String {
        val out = mutableListOf<IntRange>()
        for (n in numbers.sorted()) if (out.isNotEmpty() && out.last().last == n - 1) out[out.lastIndex] = out.last().first..n else out += n..n
        return out.joinToString(",") { if (it.first == it.last) "${it.first}" else "${it.first}-${it.last}" }
    }

    fun link(text: String): String? = Regex("""https?://[^\s<>"']+""").find(text)?.value
}
