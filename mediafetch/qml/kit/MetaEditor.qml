import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs

// Metadata chosen before anything is downloaded. Empty field = value from the source.
ColumnLayout {
    id: m
    property var info: ({})
    property bool list: info.kind !== "single"
    property var table: ({})          // {"*": {...}, "<id>": {...}}
    property string cover
    property string scope: "*"        // "*" = all items
    readonly property bool touched: cover !== "" || Object.values(table).some(v => Object.values(v).some(x => x))
    readonly property var found: info.meta ?? ({})
    readonly property var current: table[scope] ?? ({})
    function put(key, value) {
        const t = Object.assign({}, table)
        t[scope] = Object.assign({}, t[scope])
        if (value.trim()) t[scope][key] = value.trim()
        else delete t[scope][key]
        table = t
    }
    function reset() { table = {}; cover = ""; scope = "*" }
    spacing: 12
    onInfoChanged: reset()
    RowLayout {
        spacing: 18
        ColumnLayout {
            Layout.alignment: Qt.AlignTop
            Layout.fillWidth: false
            spacing: 8
            Cover { Layout.preferredWidth: 132; Layout.preferredHeight: 132; glyph: "image"; radius: 12
                source: m.cover ? (m.cover.startsWith("http") ? m.cover : "image://cover/" + m.cover) : m.info.thumb ?? "" }
            Btn { small: true; text: m.cover ? qsTranslate("Common", "Original cover") : qsTr("Custom cover"); glyph: m.cover ? "close" : "image"; Layout.fillWidth: true
                onClicked: m.cover ? m.cover = "" : pick.open() }
        }
        ColumnLayout {
            spacing: 10
            Select {
                visible: m.list
                Layout.fillWidth: true
                value: m.scope
                options: [{ id: "*", label: qsTr("Shared by all items") }].concat((m.info.entries ?? []).filter(e => e.id).map(e => ({ id: e.id, label: e.index + ". " + e.title + (m.table[e.id] && Object.keys(m.table[e.id]).length ? "  •" : "") })))
                onChosen: v => m.scope = v
            }
            GridLayout {
                columns: 2
                columnSpacing: 12
                rowSpacing: 10
                Repeater {
                    model: [
                        { id: "title", label: qsTranslate("Common", "Title"), off: m.list && m.scope === "*" },
                        { id: "artist", label: qsTranslate("Common", "Artist") },
                        { id: "album", label: qsTranslate("Common", "Album") },
                        { id: "album_artist", label: qsTranslate("Common", "Album artist") },
                        { id: "date", label: qsTranslate("Common", "Year or date") },
                        { id: "genre", label: qsTranslate("Common", "Genre") },
                        { id: "track", label: qsTranslate("Common", "Track number"), off: m.list && m.scope === "*" },
                        { id: "comment", label: qsTranslate("Common", "Comment") }
                    ]
                    Line {
                        id: ln
                        required property var modelData
                        visible: !modelData.off
                        label: modelData.label
                        Field {
                            Layout.fillWidth: true
                            text: m.current[ln.modelData.id] ?? ""
                            placeholderText: m.scope === "*" ? (m.found[ln.modelData.id] || qsTranslate("Common", "Same as source")) : (m.table["*"]?.[ln.modelData.id] ?? qsTranslate("Common", "Same as source"))
                            onEdited: v => { if (v !== (m.current[ln.modelData.id] ?? "")) m.put(ln.modelData.id, v) }
                        }
                    }
                }
            }
        }
    }
    FileDialog { id: pick; nameFilters: [qsTranslate("Common", "Images (*.jpg *.jpeg *.png *.webp)")]; onAccepted: m.cover = App.local(selectedFile) }
}
