import QtQuick
import QtQuick.Controls.Basic

AbstractButton {
    id: b
    property string glyph
    property string tip: ""
    property bool primary: false
    property bool flat: false
    property bool danger: false
    property bool small: false
    readonly property bool bare: text === ""
    readonly property color ink: primary ? Theme.accentInk : danger ? Theme.bad : Theme.text
    implicitHeight: small ? 32 : 38
    implicitWidth: bare ? implicitHeight : row.implicitWidth + (small ? 24 : 32)
    opacity: enabled ? 1 : 0.45
    focusPolicy: Qt.StrongFocus
    Accessible.name: text || tip
    Accessible.role: Accessible.Button
    background: Rectangle {
        radius: 9
        color: b.primary ? (b.hovered ? Qt.lighter(Theme.accent, 1.08) : Theme.accent)
             : b.down ? Theme.hover : b.hovered ? Theme.inner : b.flat ? "transparent" : Theme.card
        border.width: b.visualFocus ? 2 : b.primary || b.flat ? 0 : 1
        border.color: b.visualFocus ? (b.primary ? Theme.text : Theme.accentText) : Theme.border
        Behavior on color { ColorAnimation { duration: 90 } }
    }
    contentItem: Item {
        implicitWidth: row.implicitWidth
        Row {
            id: row
            anchors.centerIn: parent
            spacing: 8
            Icon { visible: b.glyph !== ""; name: b.glyph; size: b.small ? 16 : 18; color: b.ink; anchors.verticalCenter: parent.verticalCenter }
            T { visible: !b.bare; text: b.text; color: b.ink; font.pixelSize: b.small ? 13 : 14; font.weight: Font.Medium; anchors.verticalCenter: parent.verticalCenter }
        }
    }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    ToolTip {
        id: hint
        visible: b.tip !== "" && b.hovered
        delay: 500
        text: b.tip
        contentItem: T { text: b.tip; font.pixelSize: 12 }
        background: Rectangle { color: Theme.inner; radius: 7; border.color: Theme.border }
    }
}
