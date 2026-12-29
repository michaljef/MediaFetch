import QtQuick
import QtQuick.Controls.Basic

ScrollBar {
    id: s
    policy: size < 1 ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff
    contentItem: Rectangle { implicitWidth: 6; implicitHeight: 6; radius: 3; color: s.pressed ? Theme.dim : Theme.hover }
    background: null
}
