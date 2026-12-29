import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

// label + optional explanation on the left, switch on the right
AbstractButton {
    id: s
    property string note
    property bool on: false
    signal toggledTo(bool value)
    implicitHeight: Math.max(36, col.implicitHeight + 10)
    implicitWidth: 260
    Layout.fillWidth: true
    opacity: enabled ? 1 : 0.45
    onClicked: toggledTo(!on)
    Accessible.role: Accessible.CheckBox
    Accessible.name: text
    Accessible.checked: on
    background: Rectangle { radius: 8; color: "transparent"; border.width: s.visualFocus ? 1 : 0; border.color: Theme.accentText }
    contentItem: Item {
        Column {
            id: col
            anchors { left: parent.left; right: track.left; rightMargin: 14; verticalCenter: parent.verticalCenter }
            T { text: s.text; width: parent.width; wrapMode: Text.Wrap }
            T { text: s.note; dim: true; font.pixelSize: 12; width: parent.width; wrapMode: Text.Wrap; visible: s.note !== "" }
        }
        Rectangle {
            id: track
            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
            width: 40; height: 23; radius: 12
            color: s.on ? Theme.accent : Theme.hover
            Rectangle {
                width: 17; height: 17; radius: 9; y: 3
                x: s.on ? 20 : 3
                color: s.on ? Theme.accentInk : Theme.dark ? "#C9C9D0" : "#FFFFFF"
                Behavior on x { NumberAnimation { duration: 110 } }
            }
        }
    }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
}
