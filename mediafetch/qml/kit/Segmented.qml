import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: s
    property var options: []   // [{id, label, glyph?, count?}]
    property var value
    signal chosen(var value)
    implicitHeight: 40
    implicitWidth: row.implicitWidth + 6
    radius: 12
    color: Theme.inner
    Row {
        id: row
        x: 3; y: 3
        Repeater {
            model: s.options
            AbstractButton {
                id: b
                required property var modelData
                readonly property bool on: s.value === modelData.id
                height: 34
                implicitWidth: r.implicitWidth + 30
                onClicked: s.chosen(modelData.id)
                Accessible.name: modelData.label
                Accessible.role: Accessible.RadioButton
                Accessible.checked: on
                background: Rectangle {
                    radius: 9
                    color: b.on ? Theme.panel : b.hovered ? Theme.hover : "transparent"
                    border.width: b.on || b.visualFocus ? 1 : 0
                    border.color: b.visualFocus ? Theme.accentText : Theme.border
                }
                contentItem: Item {
                    implicitWidth: r.implicitWidth
                    Row {
                        id: r
                        anchors.centerIn: parent
                        spacing: 7
                        Icon { visible: !!b.modelData.glyph; name: b.modelData.glyph ?? ""; size: 16; color: b.on ? Theme.accentText : Theme.dim; anchors.verticalCenter: parent.verticalCenter }
                        T { text: b.modelData.label + (b.modelData.count ? "  " + b.modelData.count : ""); color: b.on ? Theme.text : Theme.dim; font.weight: Font.Medium; anchors.verticalCenter: parent.verticalCenter }
                    }
                }
                HoverHandler { cursorShape: Qt.PointingHandCursor }
            }
        }
    }
}
