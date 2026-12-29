import QtQuick
import QtQuick.Controls.Basic

AbstractButton {
    id: s
    property bool on: false
    signal toggledTo(bool value)
    implicitHeight: 26
    implicitWidth: text ? label.implicitWidth + 30 : 22
    onClicked: toggledTo(!on)
    Accessible.role: Accessible.CheckBox
    Accessible.name: text
    Accessible.checked: on
    contentItem: Item {
        Rectangle {
            width: 20; height: 20; radius: 6
            anchors.verticalCenter: parent.verticalCenter
            color: s.on ? Theme.accent : Theme.inner
            border.color: s.visualFocus ? Theme.accentText : s.on ? Theme.accent : Theme.dim
            Icon { anchors.centerIn: parent; name: "check"; size: 15; color: Theme.accentInk; visible: s.on }
        }
        T { id: label; x: 29; text: s.text; anchors.verticalCenter: parent.verticalCenter }
    }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
}
