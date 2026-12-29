import QtQuick
import QtQuick.Effects

Item {
    id: c
    property string source
    property real radius: 10
    property string glyph: "film"
    property bool fit: false
    implicitWidth: 64
    implicitHeight: 64
    Rectangle {
        anchors.fill: parent
        radius: c.radius
        color: Theme.inner
        Icon { anchors.centerIn: parent; name: c.glyph; size: Math.min(28, c.height * 0.45); color: Theme.dim; visible: !img.shown }
    }
    Image {
        id: img
        readonly property bool shown: status === Image.Ready && implicitWidth > 1
        anchors.fill: parent
        source: c.source.startsWith("image://cover/") ? "image://cover/" + encodeURIComponent(c.source.slice(14)) : c.source
        asynchronous: true
        fillMode: c.fit ? Image.PreserveAspectFit : Image.PreserveAspectCrop
        sourceSize.width: 640
        visible: false
    }
    MultiEffect {
        anchors.fill: img
        source: img
        visible: img.shown
        maskEnabled: true
        maskThresholdMin: 0.5
        maskSpreadAtMin: 1
        maskSource: mask
    }
    Item {
        id: mask
        anchors.fill: parent
        layer.enabled: true
        visible: false
        Rectangle { anchors.fill: parent; radius: c.radius; antialiasing: true }
    }
}
