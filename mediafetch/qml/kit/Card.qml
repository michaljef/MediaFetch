import QtQuick
import QtQuick.Layouts

Rectangle {
    id: c
    property string title
    property string note
    property string glyph
    property real pad: 20
    default property alias content: body.data
    property alias spacing: body.spacing
    property alias head: extra.data
    Layout.fillWidth: true
    Layout.alignment: Qt.AlignTop
    implicitHeight: all.implicitHeight + pad * 2
    radius: 16
    color: Theme.card
    border.color: Theme.border
    ColumnLayout {
        id: all
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: c.pad }
        spacing: 14
        RowLayout {
            visible: c.title !== ""
            spacing: 10
            Icon { visible: c.glyph !== ""; name: c.glyph; color: Theme.accentText }
            ColumnLayout {
                spacing: 2
                T { text: c.title; bold: true; font.pixelSize: 16; Layout.fillWidth: true }
                T { visible: c.note !== ""; text: c.note; dim: true; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true }
            }
            RowLayout { id: extra; spacing: 8 }
        }
        ColumnLayout { id: body; spacing: 12; Layout.fillWidth: true }
    }
}
