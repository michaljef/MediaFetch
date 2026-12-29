import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs
import QtQuick.Controls.Basic
import kit

Screen {
    id: s
    readonly property var c: App.cfg
    property string tab: "general"
    readonly property var yt: App.ytdlp
    Connections { target: win; function onArrived(page, payload) { if (page === "settings") s.tab = payload } }
    Connections { target: Queue; function onFinished() { App.scan(); Encode.load() } }
    title: qsTranslate("Common", "Settings")
    subtitle: qsTr("Saved automatically")
    glyph: "settings"
    tabs: Segmented { value: s.tab; onChosen: v => s.tab = v; options: [{ id: "general", label: qsTr("General") }, { id: "downloads", label: qsTranslate("Common", "Downloads") }, { id: "login", label: qsTranslate("Common", "Sign-in") }, { id: "components", label: qsTranslate("Common", "Components") }, { id: "about", label: qsTr("About") }] }

    // ---- general
    Card {
        visible: s.tab === "general"
        title: qsTr("Appearance")
        glyph: "paint"
        RowLayout { spacing: 14
            Segmented { value: s.c.theme; onChosen: v => App.set("theme", v); options: [{ id: "dark", label: qsTr("Dark", "colour theme") }, { id: "light", label: qsTr("Light", "colour theme") }, { id: "system", label: qsTr("Follow system") }] }
            Row { spacing: 10
                Repeater { model: ["orange", "blue", "green", "purple"]
                    AbstractButton { id: sw; required property string modelData; width: 32; height: 32; onClicked: App.set("accent", modelData)
                        Accessible.name: ({ orange: qsTr("Orange"), blue: qsTr("Blue"), green: qsTr("Green"), purple: qsTr("Purple") })[modelData]
                        background: Rectangle { radius: 16; color: Theme.accents[sw.modelData][0]; border.width: s.c.accent === sw.modelData || sw.visualFocus ? 3 : 0; border.color: Theme.text } HoverHandler { cursorShape: Qt.PointingHandCursor } } } }
            Item { Layout.fillWidth: true }
        }
    }
    Card {
        visible: s.tab === "general"
        title: qsTr("Language")
        glyph: "globe"
        Select { Layout.preferredWidth: 320; value: App.language.automatic ? "auto" : App.language.code; options: App.languages; onChosen: v => App.set("language", v) }
        RowLayout { visible: App.language.percent < 100; spacing: 12
            T { text: qsTr("This translation is unfinished (%1 %). The missing texts are shown in English.").arg(App.language.percent); dim: true; Layout.fillWidth: true }
            Btn { small: true; glyph: "link"; text: qsTr("Help translate"); onClicked: App.openUrl("https://github.com/michaljef/MediaFetch/blob/main/CONTRIBUTING_TRANSLATIONS.md") } }
    }
    Card {
        visible: s.tab === "general"
        title: qsTr("Folders")
        glyph: "folder"
        Line { label: qsTr("Video and other downloads"); FolderField { value: s.c.video_dir; onChosen: v => App.set("video_dir", v) } }
        Line { label: qsTr("Music library"); FolderField { value: s.c.audio_dir; onChosen: v => App.set("audio_dir", v) } }
        Line { label: qsTr("Tool outputs"); FolderField { value: s.c.tools_dir; onChosen: v => App.set("tools_dir", v) } }
    }
    Card {
        visible: s.tab === "general"
        title: qsTr("Behaviour")
        glyph: "settings"
        Toggle { text: qsTr("Offer a link from the clipboard"); note: qsTr("Only when you switch to the MediaFetch window. Nothing is watched in the background."); on: s.c.clipboard; onToggledTo: v => App.set("clipboard", v) }
        Toggle { text: qsTr("Check for a new yt-dlp at startup"); on: s.c.check_updates; onToggledTo: v => App.set("check_updates", v) }
        RowLayout { T { text: qsTr("Muted warnings: %1").arg(Object.keys(s.c.warnings).length); Layout.fillWidth: true } Btn { small: true; text: qsTr("Turn back on"); enabled: Object.keys(s.c.warnings).length > 0; onClicked: App.set("warnings", {}) } }
        RowLayout { ColumnLayout { spacing: 0; T { text: qsTr("Take over the original MediaFetch"); Layout.fillWidth: true } T { text: qsTr("Choose its folder. Its settings and library are used, nothing is moved."); dim: true; font.pixelSize: 12; Layout.fillWidth: true } } Btn { small: true; text: qsTr("Choose folder"); onClicked: legacy.open() } }
    }
    // ---- downloads
    Card {
        visible: s.tab === "downloads"
        title: qsTranslate("Common", "Queue")
        glyph: "queue"
        GridLayout { columns: 3; columnSpacing: 14; uniformCellWidths: true
            Line { label: qsTr("Downloads at once"); Select { Layout.fillWidth: true; value: String(s.c.max_downloads); options: ["1", "2", "3", "4", "6", "8"]; onChosen: v => App.set("max_downloads", Number(v)) } }
            Line { label: qsTr("Encodes at once"); Select { Layout.fillWidth: true; value: String(s.c.max_encodes); options: ["1", "2", "3"]; onChosen: v => App.set("max_encodes", Number(v)) } }
            Line { label: qsTr("Limit speed"); Field { Layout.fillWidth: true; text: s.c.rate_limit; placeholderText: qsTr("e.g. 5M, empty = no limit"); onEdited: v => App.set("rate_limit", v) } }
        }
        T { text: qsTr("Music downloads run one at a time because they share one library index."); dim: true; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.Wrap }
        RowLayout { T { text: qsTr("Video and music options"); Layout.fillWidth: true } Btn { small: true; text: qsTr("Restore defaults"); onClicked: { App.resetSection("media"); App.resetSection("audio"); win.toast(qsTr("Default options restored"), "ok") } } }
    }
    // ---- login
    Card {
        visible: s.tab === "login"
        title: qsTr("Signing in to websites")
        note: qsTr("For private playlists, age-restricted videos and Premium quality. You never enter a password here.")
        glyph: "lock"
        Line { label: qsTr("Where to take the sign-in from"); Select { Layout.fillWidth: true; value: s.c.login; onChosen: v => App.set("login", v)
            options: [{ id: "none", label: qsTr("Don't sign in") }, { id: "cookies.txt", label: qsTr("A cookies.txt file") }].concat(["firefox", "chrome", "edge", "brave", "opera", "vivaldi", "chromium", "safari"].map(b => ({ id: b, label: b[0].toUpperCase() + b.slice(1) }))) } }
        Note { visible: ["chrome", "edge", "brave", "opera", "vivaldi", "chromium"].includes(s.c.login) && Qt.platform.os === "windows"; text: qsTr("These browsers encrypt cookies on Windows and reading them often fails. Firefox or cookies.txt is more reliable.") }
        RowLayout { visible: s.c.login === "cookies.txt"; spacing: 8
            Field { Layout.fillWidth: true; readOnly: true; glyph: "file"; text: s.c.cookiefile; placeholderText: qsTr("Not selected") } Btn { text: qsTr("Choose"); onClicked: cookies.open() } }
        Toggle { visible: s.c.login === "cookies.txt"; text: qsTr("Remember a copy"); note: qsTr("Stores an unencrypted copy in the data folder. Whoever gets it is signed in as you."); on: App.remembered; enabled: s.c.cookiefile !== "" || App.remembered; onToggledTo: v => App.rememberCookies(v) }
        Btn { visible: s.c.login !== "none"; glyph: "check"; text: App.checking ? qsTr("Checking…") : qsTr("Check on YouTube"); enabled: !App.checking; onClicked: App.verifyLogin() }
    }
    // ---- components
    Card {
        visible: s.tab === "components"
        title: "yt-dlp " + s.yt.version
        note: s.yt.updated ? qsTr("Updated version") : qsTr("Version shipped with the application")
        glyph: "download"
        head: [
            Btn { small: true; flat: true; visible: s.yt.updated; text: qsTr("Back to the shipped one"); onClicked: App.resetYtdlp() },
            Btn { small: true; visible: !s.yt.newer; text: qsTr("Check"); enabled: !s.yt.busy; onClicked: App.checkYtdlp(true) },
            Btn { small: true; primary: true; visible: s.yt.newer; text: qsTr("Update to %1").arg(s.yt.latest); enabled: !s.yt.busy; onClicked: App.updateYtdlp() }
        ]
        Bar { visible: s.yt.busy; busy: true; Layout.fillWidth: true }
        RowLayout { T { text: qsTr("When a site stops working, an update usually helps. It installs at once, without a restart or a new MediaFetch version."); dim: true; wrapMode: Text.Wrap; Layout.fillWidth: true }
            Select { value: s.c.ytdlp_channel; onChosen: v => { App.set("ytdlp_channel", v); App.checkYtdlp(true) } options: [{ id: "stable", label: qsTr("Stable") }, { id: "nightly", label: qsTr("Nightly") }] } }
    }
    Card {
        visible: s.tab === "components"
        title: qsTr("Programs")
        glyph: "chip"
        head: Btn { small: true; glyph: "retry"; text: App.scanning ? qsTr("Searching…") : qsTr("Search again"); enabled: !App.scanning; onClicked: App.scan() }
        Repeater {
            model: App.components
            RowLayout {
                id: r
                required property var modelData
                spacing: 14
                Icon { name: r.modelData.ok ? "check" : r.modelData.required ? "warn" : "close"; color: r.modelData.ok ? Theme.ok : r.modelData.required ? Theme.bad : Theme.dim }
                ColumnLayout { spacing: 1
                    T { text: r.modelData.label + (r.modelData.version ? "  " + r.modelData.version : ""); font.weight: Font.Medium; Layout.fillWidth: true }
                    T { text: r.modelData.path || (r.modelData.required ? r.modelData.purpose : qsTr("%1 (optional)").arg(r.modelData.purpose)); dim: true; font.pixelSize: 12; elide: Text.ElideMiddle; Layout.fillWidth: true } }
                Btn { small: true; visible: !r.modelData.ok && r.modelData.installable; text: qsTranslate("Common", "Install"); tip: r.modelData.how === "download" ? qsTr("Downloaded from the official GitHub") : r.modelData.how; onClicked: { App.install(r.modelData.id); win.toast(qsTr("Installing, you can find it in the queue"), "ok") } }
                T { visible: !r.modelData.ok && !r.modelData.installable; text: qsTr("Install manually"); dim: true }
            }
        }
        Line { label: qsTr("More folders with programs")
            Repeater { model: s.c.tool_dirs; RowLayout { required property string modelData; T { text: modelData; Layout.fillWidth: true; elide: Text.ElideMiddle } Btn { small: true; flat: true; glyph: "close"; tip: qsTranslate("Common", "Remove"); onClicked: App.set("tool_dirs", s.c.tool_dirs.filter(d => d !== modelData)) } } }
            Btn { small: true; glyph: "plus"; text: qsTr("Add folder"); onClicked: dirs.open() } }
    }
    // ---- about
    Card {
        visible: s.tab === "about"
        RowLayout { spacing: 18
            Image { source: "../../assets/icon.png"; sourceSize: Qt.size(160, 160); Layout.preferredWidth: 72; Layout.preferredHeight: 72; mipmap: true }
            ColumnLayout { T { text: "MediaFetch " + App.version; font.family: Theme.display; font.pixelSize: 22; font.weight: Font.Bold; Layout.fillWidth: true }
                T { text: qsTr("Downloads, a music library and tools in one place. Nothing runs after you close the window."); dim: true; wrapMode: Text.Wrap; Layout.fillWidth: true } } }
        RowLayout { spacing: 8
            Btn { small: true; glyph: "link"; text: "GitHub"; onClicked: App.openUrl("https://github.com/michaljef/MediaFetch") }
            Btn { small: true; glyph: "folder"; text: qsTr("Data folder"); onClicked: App.reveal(App.dataDir) } }
    }
    Card {
        visible: s.tab === "about"
        title: qsTr("Keyboard shortcuts")
        glyph: "log"
        GridLayout { columns: 4; columnSpacing: 20; rowSpacing: 10
            Repeater { model: ["Ctrl K", qsTr("Search and go anywhere"), "Ctrl Shift V", qsTr("Load a link from the clipboard"), "Ctrl N", qsTr("New download"), "Ctrl B", qsTranslate("Common", "Collapse sidebar"), "Ctrl 1–5", qsTr("Main pages"), "Ctrl ,", qsTranslate("Common", "Settings")]
                T { required property string modelData; required property int index; text: modelData; dim: index % 2 === 1; font.family: index % 2 ? Theme.font : Theme.mono; Layout.fillWidth: index % 2 === 1 } } }
    }
    FolderDialog { id: legacy; onAccepted: App.importLegacy(selectedFolder) }
    FolderDialog { id: dirs; onAccepted: App.set("tool_dirs", s.c.tool_dirs.concat([App.local(selectedFolder)])) }
    FileDialog { id: cookies; nameFilters: ["cookies.txt (*.txt)"]; onAccepted: App.set("cookiefile", App.local(selectedFile)) }
}
