import QtQuick
import QtQuick.Layouts

// label above a control
ColumnLayout {
    property string label
    spacing: 5
    Layout.fillWidth: true
    T { text: parent.label; dim: true; font.pixelSize: 12; Layout.fillWidth: true }
}
