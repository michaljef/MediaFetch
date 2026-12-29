import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: e
    property string glyph
    property string title
    property string note
    Layout.alignment: Qt.AlignHCenter
    Layout.topMargin: 60
    spacing: 10
    Rectangle {
        Layout.alignment: Qt.AlignHCenter
        Layout.preferredWidth: 72; Layout.preferredHeight: 72
        radius: 22
        color: Theme.inner
        Icon { anchors.centerIn: parent; name: e.glyph; size: 34; color: Theme.dim }
    }
    T { text: e.title; bold: true; font.pixelSize: 17; Layout.alignment: Qt.AlignHCenter }
    T { text: e.note; dim: true; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; Layout.preferredWidth: 420; Layout.alignment: Qt.AlignHCenter }
}
