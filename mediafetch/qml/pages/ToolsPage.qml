import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import kit

Screen {
    id: s
    title: qsTranslate("Common", "Tools")
    subtitle: qsTr("For files on your disk and for downloads. Originals stay unless you say otherwise.")
    glyph: "tools"
    GridLayout {
        columns: s.width > 980 ? 3 : 2
        columnSpacing: 16
        rowSpacing: 16
        uniformCellWidths: true
        Repeater {
            model: win.tools
            AbstractButton {
                id: b
                required property var modelData
                Layout.fillWidth: true
                Layout.fillHeight: true
                implicitHeight: Math.max(158, body.implicitHeight + 40)
                onClicked: win.go(modelData.id)
                Accessible.name: modelData.label
                background: Rectangle { radius: 16; color: b.hovered ? Theme.inner : Theme.card; border.color: b.visualFocus || b.hovered ? Theme.accentText : Theme.border }
                padding: 20
                contentItem: ColumnLayout {
                    id: body
                    spacing: 6
                    Rectangle { Layout.preferredWidth: 40; Layout.preferredHeight: 40; radius: 11; color: Theme.inner; Icon { anchors.centerIn: parent; name: b.modelData.glyph; color: Theme.accentText } }
                    T { text: b.modelData.label; bold: true; font.pixelSize: 16; Layout.topMargin: 6; Layout.fillWidth: true }
                    T { text: b.modelData.note; dim: true; font.pixelSize: 13; wrapMode: Text.Wrap; Layout.fillWidth: true; Layout.fillHeight: true }
                }
                HoverHandler { cursorShape: Qt.PointingHandCursor }
            }
        }
    }
}
