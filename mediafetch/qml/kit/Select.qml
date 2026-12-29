import QtQuick
import QtQuick.Controls.Basic

// options: [{id, label}] or ["a", "b"]; value is the id
ComboBox {
    id: c
    property var options: []
    property var value
    signal chosen(var value)
    readonly property var rows: options.map(o => typeof o === "object" ? o : ({ id: o, label: String(o) }))
    model: rows
    textRole: "label"
    valueRole: "id"
    currentIndex: rows.findIndex(o => o.id === value)
    onActivated: i => chosen(rows[i].id)
    implicitHeight: 38
    implicitWidth: 160
    focusPolicy: Qt.StrongFocus
    wheelEnabled: false
    contentItem: T { text: c.currentIndex >= 0 ? c.displayText : String(c.value ?? ""); leftPadding: 12; rightPadding: 30; verticalAlignment: Text.AlignVCenter }
    indicator: Icon { name: "down"; size: 16; color: Theme.dim; x: c.width - 26; anchors.verticalCenter: parent.verticalCenter }
    background: Rectangle { radius: 9; color: c.hovered ? Theme.hover : Theme.inner; border.color: c.visualFocus || c.popup.visible ? Theme.accentText : Theme.border }
    delegate: ItemDelegate {
        id: d
        required property var modelData
        required property int index
        width: ListView.view.width
        height: 34
        highlighted: c.highlightedIndex === index
        contentItem: T { text: d.modelData.label; verticalAlignment: Text.AlignVCenter; color: d.index === c.currentIndex ? Theme.accentText : Theme.text }
        background: Rectangle { radius: 7; color: d.highlighted ? Theme.hover : "transparent" }
    }
    popup: Popup {
        y: c.height + 4
        width: Math.max(c.width, 170)
        height: Math.min(contentItem.implicitHeight + 12, 330)
        padding: 6
        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: c.popup.visible ? c.delegateModel : null
            currentIndex: c.highlightedIndex
            ScrollBar.vertical: Scroll {}
        }
        background: Rectangle { radius: 11; color: Theme.card; border.color: Theme.border }
    }
}
