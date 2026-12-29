import groovy.json.JsonOutput
import java.util.Properties
import javax.xml.parsers.DocumentBuilderFactory
import org.w3c.dom.Element

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.plugin.compose")
}

android {
    namespace = "cz.atrixx.michaljef.mediafetch"
    compileSdk { version = release(37) }
    defaultConfig {
        applicationId = "cz.atrixx.michaljef.mediafetch"
        minSdk = 29
        targetSdk = 37
        versionCode = 2
        versionName = "2.1.0"
    }
    splits {
        abi {  // phones, and the emulator
            isEnable = true
            reset()
            include("arm64-v8a", "x86_64")
            isUniversalApk = false
        }
    }
    packaging { jniLibs { useLegacyPackaging = true } }  // Python and FFmpeg are programs, they must exist as files
    // Local builds read signing.properties, GitHub the environment. Without a key there is no signed release build.
    val signing = Properties().apply { rootDir.resolve("signing.properties").takeIf { it.isFile }?.inputStream()?.use { load(it) } }
    val keystore = signing.getProperty("storeFile") ?: System.getenv("ANDROID_KEYSTORE")
    val secret = signing.getProperty("passwordFile")?.let { File(it).readText().trim() } ?: System.getenv("ANDROID_KEYSTORE_PASSWORD")
    if (keystore != null && !secret.isNullOrEmpty()) signingConfigs.create("release") {
        storeFile = File(keystore)
        storePassword = secret
        keyAlias = "mediafetch"
        keyPassword = secret
    }
    buildTypes { release { signingConfig = signingConfigs.findByName("release") } }
    buildFeatures { compose = true; buildConfig = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    lint { disable += "MissingTranslation" }
}

/** localization/MediaFetch_*.ts -> assets/i18n/<language>.json. The same sources the desktop application uses, finished texts only. */
abstract class TranslationsTask : DefaultTask() {
    @get:InputFiles @get:PathSensitive(PathSensitivity.NAME_ONLY) abstract val sources: ConfigurableFileCollection
    @get:OutputDirectory abstract val output: DirectoryProperty

    @TaskAction fun run() {
        val folder = output.get().dir("i18n").asFile
        folder.deleteRecursively()
        folder.mkdirs()
        for (file in sources) {
            val code = file.nameWithoutExtension.removePrefix("MediaFetch_")
            if (code == "en") continue
            val ts = runCatching { DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(file) }
                .onFailure { logger.warn("${file.name} skipped: ${it.message}") }.getOrNull() ?: continue
            fun Element.all(tag: String) = getElementsByTagName(tag).let { list -> (0 until list.length).map { list.item(it) as Element } }
            fun Element.text(tag: String) = all(tag).firstOrNull()?.textContent.orEmpty()
            var done = 0
            var total = 0
            val texts = sortedMapOf<String, String>()
            // the context Android wins over Common and that over the pages of the desktop application
            for (context in ts.documentElement.all("context").sortedBy { listOf("Common", "Android").indexOf(it.text("name")) })
                for (message in context.all("message")) {
                    val translation = message.all("translation").firstOrNull() ?: continue
                    if (translation.getAttribute("type") in setOf("vanished", "obsolete")) continue
                    total++
                    if (translation.getAttribute("type") == "unfinished") continue
                    done++
                    if (message.getAttribute("numerus") == "yes") continue
                    texts[message.text("source") + message.text("comment").let { if (it.isEmpty()) "" else "\u0004" + it }] = translation.textContent
                }
            File(folder, "$code.json").writeText(JsonOutput.toJson(mapOf("done" to done, "total" to total, "texts" to texts)))
        }
    }
}

val translations = tasks.register<TranslationsTask>("translations") {
    sources.from(fileTree(rootDir.resolve("../localization")) { include("MediaFetch_*.ts") })
}
androidComponents.onVariants { variant -> variant.sources.assets?.addGeneratedSourceDirectory(translations, TranslationsTask::output) }

dependencies {
    implementation(platform("androidx.compose:compose-bom:2026.02.01"))
    implementation("androidx.compose.material3:material3")
    implementation("androidx.activity:activity-compose:1.10.1")
    implementation("androidx.core:core-ktx:1.16.0")
    // Python, yt-dlp, QuickJS and FFmpeg inside the application. GPL-3.0.
    implementation("io.github.junkfood02.youtubedl-android:library:0.18.1")
    implementation("io.github.junkfood02.youtubedl-android:ffmpeg:0.18.1")
    testImplementation("junit:junit:4.13.2")
}
