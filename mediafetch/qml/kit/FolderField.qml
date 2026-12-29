import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs

RowLayout {
    id: r
    property string value
    property string hint
    property bool clearable: false
    signal chosen(string path)
    spacing: 8
    Layout.fillWidth: true
    Field { Layout.fillWidth: true; text: r.value; placeholderText: r.hint; readOnly: true; glyph: "folder" }
    Btn { visible: r.clearable && r.value !== ""; glyph: "close"; tip: qsTr("Clear selection"); onClicked: r.chosen("") }
    Btn { text: qsTr("Change"); onClicked: pick.open() }
    FolderDialog { id: pick; onAccepted: r.chosen(App.local(selectedFolder)) }
}
