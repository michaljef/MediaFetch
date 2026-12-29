import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

Popup {
    id: p
    property string title
    property string note
    default property alias content: body.data
    property alias buttons: foot.data
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(520, parent.width - 60)
    modal: true
    focus: true
    padding: 24
    Overlay.modal: Rectangle { color: "#99000000" }
    background: Rectangle { radius: 18; color: Theme.panel; border.color: Theme.border }
    contentItem: ColumnLayout {
        spacing: 14
        T { text: p.title; font.family: Theme.display; font.pixelSize: 20; font.weight: Font.Bold; Layout.fillWidth: true; wrapMode: Text.Wrap }
        T { visible: p.note !== ""; text: p.note; dim: true; Layout.fillWidth: true; wrapMode: Text.Wrap }
        ColumnLayout { id: body; spacing: 10; Layout.fillWidth: true }
        RowLayout { id: foot; spacing: 10; Layout.alignment: Qt.AlignRight; Layout.topMargin: 6 }
    }
}
