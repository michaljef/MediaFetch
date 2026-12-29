import QtQuick
import QtQuick.Controls.Basic

AbstractButton {
    id: c
    property bool on: false
    property string sub
    implicitHeight: sub ? 50 : 34
    implicitWidth: col.implicitWidth + 28
    opacity: enabled ? 1 : 0.4
    Accessible.role: Accessible.RadioButton
    Accessible.checked: on
    Accessible.name: text
    background: Rectangle {
        radius: 10
        color: c.on ? Theme.accent : c.hovered ? Theme.hover : Theme.inner
        border.width: c.visualFocus ? 2 : 0
        border.color: Theme.accentText
    }
    contentItem: Item {
        implicitWidth: col.implicitWidth
        Column {
            id: col
            anchors.centerIn: parent
            T { text: c.text; color: c.on ? Theme.accentInk : Theme.text; font.weight: Font.Medium; anchors.horizontalCenter: parent.horizontalCenter }
            T { visible: c.sub !== ""; text: c.sub; color: c.on ? Theme.accentInk : Theme.dim; font.pixelSize: 11; anchors.horizontalCenter: parent.horizontalCenter }
        }
    }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
}
