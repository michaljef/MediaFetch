import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import kit

Screen {
    id: s
    readonly property var info: Inspect.info
    readonly property bool loaded: info.kind === "single"
    property string kind: "all"
    property var chosen: []       // format ids; one with video, any number with audio only
    readonly property var table: { const t = {}; (info.formats ?? []).forEach(f => t[f.id] = f); return t }
    onInfoChanged: chosen = []
    function pick(f) {
        if (chosen.includes(f.id)) chosen = chosen.filter(i => i !== f.id)
        else if (f.kind === "av") chosen = [f.id]
        else chosen = chosen.filter(i => table[i].kind !== "av" && (f.kind !== "video" || table[i].kind !== "video")).concat([f.id])
    }
    function download() {
        const v = chosen.filter(i => table[i].kind !== "audio"), a = chosen.filter(i => table[i].kind === "audio")
        Inspect.start({ mode: v.length ? "video" : "audio", afmt: "best", format_id: v.concat(a).join("+"), container: v.length ? "mkv" : "auto", encode_profile: "" })
        win.toast(qsTranslate("Common", "Added to queue"), "ok"); win.go("queue")
    }
    Connections { target: win; function onArrived(page, payload) { if (page === "inspect") { url.text = payload; Inspect.analyze(payload, false) } } }
    back: true
    fill: loaded
    title: qsTranslate("Common", "Format inspector")
    subtitle: loaded ? info.title : qsTr("Everything the source offers and in what quality")
    glyph: "list"
    RowLayout {
        spacing: 10
        Field { id: url; Layout.fillWidth: true; glyph: "link"; placeholderText: "https://…"; onAccepted: Inspect.analyze(text, false) }
        Btn { primary: true; text: qsTranslate("Common", "Load"); enabled: App.linkCount(url.text) > 0 && !Inspect.busy; onClicked: Inspect.analyze(url.text, false) }
    }
    Bar { visible: Inspect.busy; busy: true; Layout.fillWidth: true }
    Note { visible: Inspect.problem !== ""; kind: "bad"; text: Inspect.problem }
    Note { visible: s.info.kind === "playlist"; text: qsTr("This is a playlist. Paste a link to a single video.") }
    Segmented { visible: s.loaded; value: s.kind; onChosen: v => s.kind = v; options: [{ id: "all", label: qsTranslate("Common", "All") }, { id: "av", label: qsTr("Picture and sound") }, { id: "video", label: qsTr("Picture only") }, { id: "audio", label: qsTr("Sound only") }] }
    RowLayout {
        visible: s.loaded
        Layout.leftMargin: 44
        Layout.rightMargin: 22
        spacing: 12
        Repeater { model: [["ID", 90], [qsTr("Type"), 50], [qsTr("Resolution"), 110], ["FPS", 40], [qsTranslate("Common", "Picture"), 110], [qsTranslate("Common", "Audio"), 100], [qsTr("Bitrate"), 70], [qsTr("Size"), 80]]
            T { required property var modelData; text: modelData[0]; dim: true; font.pixelSize: 12; Layout.preferredWidth: modelData[1] } }
        T { text: qsTr("Note"); dim: true; font.pixelSize: 12; Layout.fillWidth: true }
    }
    ListView {
        visible: s.loaded
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        spacing: 2
        model: (s.info.formats ?? []).filter(f => f.kind !== "other" && (s.kind === "all" || f.kind === s.kind))
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: Scroll {}
        delegate: Rectangle {
            id: d
            required property var modelData
            readonly property bool on: s.chosen.includes(modelData.id)
            width: ListView.view.width - 10
            height: 38
            radius: 8
            color: on ? Qt.alpha(Theme.accent, 0.16) : h.hovered ? Theme.inner : "transparent"
            HoverHandler { id: h; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: s.pick(d.modelData) }
            RowLayout {
                anchors { fill: parent; leftMargin: 10; rightMargin: 12 }
                spacing: 12
                Tick { on: d.on; onToggledTo: s.pick(d.modelData); Accessible.name: d.modelData.id }
                Repeater { model: [[d.modelData.id, 90], [d.modelData.ext, 50], [d.modelData.res, 110], [d.modelData.fps || "", 40], [d.modelData.vcodec, 110], [d.modelData.acodec, 100], [d.modelData.tbr ? d.modelData.tbr + " kb/s" : "", 70], [d.modelData.sizeText, 80]]
                    T { required property var modelData; text: modelData[0] ?? ""; font.pixelSize: 13; Layout.preferredWidth: modelData[1] } }
                T { text: [d.modelData.hdr && d.modelData.hdr !== "SDR" ? d.modelData.hdr : "", d.modelData.lang, d.modelData.note].filter(Boolean).join(" · "); dim: true; font.pixelSize: 12; Layout.fillWidth: true }
            }
        }
    }
    footed: loaded
    footer: [
        T { visible: s.loaded; dim: true; Layout.fillWidth: true; text: s.chosen.length ? s.chosen.join(" + ") : qsTr("Choose a format, or picture and sound separately") },
        Btn { visible: s.loaded; primary: true; implicitHeight: 46; glyph: "download"; enabled: s.chosen.length > 0; text: qsTr("Download selected"); onClicked: s.download() }
    ]
}
