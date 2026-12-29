package cz.atrixx.michaljef.mediafetch

import android.content.Context
import androidx.compose.runtime.*
import org.json.JSONObject
import java.util.Locale

/** English text -> the chosen language. The tables are made from localization/MediaFetch_*.ts, the files the desktop application uses. */
object Texts {
    private var table by mutableStateOf(emptyMap<String, String>())
    var percent by mutableIntStateOf(100)
        private set
    private const val FOLDER = "i18n"
    const val COMMENT = '\u0004'

    private fun codes(context: Context) = context.assets.list(FOLDER).orEmpty().map { it.removeSuffix(".json") }.sorted()

    private fun read(context: Context, code: String) = JSONObject(context.assets.open("$FOLDER/$code.json").use { it.readBytes().decodeToString() })

    private fun done(file: JSONObject) = file.getInt("done") * 100 / file.getInt("total").coerceAtLeast(1)

    private fun name(code: String) = Locale.forLanguageTag(code.replace('_', '-')).let { l -> l.getDisplayName(l).replaceFirstChar { it.uppercase(l) } }

    /** The first system language we have, otherwise English. */
    private fun detect(context: Context): String {
        val known = codes(context)
        val wanted = context.resources.configuration.locales
        return (0 until wanted.size()).map { wanted[it].language }.firstOrNull { it == "en" || it in known } ?: "en"
    }

    /** "auto" follows the system, anything else was chosen by the user. */
    fun use(context: Context, choice: String) {
        val code = if (choice == "en" || choice in codes(context)) choice else detect(context)
        val file = if (code == "en") null else runCatching { read(context, code) }.getOrNull()
        percent = file?.let(::done) ?: 100
        table = file?.getJSONObject("texts")?.let { texts -> texts.keys().asSequence().associateWith(texts::getString) }.orEmpty()
    }

    fun choices(context: Context): List<Pair<String, String>> = listOf("auto" to t("Follow system"), "en" to "English") +
        codes(context).map { code -> code to name(code) + done(read(context, code)).let { if (it < 100) " ($it %)" else "" } }

    fun find(source: String, comment: String) = table[if (comment.isEmpty()) source else source + COMMENT + comment] ?: source
}

/** Every text of the interface goes through here, so translations.py finds it. The comment explains an ambiguous text to translators. */
fun t(source: String, comment: String = "") = Texts.find(source, comment)

/** Fills in %1, %2... */
fun String.arg(vararg values: Any?) = Regex("%(\\d)").replace(this) { values.getOrNull(it.groupValues[1].toInt() - 1)?.toString() ?: "" }
