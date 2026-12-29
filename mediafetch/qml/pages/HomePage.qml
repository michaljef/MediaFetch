import QtQuick
import QtQuick.Layouts
import kit

Screen {
    id: s
    readonly property var info: Home.info
    readonly property bool loaded: info.kind !== undefined
    readonly property bool list: loaded && info.kind !== "single"
    readonly property var c: App.cfg.media
    property var once: ({})          // choices valid only for this download
    property var rows: []
    function set(key, value) { App.set("media." + key, value) }
    function one(key, value) { once = Object.assign({}, once, { [key]: value }) }
    function go(playlist) { if (url.text.trim()) Home.analyze(url.text, playlist) }
    function options() {
        const o = Object.assign({}, once)
        const t = {}
        for (const k in meta.table) if (Object.keys(meta.table[k]).length) t[k] = meta.table[k]
        o.overrides = t
        o.custom_cover = meta.cover
        if (s.list) { o.rows = rows; delete o.rename }
        if (o.audio_lang === "__all__") o.audio_ids = info.audio_langs.map(a => a.id)
        return o
    }
    function download() {
        Home.start(options())
        win.toast(qsTranslate("Common", "Added to queue"), "ok")
        Home.clear(); url.text = ""
    }
    function addAll() { if (Home.addMany(url.text, {})) { url.text = ""; win.go("queue") } }
    Connections {
        target: win
        function onArrived(page, payload) {
            if (page !== "home") return
            Home.clear()
            url.text = payload.trim()
            if (App.linkCount(payload) <= 1) s.go(false)
            url.forceActiveFocus()
        }
    }
    onInfoChanged: { once = {}; rows = (info.entries ?? []).map(e => e.index); if (info.kind === "search") rows = [] }

    Item { visible: !s.loaded; Layout.fillWidth: true; Layout.preferredHeight: Math.max(30, s.flick.height * 0.17) }
    ColumnLayout {
        visible: !s.loaded
        Layout.alignment: Qt.AlignHCenter
        spacing: 6
        Image { source: "../../assets/icon.png"; sourceSize: Qt.size(192, 192); Layout.preferredWidth: 78; Layout.preferredHeight: 78; Layout.alignment: Qt.AlignHCenter; mipmap: true }
        T { text: qsTr("What shall we download?"); font.family: Theme.display; font.pixelSize: 38; font.weight: Font.Bold; Layout.alignment: Qt.AlignHCenter; Layout.topMargin: 8 }
        T { text: qsTr("Paste a link to a video, music or a playlist. Or type what you are looking for."); dim: true; font.pixelSize: 15; Layout.alignment: Qt.AlignHCenter; Layout.bottomMargin: 16 }
    }
    RowLayout {
        spacing: 10
        Layout.fillWidth: true
        Layout.maximumWidth: s.loaded ? 10000 : 760
        Layout.topMargin: s.loaded ? 24 : 0
        Layout.alignment: Qt.AlignHCenter
        Field {
            id: url
            big: true; glyph: "link"
            Layout.fillWidth: true
            placeholderText: qsTr("https://… or a title")
            focus: true
            onAccepted: App.linkCount(text) > 1 ? s.addAll() : s.go(false)
            Component.onCompleted: forceActiveFocus()
        }
        Btn { implicitHeight: 54; implicitWidth: 54; glyph: "copy"; tip: qsTr("Paste from clipboard"); visible: url.text === ""; onClicked: { url.text = App.clipboard(); if (App.linkCount(url.text) === 1) s.go(false) } }
        Btn { implicitHeight: 54; implicitWidth: 54; glyph: "close"; tip: qsTr("Start over"); visible: url.text !== "" || s.loaded; onClicked: { Home.clear(); url.text = ""; url.forceActiveFocus() } }
        Btn {
            readonly property int links: App.linkCount(url.text)
            implicitHeight: 54; primary: true
            enabled: url.text.trim() !== "" && !Home.busy
            glyph: links > 1 ? "plus" : links ? "right" : "search"
            text: links > 1 ? qsTranslate("Common", "Add %n link(s)", "", links) : links || !url.text ? qsTranslate("Common", "Load") : qsTranslate("Common", "Search")
            onClicked: links > 1 ? s.addAll() : s.go(false)
        }
    }
    RowLayout {
        visible: !s.loaded
        Layout.alignment: Qt.AlignHCenter
        Layout.topMargin: 4
        spacing: 12
        Segmented { value: s.c.mode; onChosen: v => s.set("mode", v)
            options: [{ id: "video", label: qsTranslate("Common", "Video"), glyph: "film" }, { id: "audio", label: qsTranslate("Common", "Audio"), glyph: "music" }, { id: "other", label: qsTr("Extras only"), glyph: "file" }] }
        Btn { text: qsTr("Download right away"); glyph: "download"; enabled: App.linkCount(url.text) > 0; tip: qsTr("No preview, with the settings used last"); onClicked: s.addAll() }
    }
    Bar { visible: Home.busy; busy: true; Layout.fillWidth: true; Layout.maximumWidth: 760; Layout.alignment: Qt.AlignHCenter; Layout.topMargin: 10 }
    Note { visible: Home.problem !== ""; kind: "bad"; text: Home.problem; Layout.maximumWidth: s.loaded ? 10000 : 760; Layout.alignment: Qt.AlignHCenter
        actions: [Btn { small: true; text: qsTranslate("Common", "Sign-in"); onClicked: win.go("settings", "login") }, Btn { small: true; text: qsTranslate("Common", "Try again"); onClicked: s.go(false) }] }
    Note { visible: App.missing.length > 0 && !s.loaded; text: qsTr("Missing: %1. Downloads will not work properly without it.").arg(App.missing.join(", ")); Layout.maximumWidth: 760; Layout.alignment: Qt.AlignHCenter
        actions: Btn { small: true; text: qsTranslate("Common", "Install"); onClicked: win.go("settings", "components") } }

    // ---- what was found
    Card {
        visible: s.loaded && s.info.kind !== "search"
        RowLayout {
            spacing: 20
            Cover { source: s.info.thumb ?? ""; Layout.preferredWidth: 224; Layout.preferredHeight: 126; radius: 12
                Rectangle { visible: !!s.info.length; anchors { right: parent.right; bottom: parent.bottom; margins: 8 } width: len.implicitWidth + 12; height: 22; radius: 6; color: "#CC000000"
                    T { id: len; anchors.centerIn: parent; text: s.info.length ?? ""; color: "white"; font.pixelSize: 12 } } }
            ColumnLayout {
                Layout.alignment: Qt.AlignTop
                spacing: 6
                T { text: s.info.title ?? ""; font.family: Theme.display; font.pixelSize: 21; font.weight: Font.Bold; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; Layout.fillWidth: true }
                T { dim: true; Layout.fillWidth: true
                    text: [s.info.uploader, s.info.platform, s.list ? qsTranslate("Common", "%n item(s)", "", s.info.entries.length) : "", s.info.live ? qsTr("live") : "",
                        s.info.views ? qsTr("Views: %1").arg(Number(s.info.views).toLocaleString(Qt.locale(), "f", 0)) : ""].filter(Boolean).join("  ·  ") }
                T { visible: !s.list && !!s.info.description; text: (s.info.description ?? "").replace(/\s+/g, " "); dim: true; font.pixelSize: 13; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; Layout.fillWidth: true }
                RowLayout {
                    Layout.topMargin: 4
                    spacing: 8
                    Btn { small: true; visible: !s.list && !!s.info.hasList; glyph: "list"; text: qsTr("Load the whole playlist"); onClicked: s.go(true) }
                    Btn { small: true; glyph: "music"; text: qsTr("To music library"); onClicked: { const u = s.info.url; Home.clear(); url.text = ""; win.go("music", u) } }
                    Btn { small: true; flat: true; visible: !s.list; glyph: "list"; text: qsTr("Formats"); onClicked: win.go("inspect", s.info.url) }
                }
            }
        }
    }
    Card {
        visible: s.list
        title: s.info.kind === "search" ? qsTr("Search results") : qsTr("Items")
        note: s.info.kind === "search" ? qsTr("Choose what to download. Every result becomes its own queue item.") : ""
        glyph: "list"
        Entries { entries: s.info.entries ?? []; rows: s.rows; onRowsChanged: s.rows = rows }
    }

    Card {
        visible: s.loaded
        RowLayout {
            spacing: 14
            Segmented { value: s.c.mode; onChosen: v => s.set("mode", v)
                options: [{ id: "video", label: qsTranslate("Common", "Video"), glyph: "film" }, { id: "audio", label: qsTranslate("Common", "Audio"), glyph: "music" }, { id: "other", label: qsTr("Extras only"), glyph: "file" }] }
            T { visible: s.c.mode === "other"; text: qsTr("Saves the thumbnail, subtitles, description or JSON without the video itself."); dim: true; Layout.fillWidth: true }
        }
        Line {
            visible: s.c.mode === "video"
            label: qsTranslate("Common", "Quality")
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: [["best", qsTr("Best"), ""], ["2160", "4K", "2160p"], ["1440", "2K", "1440p"], ["1080", "Full HD", "1080p"], ["720", "HD", "720p"], ["480", "480p", qsTr("smaller")], ["360", "360p", qsTr("smallest")]]
                    Chip {
                        required property var modelData
                        readonly property int most: s.info.heights?.[0] ?? 0
                        text: modelData[1]
                        sub: modelData[0] === "best" && most ? most + "p" : modelData[2] || qsTr("whatever is available")
                        on: s.c.height === modelData[0]
                        visible: s.list || !most || modelData[0] === "best" || on || most >= Number(modelData[0]) * 0.8
                        onClicked: s.set("height", modelData[0])
                    }
                }
            }
        }
        GridLayout {
            columns: 4
            columnSpacing: 14
            rowSpacing: 12
            visible: s.c.mode !== "other"
            Line { visible: s.c.mode === "video"; label: qsTranslate("Common", "File"); Select { Layout.fillWidth: true; value: s.c.container; onChosen: v => s.set("container", v)
                options: [{ id: "mp4", label: qsTr("MP4 (plays everywhere)") }, { id: "mkv", label: "MKV" }, { id: "webm", label: "WebM" }, { id: "mov", label: "MOV" }, { id: "avi", label: "AVI" }, { id: "auto", label: qsTranslate("Common", "Same as source") }] } }
            Line { visible: s.c.mode === "video"; label: qsTr("Codec"); Select { Layout.fillWidth: true; value: s.c.vcodec; onChosen: v => s.set("vcodec", v)
                options: [{ id: "auto", label: qsTranslate("Common", "Automatic") }, { id: "h264", label: "H.264" }, { id: "h265", label: "H.265" }, { id: "vp9", label: "VP9" }, { id: "av01", label: "AV1" }] } }
            Line { visible: s.c.mode === "audio"; label: qsTranslate("Common", "Format"); Select { Layout.fillWidth: true; value: s.c.afmt; onChosen: v => s.set("afmt", v)
                options: [{ id: "best", label: qsTranslate("Common", "Original, no loss") }, "mp3", "m4a", "opus", "flac", "wav"] } }
            Line { visible: s.c.mode === "audio"; label: qsTranslate("Common", "Bitrate"); Select { Layout.fillWidth: true; value: s.c.abr; onChosen: v => s.set("abr", v); enabled: !["best", "flac", "wav"].includes(s.c.afmt)
                options: [{ id: "auto", label: qsTranslate("Common", "Automatic") }].concat(["320", "256", "192", "128", "96"].map(b => ({ id: b, label: b + " kb/s" }))) } }
            Line { visible: (s.info.audio_langs ?? []).length > 1; label: qsTr("Audio language"); Select { Layout.fillWidth: true; value: s.once.audio_lang ?? "default"; onChosen: v => s.one("audio_lang", v)
                options: [{ id: "default", label: qsTranslate("Common", "Default") }].concat(s.c.mode === "video" ? [{ id: "__all__", label: qsTr("All tracks") }] : [], (s.info.audio_langs ?? []).map(a => ({ id: a.lang, label: a.lang }))) } }
            Line { visible: s.c.mode === "video"; label: qsTr("Encode afterwards"); Select { Layout.fillWidth: true; value: s.c.encode_profile; onChosen: v => s.set("encode_profile", v)
                options: [{ id: "", label: qsTr("No") }].concat(Encode.profiles.map(p => ({ id: p.id, label: p.name }))) } }
        }
        Note { visible: s.c.mode === "video" && s.c.encode_profile !== "" && !Encode.ready; text: qsTr("HandBrakeCLI is missing, encoding would fail."); actions: Btn { small: true; text: qsTranslate("Common", "Install"); onClicked: win.go("settings", "components") } }
        Note { visible: s.c.mode === "audio" && ["flac", "wav"].includes(s.c.afmt); text: qsTr("The source is usually lossy. FLAC and WAV make the file larger, not better.") }
    }

    Fold {
        visible: s.loaded && s.c.mode !== "other"
        title: qsTr("Edit metadata before downloading")
        note: meta.touched ? qsTr("Your own values are set") : qsTr("Title, artist, album, cover. An empty field keeps the value from the source.")
        glyph: "tag"
        MetaEditor { id: meta; info: s.info }
        Line { visible: !s.list; label: qsTr("File name"); Field { Layout.fillWidth: true; text: s.once.rename ?? ""; placeholderText: qsTr("Automatic, from the title"); onEdited: v => s.one("rename", v) } }
    }
    Fold {
        visible: s.loaded
        open: s.c.mode === "other"
        title: qsTr("Subtitles and extras")
        note: [s.c.subs ? qsTr("subtitles") : "", s.c.thumb ? qsTr("thumbnail") : "", s.c.description ? qsTr("description") : "", s.c.infojson ? "JSON" : "", s.c.comments ? qsTr("comments") : ""].filter(Boolean).join(", ") || qsTr("Subtitles, thumbnail, description, JSON, comments")
        glyph: "file"
        GridLayout {
            columns: 2
            columnSpacing: 40
            rowSpacing: 4
            Toggle { text: qsTranslate("Common", "Subtitles"); on: s.c.subs; onToggledTo: v => s.set("subs", v)
                note: (s.info.subs ?? []).length ? qsTr("Available: %1").arg(s.info.subs.slice(0, 12).join(", ")) : (s.info.auto_subs ?? []).length ? qsTr("Automatic only") : "" }
            Toggle { text: qsTr("Thumbnail as a file"); on: s.c.thumb; onToggledTo: v => s.set("thumb", v) }
            Toggle { text: qsTr("Automatic subtitles too"); enabled: s.c.subs; on: s.c.sub_auto; onToggledTo: v => s.set("sub_auto", v) }
            Toggle { text: qsTr("Description to .description"); on: s.c.description; onToggledTo: v => s.set("description", v) }
            Toggle { text: qsTr("Embed subtitles in the video"); enabled: s.c.subs && s.c.mode === "video"; on: s.c.sub_embed; onToggledTo: v => s.set("sub_embed", v) }
            Toggle { text: qsTr("All details to JSON"); on: s.c.infojson; onToggledTo: v => s.set("infojson", v) }
            Line { visible: s.c.subs; label: qsTr("Subtitle languages")
                Field { Layout.fillWidth: true; text: s.c.sub_langs; placeholderText: "cs,en"; onEdited: v => s.set("sub_langs", v) } }
            Toggle { text: qsTr("Comments (saved to JSON, can take a while)"); on: s.c.comments; onToggledTo: v => s.set("comments", v) }
            Line { visible: s.c.subs; label: qsTr("Subtitle format")
                Select { Layout.fillWidth: true; value: s.c.sub_format; onChosen: v => s.set("sub_format", v); options: ["srt", "vtt", "ass", { id: "best", label: qsTranslate("Common", "Original") }] } }
            Line { visible: s.c.thumb; label: qsTr("Thumbnail format")
                Select { Layout.fillWidth: true; value: s.c.thumb_format; onChosen: v => s.set("thumb_format", v); options: [{ id: "original", label: qsTranslate("Common", "Original") }, "jpg", "png", "webp"] } }
        }
    }
    Fold {
        visible: s.loaded
        title: qsTr("Trim and more options")
        note: qsTr("Part of the video, SponsorBlock, tag embedding, name template, yt-dlp arguments")
        glyph: "settings"
        GridLayout {
            visible: s.c.mode !== "other"
            columns: 2
            columnSpacing: 40
            rowSpacing: 8
            Line { label: qsTranslate("Common", "From"); Field { Layout.fillWidth: true; text: s.once.start ?? ""; placeholderText: "0:00"; onEdited: v => s.one("start", v) } }
            Line { label: qsTranslate("Common", "To"); Field { Layout.fillWidth: true; text: s.once.end ?? ""; placeholderText: s.info.length || qsTranslate("Common", "end"); onEdited: v => s.one("end", v) } }
            Toggle { text: qsTr("Save tags to the file"); on: s.c.meta; onToggledTo: v => s.set("meta", v) }
            Toggle { text: qsTranslate("Common", "Embed cover"); on: s.c.cover; onToggledTo: v => s.set("cover", v) }
            Toggle { text: qsTr("Chapters"); on: s.c.chapters; onToggledTo: v => s.set("chapters", v) }
            Toggle { text: qsTr("Cut out sponsors"); note: "SponsorBlock"; on: s.c.sponsorblock; onToggledTo: v => s.set("sponsorblock", v) }
            Toggle { text: qsTranslate("Common", "Download again even if the file exists"); on: s.once.force ?? false; onToggledTo: v => s.one("force", v) }
        }
        Line { label: qsTranslate("Common", "Save to")
            FolderField { value: s.once.dest ?? App.cfg.video_dir; onChosen: v => s.one("dest", v) } }
        Line { label: qsTr("Name template")
            Field { Layout.fillWidth: true; text: s.c.template; placeholderText: "%(uploader)s/%(title)s [%(id)s].%(ext)s"; onEdited: v => s.set("template", v) } }
        Line { label: qsTr("Extra yt-dlp arguments")
            Field { Layout.fillWidth: true; text: s.c.args; placeholderText: "--retries 10"; font.family: Theme.mono; onEdited: v => s.set("args", v) } }
    }

    footed: loaded
    footer: [
        T {
            visible: s.loaded
            dim: true
            Layout.fillWidth: true
            text: s.c.mode === "video" ? qsTranslate("Common", "Video") + " · " + (s.c.height === "best" ? qsTr("best quality") : s.c.height + "p") + " · " + s.c.container.toUpperCase()
                : s.c.mode === "audio" ? qsTranslate("Common", "Audio") + " · " + (s.c.afmt === "best" ? qsTr("original format") : s.c.afmt.toUpperCase()) : qsTr("Extras only")
        },
        Btn {
            visible: s.loaded
            primary: true; implicitHeight: 46; glyph: "download"
            enabled: !s.list || s.rows.length > 0
            text: s.list ? qsTranslate("Common", "Download %n item(s)", "", s.rows.length) : qsTranslate("Common", "Download")
            onClicked: s.download()
        }
    ]
    Component.onCompleted: Encode.load()
}
