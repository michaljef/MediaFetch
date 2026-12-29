import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

// Files prepared for a tool. model = FileList controller.
ListView {
    id: l
    property var source
    property bool ordered: false
    property bool numbered: false
    property string selected
    property bool selectable: false
    property string glyph: "film"
    signal picked(string path)
    model: source.items
    clip: true
    spacing: 6
    implicitHeight: Math.min(contentHeight, 420)
    Layout.fillWidth: true
    boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: Scroll {}
    delegate: Rectangle {
        id: d
        required property var modelData
        required property int index
        readonly property bool on: l.selected === modelData.path
        width: ListView.view.width - 8
        height: 56
        radius: 11
        color: on ? Theme.hover : hov.hovered ? Theme.inner : Theme.card
        border.color: on ? Theme.accentText : Theme.border
        HoverHandler { id: hov }
        TapHandler { enabled: l.selectable; onTapped: l.picked(d.on ? "" : d.modelData.path) }
        RowLayout {
            anchors { fill: parent; leftMargin: 8; rightMargin: 8 }
            spacing: 12
            T { visible: l.numbered; text: d.index + 1; dim: true; horizontalAlignment: Text.AlignRight; Layout.preferredWidth: 22 }
            Cover { Layout.preferredWidth: 40; Layout.preferredHeight: 40; radius: 7; glyph: l.glyph; source: "image://cover/" + d.modelData.path }
            ColumnLayout {
                spacing: 1
                T { text: d.modelData.tags?.title || d.modelData.name; font.weight: Font.Medium; Layout.fillWidth: true }
                T { text: [d.modelData.info, d.modelData.origin].filter(Boolean).join(" · ") || d.modelData.name; dim: true; font.pixelSize: 12; Layout.fillWidth: true }
            }
            T { text: d.modelData.length ?? ""; dim: true }
            Btn { visible: l.ordered; small: true; flat: true; glyph: "up"; tip: qsTr("Move up"); enabled: d.index > 0; onClicked: l.source.move(d.index, -1) }
            Btn { visible: l.ordered; small: true; flat: true; glyph: "down"; tip: qsTr("Move down"); enabled: d.index < l.count - 1; onClicked: l.source.move(d.index, 1) }
            Btn { small: true; flat: true; glyph: "close"; tip: qsTranslate("Common", "Remove from the list"); onClicked: l.source.remove(d.modelData.path) }
        }
    }
}
