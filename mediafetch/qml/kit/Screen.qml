import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

// One page: large header, scrolling body, optional bar at the bottom.
Item {
    id: s
    property string title
    property string subtitle
    property string glyph
    property bool back: false
    default property alias content: body.data
    property alias actions: act.data
    property alias tabs: tabs.data
    property alias footer: foot.data
    property alias flick: fl
    property bool footed: true   // the bottom bar has something to show
    property bool fill: false    // body takes the whole height and scrolls itself
    ColumnLayout {
        id: head
        anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 28; rightMargin: 28; topMargin: 24 }
        spacing: 16
        RowLayout {
            visible: s.title !== ""
            spacing: 16
            Btn { visible: s.back; glyph: "left"; flat: true; tip: qsTr("Back to tools"); onClicked: win.go("tools") }
            Rectangle {
                Layout.preferredWidth: 52; Layout.preferredHeight: 52
                radius: 14
                color: Theme.inner
                Icon { anchors.centerIn: parent; name: s.glyph; size: 26; color: Theme.accentText }
            }
            ColumnLayout {
                spacing: 2
                T { text: s.title; font.family: Theme.display; font.pixelSize: 26; font.weight: Font.Bold; Layout.fillWidth: true }
                T { text: s.subtitle; dim: true; Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
            }
            RowLayout { id: act; spacing: 8 }
        }
        RowLayout { id: tabs; visible: children.length > 0; spacing: 10 }
    }
    Flickable {
        id: fl
        anchors { left: parent.left; right: parent.right; top: head.bottom; bottom: footBox.visible ? footBox.top : parent.bottom; topMargin: s.title ? 18 : 0 }
        contentHeight: s.fill ? height : body.implicitHeight + 28
        interactive: !s.fill
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: Scroll { policy: s.fill || size >= 1 ? ScrollBar.AlwaysOff : ScrollBar.AsNeeded }
        ColumnLayout {
            id: body
            x: 28
            width: fl.width - 56
            height: s.fill ? fl.height - 24 : implicitHeight
            spacing: 16
        }
    }
    Rectangle {
        id: footBox
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 1 }
        visible: s.footed && foot.children.length > 0
        height: 72
        bottomLeftRadius: 18
        bottomRightRadius: 18
        color: Theme.card
        Rectangle { width: parent.width; height: 1; color: Theme.border }
        RowLayout { id: foot; anchors { fill: parent; leftMargin: 28; rightMargin: 28 } spacing: 10 }
    }
}
