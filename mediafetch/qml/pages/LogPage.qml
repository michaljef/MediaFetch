import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import kit

Screen {
    id: s
    property int serial: 0
    property string category: "all"
    property bool errors: false
    fill: true
    title: qsTranslate("Common", "Log")
    subtitle: qsTr("What is happening under the hood")
    glyph: "log"
    actions: Btn { glyph: "save"; text: qsTr("Save log"); onClicked: { App.saveLog(); win.toast(qsTr("Read the log before you send it to anyone. It can contain titles, links and paths."), "ok") } }
    tabs: [
        Select { implicitWidth: 190; value: s.category; onChosen: v => { s.category = v; s.rebuild() } options: [{ id: "all", label: qsTr("Everything") }, { id: "app", label: qsTr("Application") }, { id: "downloader", label: qsTranslate("Common", "Downloads") }, { id: "queue", label: qsTranslate("Common", "Queue") }, { id: "metadata", label: qsTr("Metadata") }, { id: "ffmpeg", label: "FFmpeg" }, { id: "handbrake", label: "HandBrake" }, { id: "deps", label: qsTranslate("Common", "Components") }] },
        Field { id: find; Layout.fillWidth: true; glyph: "search"; placeholderText: qsTr("Search the log"); onTextEdited: s.rebuild() },
        Tick { text: qsTr("Errors only"); on: s.errors; onToggledTo: v => { s.errors = v; s.rebuild() } }
    ]
    function rebuild() { serial = 0; lines.clear(); pull() }
    function pull() {
        const fresh = App.logSince(serial)
        if (!fresh.length) return
        serial = fresh[fresh.length - 1].n
        const q = find.text.toLowerCase(), stick = list.atYEnd
        fresh.forEach(l => { if ((category === "all" || l.cat === category) && (!errors || l.level === "error") && (!q || l.text.toLowerCase().includes(q))) lines.append(l) })
        if (lines.count > 5000) lines.remove(0, lines.count - 5000)
        if (stick) list.positionViewAtEnd()
    }
    Timer { running: s.visible && win.visible; interval: 400; repeat: true; triggeredOnStart: true; onTriggered: s.pull() }
    ListModel { id: lines }
    Rectangle {
        Layout.fillWidth: true
        Layout.fillHeight: true
        radius: 14
        color: Theme.card
        border.color: Theme.border
        ListView {
            id: list
            anchors { fill: parent; margins: 14 }
            clip: true
            model: lines
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: Scroll {}
            delegate: RowLayout {
                id: l
                required property string time
                required property string cat
                required property string level
                required property string text
                width: ListView.view.width - 12
                spacing: 12
                T { text: l.time; dim: true; font.family: Theme.mono; font.pixelSize: 12; Layout.alignment: Qt.AlignTop }
                T { text: l.cat; dim: true; font.family: Theme.mono; font.pixelSize: 12; Layout.preferredWidth: 82; Layout.alignment: Qt.AlignTop }
                TextEdit { text: l.text; readOnly: true; selectByMouse: true; textFormat: TextEdit.PlainText; wrapMode: TextEdit.WrapAnywhere; Layout.fillWidth: true; font.family: Theme.mono; font.pixelSize: 12
                    color: l.level === "error" ? Theme.bad : l.level === "warning" ? Theme.warn : Theme.text; selectionColor: Theme.accent; selectedTextColor: Theme.accentInk }
            }
        }
    }
}
