import QtQuick

Rectangle {
    id: b
    property real value: 0      // 0-100
    property bool busy: false
    property color fill: Theme.accent
    implicitHeight: 6
    radius: 3
    color: Theme.hover
    clip: true
    Accessible.role: Accessible.ProgressBar
    Rectangle {
        id: f
        height: parent.height
        radius: 3
        color: b.fill
        width: b.busy ? b.width * 0.3 : b.width * Math.max(0, Math.min(100, b.value)) / 100
        SequentialAnimation on x {
            running: b.busy && b.visible
            loops: Animation.Infinite
            NumberAnimation { from: -b.width * 0.3; to: b.width; duration: 1200; easing.type: Easing.InOutQuad }
            onStopped: f.x = 0
        }
    }
}
