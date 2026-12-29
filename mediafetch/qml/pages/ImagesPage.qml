import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import kit

Screen {
    id: s
    property string format
    property bool discord: false
    property bool nogif: false
    property bool rename: false
    property bool zip: true
    property string dest
    Connections { target: win; function onArrived(page, payload) { if (page === "images") Images.add(payload) } }
    function take(text) { if (!Images.addText("", text)) win.toast(qsTr("There is no new link in the text."), "error"); else links.text = "" }
    back: true
    title: qsTranslate("Common", "Images")
    subtitle: qsTr("Download and convert many images at once. Drag them straight from the browser.")
    glyph: "image"
    Drop { small: Images.items.length > 0; webToo: true; glyph: "image"; title: qsTr("Drop images from a website or a folder"); note: small ? "" : qsTr("Or paste links below"); onFiles: u => Images.add(u); onWeb: (h, t) => Images.addText(h, t) }
    Card {
        RowLayout {
            spacing: 10
            Area { id: links; Layout.fillWidth: true; implicitHeight: 62; placeholderText: qsTr("Image links") }
            ColumnLayout {
                Layout.fillWidth: false
                Btn { small: true; Layout.fillWidth: true; glyph: "copy"; text: qsTr("From clipboard"); onClicked: s.take(App.clipboard()) }
                Btn { small: true; Layout.fillWidth: true; glyph: "plus"; text: qsTr("Add"); enabled: links.text.trim() !== ""; onClicked: s.take(links.text) }
            }
        }
        GridView {
            id: grid
            visible: count > 0
            Layout.fillWidth: true
            implicitHeight: Math.min(contentHeight, 330)
            cellWidth: 118; cellHeight: 118
            clip: true
            model: Images.items
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: Scroll {}
            delegate: Item {
                id: d
                required property var modelData
                width: 118; height: 118
                Cover { anchors { fill: parent; margins: 5 } glyph: "image"; source: d.modelData.source
                    HoverHandler { id: h }
                    ToolTip.visible: h.hovered; ToolTip.delay: 600; ToolTip.text: d.modelData.label
                    Rectangle { anchors { right: parent.right; top: parent.top; margins: 5 } width: 30; height: 30; radius: 9; color: Theme.card
                        Btn { anchors.centerIn: parent; implicitWidth: 30; implicitHeight: 30; small: true; flat: true; glyph: "close"; tip: qsTranslate("Common", "Remove"); onClicked: Images.remove(d.modelData.value) } } }
            }
        }
    }
    Card {
        title: qsTr("What to do with them")
        glyph: "convert"
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Repeater { model: [["", qsTr("Original format")], ["png", "PNG"], ["jpg", "JPG"], ["webp", "WebP"], ["gif", "GIF"], ["bmp", "BMP"], ["tiff", "TIFF"]]
                Chip { required property var modelData; enabled: !s.discord; text: modelData[1]; on: !s.discord && s.format === modelData[0]; onClicked: s.format = modelData[0] } }
        }
        GridLayout {
            columns: 2
            columnSpacing: 40
            rowSpacing: 4
            Toggle { text: qsTr("For Discord favourite GIFs"); note: qsTr("Turns an image into a GIF you can add to favourites on Discord"); on: s.discord; onToggledTo: v => s.discord = v }
            Toggle { text: qsTr("Animated WebP instead of GIF"); note: qsTr("Full colours and a smaller file"); enabled: s.discord; on: s.nogif; onToggledTo: v => s.nogif = v }
            Toggle { text: qsTr("Rename to 1, 2, 3…"); on: s.rename; onToggledTo: v => s.rename = v }
            Toggle { text: qsTr("Pack into a ZIP"); on: s.zip; onToggledTo: v => s.zip = v }
        }
        Line { label: qsTranslate("Common", "Save to"); FolderField { value: s.dest || App.cfg.tools_dir; onChosen: v => s.dest = v } }
    }
    footer: [
        T { text: Images.items.length ? qsTr("%n image(s)", "", Images.items.length) : ""; dim: true; Layout.fillWidth: true },
        Btn { flat: true; visible: Images.items.length > 0; text: qsTranslate("Common", "Clear"); onClicked: Images.clear() },
        Btn { primary: true; implicitHeight: 46; glyph: "download"; enabled: Images.items.length > 0; text: qsTr("Download and save")
            onClicked: { Images.start({ convert: s.discord ? "" : s.format, discordify: s.discord, nogif: s.nogif, rename: s.rename, zip: s.zip, dest: s.dest }); win.go("queue") } }
    ]
}
