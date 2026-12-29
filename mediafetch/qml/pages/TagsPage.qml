import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs
import kit

Screen {
    id: s
    readonly property var files: Tags.files
    readonly property bool many: files.count > 1
    property string one                 // path of the file being edited alone
    property var shared: ({})
    property var overrides: ({})
    property string cover
    property string fit: "crop"
    property string to: "keep"
    property bool number: false
    property bool fromName: false
    property bool byAlbum: true
    property bool overwrite: false
    readonly property var item: files.items.find(i => i.path === one) ?? (many ? null : files.items[0] ?? null)
    readonly property var values: one ? overrides[one] ?? {} : shared
    readonly property bool ready: files.count > 0 && (cover !== "" || number || fromName || to !== "keep" || Object.keys(shared).length > 0 || Object.values(overrides).some(o => Object.keys(o).length))
    function put(key, value) {
        const next = Object.assign({}, values)
        if (value.trim()) next[key] = value; else delete next[key]
        if (one) overrides = Object.assign({}, overrides, { [one]: next }); else shared = next
    }
    function common(key) {
        const all = new Set(files.items.map(i => i.tags[key] ?? ""))
        return all.size === 1 ? [...all][0] : qsTr("various")
    }
    function reset() { shared = {}; overrides = {}; cover = ""; one = ""; number = false; fromName = false; to = "keep" }
    function tidy(o) { const r = {}; for (const k in o) r[k] = typeof o[k] === "string" ? o[k].trim() : tidy(o[k]); return r }
    function save() {
        Tags.save({ tags: tidy(shared), overrides: tidy(overrides), cover: cover, fit: fit, number: number, from_name: fromName, by_album: byAlbum, overwrite: overwrite, to: to })
        reset(); files.clear(); win.go("queue")
    }
    Connections { target: win; function onArrived(page, payload) { if (page === "tags") { s.reset(); Tags.files.replace(payload) } } }
    back: true
    title: qsTranslate("Common", "Music tags")
    subtitle: qsTr("An empty field keeps the original value. A copy goes to the edited folder, the original stays.")
    glyph: "tag"
    Drop { small: s.files.count > 0; title: qsTr("Drop music or a folder"); note: small ? "" : "MP3, M4A, FLAC, Opus, OGG, WAV"; glyph: "music"; onFiles: u => s.files.add(u) }
    Bar { visible: s.files.loading; busy: true; Layout.fillWidth: true }
    FileRows { source: s.files; visible: s.files.count > 0; glyph: "music"; ordered: s.many; numbered: s.many; selectable: s.many; selected: s.one; onPicked: p => s.one = p }
    Card {
        visible: s.files.count > 0
        title: s.one ? qsTr("Only: %1").arg(s.item?.tags.title || s.item?.name || "") : s.many ? qsTr("Shared by all %n track(s)", "", s.files.count) : qsTr("Details")
        note: s.many ? (s.one ? qsTr("Click the track again to return to the shared details.") : qsTr("Click a track in the list to edit only that one.")) : ""
        glyph: "tag"
        RowLayout {
            spacing: 20
            ColumnLayout {
                Layout.alignment: Qt.AlignTop
                spacing: 8
                Cover { Layout.preferredWidth: 160; Layout.preferredHeight: 160; radius: 12; glyph: "music"; fit: s.fit === "pad"; source: s.cover ? "image://cover/" + s.cover : s.item ? "image://cover/" + s.item.path : s.files.items[0] ? "image://cover/" + s.files.items[0].path : "" }
                Btn { small: true; Layout.fillWidth: true; glyph: s.cover ? "close" : "image"; text: s.cover ? qsTranslate("Common", "Original cover") : qsTr("New cover"); onClicked: s.cover ? s.cover = "" : pick.open() }
                Select { visible: s.cover !== ""; Layout.fillWidth: true; value: s.fit; onChosen: v => s.fit = v; options: [{ id: "crop", label: qsTr("Crop") }, { id: "pad", label: qsTr("Add borders") }] }
            }
            GridLayout {
                columns: 2
                columnSpacing: 14
                rowSpacing: 10
                Repeater {
                    model: [["title", qsTranslate("Common", "Title")], ["artist", qsTranslate("Common", "Artist")], ["album", qsTranslate("Common", "Album")], ["album_artist", qsTranslate("Common", "Album artist")], ["date", qsTranslate("Common", "Year or date")], ["genre", qsTranslate("Common", "Genre")], ["track", qsTranslate("Common", "Track number")], ["disc", qsTr("Disc number")], ["comment", qsTranslate("Common", "Comment")]]
                    Line {
                        id: ln
                        required property var modelData
                        visible: !(s.many && !s.one && ["title", "track"].includes(modelData[0]))
                        Layout.columnSpan: modelData[0] === "comment" ? 2 : 1
                        label: modelData[1]
                        Field { live: true; Layout.fillWidth: true; text: s.values[ln.modelData[0]] ?? ""; placeholderText: (s.item ? s.item.tags[ln.modelData[0]] : s.common(ln.modelData[0])) || "—"
                            onEdited: v => { if (v !== (s.values[ln.modelData[0]] ?? "")) s.put(ln.modelData[0], v) } }
                    }
                }
            }
        }
    }
    Card {
        visible: s.files.count > 0
        title: qsTr("Saving")
        glyph: "save"
        GridLayout {
            columns: 2
            columnSpacing: 40
            rowSpacing: 4
            Toggle { text: qsTr("Number in list order"); on: s.number; onToggledTo: v => s.number = v }
            Toggle { text: qsTr("Title from the file name"); on: s.fromName; onToggledTo: v => s.fromName = v }
            Toggle { text: qsTr("Sort copies into album folders"); enabled: !s.overwrite; on: s.byAlbum; onToggledTo: v => s.byAlbum = v }
            Toggle { text: qsTr("Overwrite the original files"); note: qsTr("No copy, cannot be undone"); on: s.overwrite; onToggledTo: v => s.overwrite = v }
            Line { label: qsTr("Convert to"); Select { Layout.fillWidth: true; value: s.to; onChosen: v => s.to = v; options: [{ id: "keep", label: qsTr("Keep format") }, "mp3", "m4a", "flac", "opus", "ogg", "wav"] } }
            Btn { glyph: "search"; text: qsTr("Fill in from Deezer"); tip: qsTr("Adds the missing album and track number to the original files"); Layout.alignment: Qt.AlignRight | Qt.AlignBottom; onClicked: { Tags.lookup(); win.go("queue") } }
        }
    }
    footer: [
        T { text: s.files.count ? (s.overwrite ? qsTr("Overwrites the originals") : (App.cfg.audio_dir + "/edited").replace(/[\\/]/g, Qt.platform.os === "windows" ? "\\" : "/")) : ""; color: s.overwrite ? Theme.warn : Theme.dim; Layout.fillWidth: true },
        Btn { flat: true; visible: s.files.count > 0; text: qsTranslate("Common", "Clear"); onClicked: { s.reset(); s.files.clear() } },
        Btn { primary: true; implicitHeight: 46; glyph: "save"; enabled: s.ready; text: qsTranslate("Common", "Save"); onClicked: s.overwrite && !App.cfg.warnings.overwrite ? sure.open() : s.save() }
    ]
    FileDialog { id: pick; nameFilters: [qsTranslate("Common", "Images (*.jpg *.jpeg *.png *.webp)")]; onAccepted: s.cover = App.local(selectedFile) }
    Sheet {
        id: sure
        title: qsTr("Overwrite the originals?")
        note: qsTr("The changes go straight into %n file(s) and cannot be undone.", "", s.files.count)
        buttons: [Btn { text: qsTranslate("Common", "Cancel"); onClicked: sure.close() }, Btn { danger: true; text: qsTr("Overwrite and don't ask again"); onClicked: { App.mute("overwrite"); sure.close(); s.save() } }, Btn { primary: true; text: qsTr("Overwrite"); onClicked: { sure.close(); s.save() } }]
    }
}
