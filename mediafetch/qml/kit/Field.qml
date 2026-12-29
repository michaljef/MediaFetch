import QtQuick
import QtQuick.Controls.Basic

TextField {
    id: f
    property string glyph
    property bool big: false
    signal edited(string value)
    property bool live: false      // report every keystroke, for pages whose Save button waits for a change
    onEditingFinished: edited(text)
    onTextEdited: if (live) edited(text)
    implicitHeight: big ? 54 : 38
    implicitWidth: 200
    leftPadding: glyph ? (big ? 50 : 38) : 12
    rightPadding: 12
    verticalAlignment: TextInput.AlignVCenter
    color: Theme.text
    placeholderTextColor: Theme.dim
    selectionColor: Theme.accent
    selectedTextColor: Theme.accentInk
    selectByMouse: true
    font.family: Theme.font
    font.pixelSize: big ? 16 : 14
    Accessible.name: placeholderText
    background: Rectangle {
        radius: f.big ? 14 : 9
        color: Theme.inner
        border.color: f.activeFocus ? Theme.accentText : Theme.border
        Icon { visible: f.glyph !== ""; name: f.glyph; size: f.big ? 22 : 17; color: Theme.dim; x: f.big ? 16 : 12; anchors.verticalCenter: parent.verticalCenter }
    }
}
