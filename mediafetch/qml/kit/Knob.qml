import QtQuick
import QtQuick.Controls.Basic

Slider {
    id: s
    implicitHeight: 28
    implicitWidth: 180
    background: Rectangle {
        x: s.leftPadding; y: s.height / 2 - 3; width: s.availableWidth; height: 6; radius: 3; color: Theme.hover
        Rectangle { width: s.visualPosition * parent.width; height: 6; radius: 3; color: Theme.accent }
    }
    handle: Rectangle {
        x: s.leftPadding + s.visualPosition * (s.availableWidth - width); y: s.height / 2 - 9
        width: 18; height: 18; radius: 9; color: Theme.accent
        border.width: s.visualFocus ? 3 : 2; border.color: s.visualFocus ? Theme.text : Theme.card
    }
}
