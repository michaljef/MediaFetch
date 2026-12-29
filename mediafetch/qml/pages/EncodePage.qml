import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs
import kit

Screen {
    id: s
    readonly property var files: Encode.files
    readonly property var profile: Encode.profiles.find(p => p.id === App.cfg.encode.profile) ?? Encode.profiles[0]
    property var edits: ({})
    readonly property bool changed: Object.keys(edits).length > 0
    readonly property var v: Object.assign({}, profile.settings, edits)
    readonly property bool preset: v.preset !== ""
    property string dest
    property string template
    property bool skip: true
    function put(key, value) {
        const e = Object.assign({}, edits)
        if (profile.settings[key] === value) delete e[key]; else e[key] = value
        if (key === "encoder") e.speed = ""
        edits = e
    }
    function pickProfile(id) { edits = {}; App.set("encode.profile", id) }
    onVChanged: Encode.loadSpeeds(v.encoder)
    Connections { target: win; function onArrived(page, payload) { if (page === "encode") Encode.files.add(payload) } }
    Component.onCompleted: { Encode.load(); Encode.loadSpeeds(v.encoder) }
    onVisibleChanged: if (visible) Encode.load()
    back: true
    title: qsTranslate("Common", "Video encoder")
    subtitle: qsTr("HandBrake. The original is never overwritten.")
    glyph: "chip"
    Note { visible: !Encode.ready; text: qsTr("The encoder needs HandBrakeCLI (about 25 MB, from the official GitHub)."); actions: Btn { small: true; primary: true; text: qsTranslate("Common", "Install"); onClicked: { App.install("handbrake"); win.go("queue") } } }
    Drop { small: s.files.count > 0; title: qsTr("Drop videos or a folder"); note: small ? "" : qsTr("Every video becomes its own queue item"); onFiles: u => s.files.add(u) }
    Bar { visible: s.files.loading; busy: true; Layout.fillWidth: true }
    FileRows { source: s.files; visible: s.files.count > 0 }
    Card {
        title: qsTr("Profile")
        glyph: "chip"
        head: [
            Btn { small: true; flat: true; text: qsTranslate("Common", "Load"); onClicked: load.open() },
            Btn { small: true; flat: true; text: qsTr("Export"); onClicked: store.open() },
            Btn { small: true; flat: true; danger: true; visible: !s.profile.builtin; text: qsTr("Delete"); onClicked: { const id = s.profile.id; s.pickProfile("h264"); Encode.deleteProfile(id) } }
        ]
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Repeater { model: Encode.profiles; Chip { required property var modelData; text: modelData.name; on: s.profile.id === modelData.id; onClicked: s.pickProfile(modelData.id) } }
        }
        RowLayout {
            visible: s.changed
            spacing: 10
            T { text: qsTr("Changed for this batch only."); dim: true; Layout.fillWidth: true }
            Btn { small: true; text: qsTr("Undo"); onClicked: s.edits = {} }
            Btn { small: true; glyph: "save"; text: qsTr("Save as profile"); onClicked: { name.text = ""; saver.open() } }
        }
    }
    Card {
        title: qsTranslate("Common", "Picture")
        glyph: "film"
        GridLayout {
            columns: 3
            uniformCellWidths: true
            columnSpacing: 14
            rowSpacing: 12
            Line { Layout.columnSpan: 3; label: qsTr("HandBrake preset"); Select { Layout.fillWidth: true; value: s.v.preset; onChosen: x => { s.put("preset", x); if (x !== s.profile.settings.preset) s.put("preset_file", "") }
                options: [{ id: "", label: qsTr("None, I'll set it up") }].concat(s.v.preset && !(Encode.caps.presets ?? []).includes(s.v.preset) ? [s.v.preset] : [], Encode.caps.presets ?? []) } }
            Line { visible: !s.preset; label: qsTr("Encoder"); Select { Layout.fillWidth: true; value: s.v.encoder; onChosen: x => s.put("encoder", x); options: Encode.caps.encoders ?? [] } }
            Line { visible: !s.preset; label: qsTr("Speed"); Select { Layout.fillWidth: true; value: s.v.speed; onChosen: x => s.put("speed", x); options: [{ id: "", label: qsTranslate("Common", "Default") }].concat(Encode.speeds[s.v.encoder] ?? []) } }
            Line { visible: !s.preset; label: qsTr("Rate control"); Select { Layout.fillWidth: true; value: s.v.rate_mode; onChosen: x => s.put("rate_mode", x); options: [{ id: "quality", label: qsTr("Constant quality") }, { id: "bitrate", label: qsTr("Average bitrate") }] } }
            Line { visible: !s.preset && s.v.rate_mode === "quality"; Layout.columnSpan: 3; label: qsTr("Quality %1 (lower number = better picture, larger file)").arg(s.v.quality)
                Knob { Layout.fillWidth: true; from: 0; to: 51; stepSize: 1; value: s.v.quality; onMoved: s.put("quality", Math.round(value)) } }
            Line { visible: !s.preset && s.v.rate_mode === "bitrate"; label: qsTr("Video bitrate (kb/s)"); Field { Layout.fillWidth: true; text: s.v.bitrate; validator: IntValidator { bottom: 100; top: 200000 } onEdited: x => s.put("bitrate", Number(x)) } }
            Toggle { visible: !s.preset && s.v.rate_mode === "bitrate"; Layout.columnSpan: 2; text: qsTr("Two passes"); on: s.v.multipass; onToggledTo: x => s.put("multipass", x) }
            Line { visible: !s.preset; label: qsTranslate("Common", "Picture height"); Select { Layout.fillWidth: true; value: s.v.height; onChosen: x => s.put("height", x); options: [{ id: "source", label: qsTranslate("Common", "Same as source") }, "2160", "1440", "1080", "720", "576", "480"] } }
            Line { visible: !s.preset; label: qsTr("Frames per second"); Select { Layout.fillWidth: true; value: s.v.fps; onChosen: x => { s.put("fps", x); s.put("fps_mode", x === "source" ? "vfr" : "pfr") } options: [{ id: "source", label: qsTranslate("Common", "Same as source") }, "23.976", "24", "25", "29.97", "30", "50", "59.94", "60"] } }
            Line { label: qsTranslate("Common", "File"); Select { Layout.fillWidth: true; value: s.v.container; onChosen: x => s.put("container", x); options: [{ id: "mp4", label: "MP4" }, { id: "mkv", label: "MKV" }, { id: "webm", label: "WebM" }] } }
        }
    }
    Fold {
        visible: !s.preset
        title: qsTr("Audio, subtitles and filters")
        note: qsTr("Tracks, crop, deinterlacing, denoising, rotation")
        glyph: "settings"
        GridLayout {
            columns: 3
            uniformCellWidths: true
            columnSpacing: 14
            rowSpacing: 12
            Line { label: qsTr("Audio codec"); Select { Layout.fillWidth: true; value: s.v.aencoder; onChosen: x => s.put("aencoder", x); options: (Encode.caps.audio ?? []).map(a => a === "copy" ? ({ id: a, label: qsTranslate("Common", "Unchanged") }) : a) } }
            Line { label: qsTr("Audio bitrate (kb/s)"); Select { Layout.fillWidth: true; enabled: !s.v.aencoder.startsWith("flac") && s.v.aencoder !== "copy"; value: String(s.v.abitrate); onChosen: x => s.put("abitrate", Number(x)); options: ["96", "128", "160", "192", "256", "320"] } }
            Line { label: qsTr("Audio tracks"); Select { Layout.fillWidth: true; value: s.v.audio; onChosen: x => s.put("audio", x); options: [{ id: "first", label: qsTr("First", "audio or subtitle track") }, { id: "all", label: qsTr("All", "audio or subtitle tracks") }, { id: "none", label: qsTr("None", "audio or subtitle tracks") }] } }
            Line { label: qsTranslate("Common", "Subtitles"); Select { Layout.fillWidth: true; value: s.v.subs; onChosen: x => s.put("subs", x); options: [{ id: "none", label: qsTr("None", "audio or subtitle tracks") }, { id: "all", label: qsTr("All", "audio or subtitle tracks") }, { id: "burn", label: qsTr("Burn in the first one") }] } }
            Line { label: qsTr("Crop borders"); Select { Layout.fillWidth: true; value: s.v.crop; onChosen: x => s.put("crop", x); options: [{ id: "auto", label: qsTr("Automatic", "crop") }, { id: "none", label: qsTr("None", "crop") }] } }
            Line { label: qsTr("Denoise"); Select { Layout.fillWidth: true; value: s.v.denoise; onChosen: x => s.put("denoise", x); options: [{ id: "off", label: qsTr("Off") }, { id: "light", label: qsTr("Light", "denoise strength") }, { id: "medium", label: qsTr("Medium", "denoise strength") }, { id: "strong", label: qsTr("Strong", "denoise strength") }] } }
            Line { label: qsTr("Rotation"); Select { Layout.fillWidth: true; value: s.v.rotate; onChosen: x => s.put("rotate", x); options: [{ id: "0", label: qsTr("None", "audio or subtitle tracks") }, { id: "90", label: "90°" }, { id: "180", label: "180°" }, { id: "270", label: "270°" }] } }
        }
        GridLayout {
            columns: 2
            columnSpacing: 40
            rowSpacing: 4
            Toggle { text: qsTr("Keep chapters"); on: s.v.chapters; onToggledTo: x => s.put("chapters", x) }
            Toggle { text: qsTr("Deinterlace"); on: s.v.deinterlace; onToggledTo: x => s.put("deinterlace", x) }
            Toggle { text: qsTr("Fast start on the web (MP4)"); on: s.v.optimize; onToggledTo: x => s.put("optimize", x) }
            Toggle { text: qsTr("Black and white"); on: s.v.grayscale; onToggledTo: x => s.put("grayscale", x) }
        }
    }
    Card {
        title: qsTranslate("Common", "Save to")
        glyph: "folder"
        FolderField { value: s.dest; hint: qsTranslate("Common", "Next to the original file"); clearable: true; onChosen: v => s.dest = v }
        Line { label: qsTr("Name: {name}, {profile}, {encoder}, {height}"); Field { Layout.fillWidth: true; text: s.template; placeholderText: "{name} [{profile}]"; onEdited: x => s.template = x } }
        Toggle { text: qsTr("Skip when the output already exists"); on: s.skip; onToggledTo: v => s.skip = v }
    }
    footer: [
        T { text: s.files.count ? qsTranslate("Common", "%n file(s)", "", s.files.count) : ""; dim: true; Layout.fillWidth: true },
        Btn { flat: true; visible: s.files.count > 0; text: qsTranslate("Common", "Clear"); onClicked: s.files.clear() },
        Btn { primary: true; implicitHeight: 46; glyph: "plus"; enabled: s.files.count > 0 && Encode.ready; text: qsTr("Add to queue")
            onClicked: { Encode.start({ profile: s.profile.id, settings: s.changed ? s.edits : null, dest: s.dest, template: s.template, skip: s.skip }); win.go("queue") } }
    ]
    FileDialog { id: load; nameFilters: [qsTr("MediaFetch or HandBrake profile (*.json)")]; onAccepted: { const id = Encode.importProfile(selectedFile); if (id) s.pickProfile(id) } }
    FileDialog { id: store; fileMode: FileDialog.SaveFile; defaultSuffix: "json"; nameFilters: ["JSON (*.json)"]; onAccepted: Encode.exportProfile(s.profile.id, selectedFile) }
    Sheet {
        id: saver
        title: qsTr("Save as profile")
        onOpened: name.forceActiveFocus()
        Field { id: name; Layout.fillWidth: true; placeholderText: qsTr("Profile name"); onAccepted: ok.clicked() }
        buttons: [Btn { text: qsTranslate("Common", "Cancel"); onClicked: saver.close() },
            Btn { id: ok; primary: true; text: qsTranslate("Common", "Save"); enabled: name.text.trim() !== ""; onClicked: { const id = Encode.saveProfile(name.text, s.v); if (id) { s.pickProfile(id); saver.close() } } }]
    }
}
