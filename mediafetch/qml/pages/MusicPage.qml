import QtQuick
import QtQuick.Layouts
import kit

Screen {
    id: s
    readonly property var c: App.cfg.audio
    readonly property var info: Music.info
    readonly property bool loaded: info.kind !== undefined
    readonly property bool list: loaded && info.kind !== "single"
    readonly property int links: App.linkCount(urls.text)
    readonly property bool custom: c.profile === "custom"
    property var rows: []
    property string items
    property bool force: false
    property bool lossyWarned: false
    function set(key, value) { App.set("audio." + key, value) }
    onInfoChanged: rows = (info.entries ?? []).map(e => e.index)
    function add() {
        const o = { force: force }
        if (loaded) {
            const t = {}
            for (const k in meta.table) if (Object.keys(meta.table[k]).length) t[k] = meta.table[k]
            Music.start(Object.assign(o, { rows: rows, overrides: t, custom_cover: meta.cover }))
        } else {
            if (items.trim()) o.items = items
            o.playlist = c.playlist
            if (!Music.addMany(urls.text, o)) return
        }
        win.toast(qsTranslate("Common", "Added to queue"), "ok")
        Music.clear(); urls.text = ""; items = ""; force = false
    }
    Connections {
        target: win
        function onArrived(page, payload) { if (page === "music") { Music.clear(); urls.text = payload; } }
    }
    title: qsTranslate("Common", "Music")
    subtitle: qsTr("Downloads to the music library with tags, covers and M3U8 playlists")
    glyph: "music"

    Card {
        Area {
            id: urls
            implicitHeight: 92
            Layout.fillWidth: true
            placeholderText: qsTr("Links to tracks, albums or playlists, several at once if you like (one per line)")
            onTextChanged: if (s.loaded) Music.clear()
        }
        RowLayout {
            spacing: 10
            Btn { glyph: "copy"; text: qsTr("Paste"); onClicked: urls.text = (urls.text ? urls.text.trimEnd() + "\n" : "") + App.clipboard() }
            Btn { glyph: "tag"; text: qsTr("Load and edit before downloading"); enabled: s.links === 1 && !Music.busy; onClicked: Music.analyze(urls.text, s.c.playlist) }
            T { text: s.links > 1 ? qsTr("%n link(s)", "", s.links) : ""; dim: true; Layout.fillWidth: true }
        }
        Bar { visible: Music.busy; busy: true; Layout.fillWidth: true }
        Note { visible: Music.problem !== ""; kind: "bad"; text: Music.problem }
    }
    Card {
        visible: s.loaded
        title: s.info.title ?? ""
        note: [s.info.uploader, s.info.platform, s.list ? qsTranslate("Common", "%n item(s)", "", s.info.entries.length) : s.info.length].filter(Boolean).join(" · ")
        glyph: "tag"
        MetaEditor { id: meta; info: s.info }
        Entries { visible: s.list; entries: s.info.entries ?? []; rows: s.rows; onRowsChanged: s.rows = rows }
    }
    Card {
        title: qsTranslate("Common", "Quality")
        glyph: "music"
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Repeater {
                model: [["original", qsTranslate("Common", "Original"), qsTr("no loss, no conversion")], ["portable", qsTr("For phones"), "MP3 192 kb/s"], ["archival", qsTr("Archival"), qsTr("best source + everything")], ["cd", "CD", qsTr("WAV %1 kHz").arg((44.1).toLocaleString(Qt.locale(), "f", 1))], ["custom", qsTr("Custom"), qsTr("format and bitrate")]]
                Chip { required property var modelData; text: modelData[1]; sub: modelData[2]; on: s.c.profile === modelData[0]; onClicked: s.set("profile", modelData[0]) }
            }
        }
        RowLayout {
            visible: s.custom
            spacing: 14
            Line { label: qsTranslate("Common", "Format"); Select { Layout.fillWidth: true; value: s.c.afmt; options: [{ id: "best", label: qsTranslate("Common", "Original, no loss") }, "mp3", "m4a", "opus", "flac", "wav"]
                onChosen: v => { s.set("afmt", v); if (["flac", "wav"].includes(v) && !App.cfg.warnings.lossless) lossless.open() } } }
            Line { label: qsTranslate("Common", "Bitrate"); Select { Layout.fillWidth: true; value: s.c.abr; enabled: !["best", "flac", "wav"].includes(s.c.afmt); onChosen: v => s.set("abr", v)
                options: [{ id: "auto", label: qsTranslate("Common", "Automatic") }].concat(["320", "256", "192", "128", "96"].map(b => ({ id: b, label: b + " kb/s" }))) } }
        }
    }
    Card {
        title: qsTr("Library layout")
        glyph: "library"
        head: Btn { small: true; flat: true; glyph: "folder"; text: qsTranslate("Common", "Open"); onClicked: App.reveal(App.cfg.audio_dir) }
        RowLayout {
            spacing: 10
            Chip { text: qsTr("Standard"); sub: qsTr("folder per playlist"); on: !s.c.smart; onClicked: s.set("smart", false) }
            Chip { text: qsTr("Smart"); sub: qsTr("by album, no duplicates"); on: s.c.smart; onClicked: s.set("smart", true) }
            T { dim: true; font.pixelSize: 13; wrapMode: Text.Wrap; Layout.fillWidth: true; Layout.leftMargin: 8
                text: s.c.smart ? qsTr("A track is on the disk only once, in its album folder. An M3U8 file keeps the playlist order.") : qsTr("Every playlist has its own folder and tracks are numbered in playlist order.") }
        }
        GridLayout {
            columns: 2
            columnSpacing: 40
            rowSpacing: 4
            Toggle { text: qsTr("Download whole playlists"); on: s.c.playlist; onToggledTo: v => s.set("playlist", v) }
            Toggle { text: qsTr("Save tags"); enabled: s.c.profile !== "archival"; on: s.c.meta || s.c.profile === "archival"; onToggledTo: v => s.set("meta", v) }
            Toggle { text: qsTr("Single tracks into album folders"); on: s.c.singles_albums; onToggledTo: v => s.set("singles_albums", v) }
            Toggle { text: qsTranslate("Common", "Embed cover"); enabled: s.c.profile !== "archival"; on: s.c.cover || s.c.profile === "archival"; onToggledTo: v => s.set("cover", v) }
            Toggle { text: qsTr("Playlist name as the album when missing"); on: s.c.pl_as_album; onToggledTo: v => s.set("pl_as_album", v) }
            Toggle { text: qsTr("Crop cover to a square"); enabled: s.c.cover; on: s.c.square; onToggledTo: v => s.set("square", v) }
            Toggle { text: qsTr("Fill in track number and album from Deezer"); note: qsTr("Sends the title and artist to api.deezer.com"); on: s.c.lookup; onToggledTo: v => s.set("lookup", v) }
            Toggle { text: qsTranslate("Common", "Download again even if the file exists"); on: s.force; onToggledTo: v => s.force = v }
        }
        Line { visible: !s.loaded && s.c.playlist; label: qsTr("Only some playlist items"); Field { Layout.fillWidth: true; text: s.items; placeholderText: qsTr("e.g. 1-5,8 (empty = all)"); onTextEdited: s.items = text } }
    }
    footer: [
        T { dim: true; Layout.fillWidth: true; text: App.cfg.audio_dir },
        Btn { primary: true; implicitHeight: 46; glyph: "download"; enabled: s.loaded ? !s.list || s.rows.length > 0 : s.links > 0
            text: s.list ? qsTranslate("Common", "Download %n item(s)", "", s.rows.length) : s.links > 1 ? qsTranslate("Common", "Add %n link(s)", "", s.links) : qsTranslate("Common", "Download"); onClicked: s.add() }
    ]
    Sheet {
        id: lossless
        title: qsTr("Larger file, same sound")
        note: qsTr("YouTube and most sites deliver lossy audio. Converting to FLAC or WAV only wraps it in a larger file.")
        buttons: [
            Btn { flat: true; text: qsTranslate("Common", "Don't warn again"); onClicked: { App.mute("lossless"); lossless.close() } },
            Btn { primary: true; text: qsTr("Got it"); onClicked: lossless.close() }
        ]
    }
}
