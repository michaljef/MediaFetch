import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs

// Drop zone that also opens a file dialog.
Rectangle {
    id: d
    property string title
    property string note
    property string glyph: "plus"
    property bool small: false
    property bool single: false
    property bool webToo: false
    property var filters: []
    signal files(var urls)
    signal web(string html, string text)
    Layout.fillWidth: true
    implicitHeight: small ? 64 : 170
    radius: 16
    color: area.containsDrag ? Qt.alpha(Theme.accent, 0.12) : hover.hovered ? Theme.inner : Theme.card
    border.color: area.containsDrag || d.activeFocus ? Theme.accentText : Theme.border
    border.width: area.containsDrag ? 2 : 1
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: title
    Keys.onSpacePressed: pick.open()
    Keys.onReturnPressed: pick.open()
    GridLayout {
        anchors.centerIn: parent
        columns: d.small ? 3 : 1
        columnSpacing: 12
        rowSpacing: 8
        Icon { name: d.glyph; size: d.small ? 20 : 34; color: Theme.accentText; Layout.alignment: Qt.AlignCenter }
        T { text: d.title; bold: true; font.pixelSize: d.small ? 14 : 16; Layout.alignment: Qt.AlignCenter }
        T { text: d.note; visible: text !== ""; dim: true; font.pixelSize: 13; Layout.alignment: Qt.AlignCenter; Layout.maximumWidth: d.width - 40 }
    }
    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: pick.open() }
    FileDialog {
        id: pick
        fileMode: d.single ? FileDialog.OpenFile : FileDialog.OpenFiles
        nameFilters: d.filters.concat([qsTr("All files (*)")])
        onAccepted: d.files(selectedFiles)
    }
    DropArea {
        id: area
        anchors.fill: parent
        onDropped: e => {
            const local = (e.urls ?? []).filter(u => u.toString().startsWith("file:"))
            if (local.length) d.files(local)
            else if (d.webToo) d.web(e.html ?? "", e.text ?? "")
        }
    }
}
