import QtQuick
import QtQuick.Layouts
import kit

Screen {
    id: s
    property string target: App.cfg.convert.target
    property string quality: "medium"
    property string dest
    property bool copy: false
    readonly property var files: Convert.files
    readonly property bool video: Convert.targets.video.includes(target)
    readonly property bool image: Convert.targets.image.includes(target) && target !== "gif"
    Connections { target: win; function onArrived(page, payload) { if (page === "convert") Convert.files.add(payload) } }
    back: true
    title: qsTranslate("Common", "Converter")
    subtitle: qsTr("Converts between common formats. The original stays, a name that is taken gets a number.")
    glyph: "convert"
    Drop { small: s.files.count > 0; title: qsTr("Drop files or click"); note: small ? "" : qsTr("Video, audio, images and whole folders"); onFiles: u => s.files.add(u) }
    Bar { visible: s.files.loading; busy: true; Layout.fillWidth: true }
    FileRows { source: s.files; visible: s.files.count > 0 }
    Card {
        title: qsTr("Target format")
        glyph: "convert"
        Repeater {
            model: [[qsTranslate("Common", "Video"), "video"], [qsTranslate("Common", "Audio"), "audio"], [qsTr("Image"), "image"]]
            RowLayout {
                id: group
                required property var modelData
                T { text: group.modelData[0]; dim: true; Layout.preferredWidth: 90 }
                Flow { Layout.fillWidth: true; spacing: 8
                    Repeater { model: Convert.targets[group.modelData[1]].filter(t => group.modelData[1] !== "image" || t !== "gif")
                        Chip { required property string modelData; text: modelData.toUpperCase(); on: s.target === modelData; onClicked: { s.target = modelData; App.set("convert.target", modelData) } } } }
            }
        }
    }
    Card {
        visible: !s.image || s.files.items.some(i => i.type === "video")
        title: qsTranslate("Common", "Options")
        glyph: "settings"
        GridLayout {
            columns: 4
            columnSpacing: 14
            rowSpacing: 12
            Line { visible: !s.image && !["flac", "wav", "gif"].includes(s.target); label: qsTranslate("Common", "Quality"); Select { Layout.fillWidth: true; enabled: !s.copy || !s.video; value: s.quality; onChosen: v => s.quality = v; options: [{ id: "high", label: qsTr("High") }, { id: "medium", label: qsTranslate("Common", "Medium") }, { id: "small", label: qsTr("Small file") }] } }
            Line { visible: s.video; label: qsTranslate("Common", "Picture height"); Select { id: height; Layout.fillWidth: true; enabled: !s.copy; value: ""; onChosen: v => value = v; options: [{ id: "", label: qsTranslate("Common", "Unchanged") }, "2160", "1440", "1080", "720", "480", "360"] } }
            Line { label: s.image ? qsTr("Frame at") : qsTranslate("Common", "From"); Field { id: from; Layout.fillWidth: true; placeholderText: "0:00" } }
            Line { visible: !s.image; label: qsTranslate("Common", "To"); Field { id: to; Layout.fillWidth: true; placeholderText: qsTranslate("Common", "end") } }
        }
        Toggle { visible: s.video && s.target !== "gif"; text: qsTr("Change container only, no re-encoding"); note: qsTr("Instant and lossless, but the format must support the original codecs. A cut then starts at the nearest keyframe."); on: s.copy; onToggledTo: v => s.copy = v }
    }
    Card { title: qsTranslate("Common", "Save to"); glyph: "folder"; FolderField { value: s.dest; hint: qsTranslate("Common", "Next to the original file"); clearable: true; onChosen: v => s.dest = v } }
    footer: [
        T { text: s.files.count ? qsTranslate("Common", "%n file(s)", "", s.files.count) : ""; dim: true; Layout.fillWidth: true },
        Btn { flat: true; visible: s.files.count > 0; text: qsTranslate("Common", "Clear"); onClicked: s.files.clear() },
        Btn { primary: true; implicitHeight: 46; glyph: "convert"; enabled: s.files.count > 0; text: qsTr("Convert to %1").arg(s.target.toUpperCase())
            onClicked: { Convert.start({ target: s.target, quality: s.quality, height: height.value, copy: s.copy, start: from.text, end: to.text, dest: s.dest }); if (!s.files.count) win.go("queue") } }
    ]
}
