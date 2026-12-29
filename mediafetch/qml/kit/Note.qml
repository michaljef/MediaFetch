import QtQuick
import QtQuick.Layouts

// inline message: warn | bad | ok
Rectangle {
    id: n
    property string text
    property string kind: "warn"
    property alias actions: act.data
    readonly property color ink: kind === "bad" ? Theme.bad : kind === "ok" ? Theme.ok : Theme.warn
    Layout.fillWidth: true
    implicitHeight: Math.max(48, row.implicitHeight + 22)
    radius: 12
    color: Qt.alpha(ink, 0.1)
    border.color: Qt.alpha(ink, 0.35)
    RowLayout {
        id: row
        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 14; rightMargin: 12 }
        spacing: 12
        Icon { name: n.kind === "ok" ? "check" : "warn"; color: n.ink }
        T { text: n.text; color: n.ink; wrapMode: Text.Wrap; Layout.fillWidth: true }
        RowLayout { id: act; spacing: 8 }
    }
}
