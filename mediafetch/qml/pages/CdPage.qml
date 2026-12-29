import QtQuick
import QtQuick.Layouts
import kit

Screen {
    id: s
    readonly property var files: Cd.files
    property string format: "wav"
    property bool split: true
    property bool renumber: true
    property var issues: []
    readonly property var texts: ({ missing: qsTr("Missing title, artist or album: %1"), duplicates: qsTr("Repeated track numbers: %1"), length: qsTr("Longer than 80 minutes, discs needed: %1") })
    function run() { Cd.start({ format: format, split: split, renumber: renumber }); win.go("queue") }
    Connections { target: win; function onArrived(page, payload) { if (page === "cd") Cd.files.add(payload) } }
    back: true
    title: qsTranslate("Common", "CD export")
    subtitle: qsTr("Prepares tracks for burning: 44.1 kHz, 16-bit, stereo")
    glyph: "disc"
    actions: Btn { visible: s.files.count > 1; text: qsTr("Sort by track number"); onClicked: Cd.sort() }
    Drop { small: s.files.count > 0; glyph: "music"; title: qsTr("Drop music, a folder or an album"); onFiles: u => s.files.add(u) }
    Bar { visible: s.files.loading; busy: true; Layout.fillWidth: true }
    FileRows { source: s.files; visible: s.files.count > 0; glyph: "music"; ordered: true; numbered: true }
    Card {
        title: qsTranslate("Common", "Options")
        glyph: "settings"
        RowLayout { spacing: 10
            Chip { text: "WAV"; sub: qsTr("works everywhere"); on: s.format === "wav"; onClicked: s.format = "wav" }
            Chip { text: "FLAC"; sub: qsTr("with tags and cover"); on: s.format === "flac"; onClicked: s.format = "flac" } }
        Toggle { text: qsTr("Split into 80-minute discs"); on: s.split; onToggledTo: v => s.split = v }
        Toggle { text: qsTr("Renumber in list order"); on: s.renumber; onToggledTo: v => s.renumber = v }
    }
    footer: [
        T { text: s.files.count ? qsTr("Total %1 including gaps").arg(Cd.length()) : ""; dim: true; Layout.fillWidth: true },
        Btn { flat: true; visible: s.files.count > 0; text: qsTranslate("Common", "Clear"); onClicked: s.files.clear() },
        Btn { primary: true; implicitHeight: 46; glyph: "disc"; enabled: s.files.count > 0; text: qsTr("Prepare"); onClicked: { s.issues = Cd.check(); s.issues.length ? ask.open() : s.run() } }
    ]
    Sheet {
        id: ask
        title: qsTr("Check before exporting")
        Repeater { model: s.issues
            RowLayout { required property var modelData
                T { text: s.texts[modelData.key].arg(modelData.count); wrapMode: Text.Wrap; Layout.fillWidth: true }
                Btn { small: true; flat: true; text: qsTranslate("Common", "Don't warn again"); onClicked: { App.mute("cd_" + modelData.key); s.issues = s.issues.filter(i => i.key !== modelData.key) } } } }
        buttons: [Btn { text: qsTranslate("Common", "Edit tags"); onClicked: { ask.close(); win.go("tags", s.files.items.map(i => i.path)) } }, Btn { primary: true; text: qsTr("Export anyway"); onClicked: { ask.close(); s.run() } }]
    }
}
