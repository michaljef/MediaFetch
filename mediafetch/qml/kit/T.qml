import QtQuick

Text {
    property bool dim: false
    property bool bold: false
    color: dim ? Theme.dim : Theme.text
    font.family: Theme.font
    font.pixelSize: 14
    font.weight: bold ? Font.DemiBold : Font.Normal
    elide: wrapMode === Text.NoWrap ? Text.ElideRight : Text.ElideNone
    textFormat: Text.PlainText
}
