import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

// Selectable playlist / search rows. rows = chosen indexes.
ColumnLayout {
    id: e
    property var entries: []
    property var rows: []
    property bool single: false
    readonly property var chosen: { const s = {}; rows.forEach(n => s[n] = true); return s }
    readonly property var shown: filter.text ? entries.filter(x => (x.title + " " + x.uploader).toLowerCase().includes(filter.text.toLowerCase())) : entries
    function toggle(n) { rows = chosen[n] ? rows.filter(x => x !== n) : rows.concat([n]) }
    spacing: 10
    RowLayout {
        spacing: 10
        Field { id: filter; glyph: "search"; placeholderText: qsTr("Filter items"); Layout.fillWidth: true }
        T { text: qsTr("%1 of %2 selected").arg(e.rows.length).arg(e.entries.length); dim: true }
        Btn { small: true; text: qsTranslate("Common", "All"); onClicked: e.rows = Array.from(new Set(e.rows.concat(e.shown.map(x => x.index)))) }
        Btn { small: true; text: qsTr("None", "select nothing"); onClicked: { const s = new Set(e.shown.map(x => x.index)); e.rows = e.rows.filter(n => !s.has(n)) } }
    }
    ListView {
        Layout.fillWidth: true
        implicitHeight: Math.min(contentHeight, 340)
        model: e.shown
        clip: true
        spacing: 2
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: Scroll {}
        delegate: Rectangle {
            id: d
            required property var modelData
            width: ListView.view.width - 8
            height: 40
            radius: 8
            color: h.hovered ? Theme.inner : "transparent"
            HoverHandler { id: h; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: e.toggle(d.modelData.index) }
            RowLayout {
                anchors { fill: parent; leftMargin: 8; rightMargin: 12 }
                spacing: 12
                Tick { on: !!e.chosen[d.modelData.index]; onToggledTo: e.toggle(d.modelData.index); Accessible.name: d.modelData.title }
                T { text: d.modelData.index; dim: true; Layout.preferredWidth: 30; horizontalAlignment: Text.AlignRight }
                T { text: d.modelData.title; Layout.fillWidth: true }
                T { text: d.modelData.uploader; dim: true; Layout.maximumWidth: 190 }
                T { text: d.modelData.length; dim: true }
            }
        }
    }
}
