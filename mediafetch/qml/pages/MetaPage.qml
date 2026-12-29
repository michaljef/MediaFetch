import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs
import QtQuick.Controls.Basic
import kit

Screen {
    id: s
    readonly property var d: Meta.data
    readonly property bool loaded: d.path !== undefined
    property var basic: ({})
    property var tags: ({})
    readonly property bool touched: Object.keys(basic).length + Object.keys(tags).length > 0
    onDChanged: { basic = {}; tags = {} }
    function putBasic(id, now, value) { const b = Object.assign({}, basic); if (now === value) delete b[id]; else b[id] = value; basic = b }
    function putTag(key, now, value) { const b = Object.assign({}, tags); if (now === value) delete b[key]; else b[key] = value; tags = b }
    Connections { target: win; function onArrived(page, payload) { if (page === "meta") Meta.load(payload) } }
    back: true
    title: qsTranslate("Common", "File metadata")
    subtitle: loaded ? d.name + "  ·  " + d.facts.join("  ·  ") : qsTr("Photos, videos, music and PDFs. A backup is made before every change.")
    glyph: "file"
    actions: [
        Btn { visible: !!s.d.undo; glyph: "retry"; text: qsTr("Undo: %1").arg(s.d.undo ?? ""); enabled: !Meta.busy; onClicked: Meta.act("undo", null) },
        Btn { visible: s.loaded; glyph: "close"; tip: qsTr("Close file"); onClicked: Meta.clear() }
    ]
    Note { visible: !Meta.ready; text: qsTr("Photos and PDFs need ExifTool."); actions: Btn { small: true; primary: true; text: qsTranslate("Common", "Install"); onClicked: win.go("settings", "components") } }
    Drop { small: s.loaded; single: true; title: s.loaded ? qsTr("Open another file") : qsTr("Drop a file"); note: small ? "" : qsTr("JPG, HEIC, PNG, RAW, MP4, MOV, MP3, PDF and more"); glyph: "file"; onFiles: u => Meta.load(u) }
    Bar { visible: Meta.busy; busy: true; Layout.fillWidth: true }
    Repeater { model: s.d.warnings ?? []; Note { required property string modelData; text: modelData } }
    Card {
        visible: s.loaded
        title: qsTr("Basic details")
        glyph: "tag"
        GridLayout {
            columns: 2
            columnSpacing: 14
            rowSpacing: 10
            Repeater {
                model: s.d.basic ?? []
                Line {
                    id: ln
                    required property var modelData
                    label: modelData.label
                    Layout.columnSpan: modelData.type === "area" ? 2 : 1
                    Field { live: true; visible: ln.modelData.type !== "area"; Layout.fillWidth: true; text: ln.modelData.value; onEdited: v => s.putBasic(ln.modelData.id, ln.modelData.value, v)
                        placeholderText: ({ date: "2026-12-24 18:30", gps: "50.087, 14.421", rating: "0-5" })[ln.modelData.type] ?? "" }
                    Area { visible: ln.modelData.type === "area"; Layout.fillWidth: true; text: ln.modelData.value; implicitHeight: 74; area.onTextChanged: if (area.activeFocus) s.putBasic(ln.modelData.id, ln.modelData.value, text) }
                }
            }
        }
    }
    Card {
        visible: s.loaded
        title: qsTr("Quick actions")
        glyph: "tools"
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Btn { glyph: "trash"; text: qsTr("Remove all metadata"); enabled: !Meta.busy; onClicked: Meta.act("strip", null) }
            Btn { glyph: "lock"; visible: !!s.d.gps; text: qsTr("Remove location only"); enabled: !Meta.busy; onClicked: Meta.act("gps", null) }
            Btn { glyph: "copy"; text: qsTr("Copy from another file"); enabled: !Meta.busy; onClicked: other.open() }
            Btn { glyph: "sync"; text: qsTr("Shift time"); enabled: !Meta.busy; onClicked: shift.open() }
        }
        T { visible: !!s.d.ai; text: qsTr("The metadata says the content was created or edited by AI."); color: Theme.warn; Layout.fillWidth: true; wrapMode: Text.Wrap }
    }
    Fold {
        visible: !!s.d.manifest
        title: qsTr("Content provenance (C2PA)")
        note: qsTr("A signed record of how the file was made")
        glyph: "lock"
        Area { Layout.fillWidth: true; implicitHeight: 260; readOnly: true; mono: true; text: s.d.manifest ?? "" }
        Btn { small: true; danger: true; text: qsTr("Remove manifest"); onClicked: Meta.act("manifest", null) }
    }
    Fold {
        visible: s.loaded
        title: qsTr("All tags")
        note: qsTr("Advanced. An empty value removes the tag.")
        glyph: "list"
        Field { id: find; Layout.fillWidth: true; glyph: "search"; placeholderText: qsTr("Filter tags") }
        ListView {
            Layout.fillWidth: true
            implicitHeight: 380
            clip: true
            model: (s.d.rows ?? []).filter(r => !find.text || (r.key + " " + r.value).toLowerCase().includes(find.text.toLowerCase()))
            spacing: 4
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: Scroll {}
            delegate: RowLayout {
                id: r
                required property var modelData
                readonly property bool fixed: /^(File|System|Composite|ExifTool|JUMBF|CBOR)/.test(modelData.key)
                width: ListView.view.width - 10
                T { text: r.modelData.key; dim: true; font.family: Theme.mono; font.pixelSize: 12; Layout.preferredWidth: 270 }
                Field { live: true; Layout.fillWidth: true; implicitHeight: 32; readOnly: r.fixed; opacity: r.fixed ? 0.6 : 1; text: s.tags[r.modelData.key] ?? r.modelData.value; onEdited: v => { if (!r.fixed) s.putTag(r.modelData.key, r.modelData.value, v) } }
            }
        }
    }
    footed: loaded
    footer: [
        T { visible: s.loaded; dim: true; Layout.fillWidth: true; text: s.touched ? qsTr("Unsaved changes: %1").arg(Object.keys(s.basic).length + Object.keys(s.tags).length) : s.d.dir ?? "" },
        Btn { visible: s.loaded; primary: true; implicitHeight: 46; glyph: "save"; enabled: s.touched && !Meta.busy; text: qsTr("Save to file"); onClicked: Meta.save(s.basic, s.tags) }
    ]
    FileDialog { id: other; onAccepted: Meta.act("copy", selectedFile.toString()) }
    Sheet {
        id: shift
        title: qsTr("Shift the capture time")
        note: qsTr("Helps when the camera clock was wrong. Minutes, can be negative.")
        Field { id: minutes; Layout.fillWidth: true; placeholderText: "-60"; validator: IntValidator {} }
        buttons: [Btn { text: qsTranslate("Common", "Cancel"); onClicked: shift.close() }, Btn { primary: true; text: qsTr("Shift"); enabled: minutes.acceptableInput; onClicked: { shift.close(); Meta.act("shift", Number(minutes.text)) } }]
    }
}
