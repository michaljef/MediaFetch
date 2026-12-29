import QtQuick
import QtQuick.Controls.Basic

ScrollView {
    id: s
    property alias text: a.text
    property alias placeholderText: a.placeholderText
    property alias readOnly: a.readOnly
    property alias mono: a.mono
    property alias area: a
    implicitHeight: 90
    implicitWidth: 200
    TextArea {
        id: a
        property bool mono: false
        color: Theme.text
        placeholderTextColor: Theme.dim
        selectionColor: Theme.accent
        selectedTextColor: Theme.accentInk
        selectByMouse: true
        wrapMode: TextEdit.Wrap
        textFormat: TextEdit.PlainText
        padding: 11
        font.family: mono ? Theme.mono : Theme.font
        font.pixelSize: mono ? 12 : 14
        KeyNavigation.priority: KeyNavigation.BeforeItem
        KeyNavigation.tab: nextItemInFocusChain()
        Accessible.name: placeholderText
        background: Rectangle { radius: 9; color: Theme.inner; border.color: a.activeFocus ? Theme.accentText : Theme.border }
    }
}
