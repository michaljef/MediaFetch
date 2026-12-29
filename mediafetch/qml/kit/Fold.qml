import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

// Collapsible card for options most people do not need every time.
Rectangle {
    id: c
    property string title
    property string note
    property string glyph
    property bool open: false
    default property alias content: body.data
    Layout.fillWidth: true
    implicitHeight: head.height + (open ? body.implicitHeight + 20 : 0)
    radius: 16
    color: Theme.card
    border.color: head.visualFocus ? Theme.accentText : Theme.border
    clip: true
    AbstractButton {
        id: head
        width: parent.width
        height: 58
        onClicked: c.open = !c.open
        Accessible.name: c.title
        contentItem: RowLayout {
            spacing: 12
            Icon { name: c.glyph; color: Theme.accentText; Layout.leftMargin: 20 }
            ColumnLayout {
                spacing: 1
                T { text: c.title; bold: true; font.pixelSize: 15; Layout.fillWidth: true }
                T { text: c.note; visible: text !== ""; dim: true; font.pixelSize: 12; Layout.fillWidth: true }
            }
            Icon { name: c.open ? "up" : "down"; color: Theme.dim; Layout.rightMargin: 20 }
        }
        HoverHandler { cursorShape: Qt.PointingHandCursor }
    }
    ColumnLayout {
        id: body
        visible: c.open
        anchors { top: head.bottom; left: parent.left; right: parent.right; leftMargin: 20; rightMargin: 20; topMargin: 2 }
        spacing: 12
    }
}
