import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import kit

Screen {
    id: s
    property string kind: "all"
    readonly property bool inside: Library.folder.path !== undefined
    readonly property var folders: Library.folders.filter(f => (kind === "all" || f.kind === kind) && f.name.toLowerCase().includes(query.text.toLowerCase()))
    readonly property var paths: Library.files.map(f => f.path)
    fill: true
    title: inside ? Library.folder.name : qsTranslate("Common", "Library")
    subtitle: inside ? Library.folder.path : qsTr("Everything you have downloaded")
    glyph: inside && Library.folder.kind === "video" ? "film" : "library"
    actions: [
        Btn { visible: s.inside; glyph: "left"; text: qsTr("Back"); onClicked: Library.close() },
        Btn { visible: !s.inside; glyph: "copy"; text: qsTr("Find duplicates"); onClicked: Library.findDuplicates() },
        Btn { glyph: "retry"; tip: qsTr("Reload"); onClicked: Library.refresh() }
    ]
    tabs: [
        Segmented { visible: !s.inside; value: s.kind; onChosen: v => s.kind = v; options: [{ id: "all", label: qsTranslate("Common", "All") }, { id: "audio", label: qsTranslate("Common", "Music") }, { id: "video", label: qsTranslate("Common", "Video") }, { id: "playlist", label: qsTr("Playlists") }] },
        Field { id: query; visible: !s.inside; glyph: "search"; placeholderText: qsTr("Search folders"); Layout.fillWidth: true },
        Btn { visible: s.inside && s.paths.length > 0; glyph: "play"; primary: true; text: qsTr("Play"); onClicked: App.openPath(Library.folder.kind === "playlist" ? Library.folder.path : s.paths[0]) },
        Btn { visible: s.inside && s.paths.length > 0; glyph: "tag"; text: qsTranslate("Common", "Edit tags"); onClicked: win.go("tags", s.paths) },
        Btn { visible: s.inside && s.paths.length > 0; glyph: "tools"; text: qsTranslate("Common", "Send to a tool"); onClicked: win.send(s.paths) },
        Btn { visible: s.inside && Library.folder.kind === "playlist"; glyph: "sync"; text: Sync.busy ? qsTr("Comparing…") : qsTr("Synchronize"); enabled: Sync.busy === ""; onClicked: Sync.check(Library.folder.path) },
        Item { visible: s.inside; Layout.fillWidth: true },
        Btn { visible: s.inside; glyph: "folder"; text: qsTr("Open folder"); onClicked: App.reveal(Library.folder.path) }
    ]
    onVisibleChanged: if (visible) Library.refresh()
    Component.onCompleted: Library.refresh()

    Bar { visible: Library.busy; busy: true; Layout.fillWidth: true }
    Empty { visible: !Library.busy && (s.inside ? Library.files.length === 0 : s.folders.length === 0); glyph: "library"; title: qsTr("Nothing yet"); note: s.inside ? "" : qsTr("Your downloads appear here. Folders are chosen in Settings.") }
    GridView {
        id: grid
        visible: !s.inside && count > 0
        Layout.fillWidth: true
        Layout.fillHeight: true
        readonly property int per: Math.max(2, Math.floor(width / 200))
        cellWidth: Math.floor(width / per)
        cellHeight: cellWidth + 58
        model: s.folders
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: Scroll {}
        delegate: AbstractButton {
            id: d
            required property var modelData
            width: grid.cellWidth - 14
            height: grid.cellHeight - 14
            Accessible.name: modelData.name
            onClicked: Library.open(modelData)
            background: Rectangle { radius: 16; color: d.hovered ? Theme.inner : Theme.card; border.color: d.visualFocus ? Theme.accentText : Theme.border }
            contentItem: ColumnLayout {
                anchors { fill: parent; margins: 10 }
                spacing: 3
                Cover { source: d.modelData.cover; radius: 10; glyph: d.modelData.kind === "video" ? "film" : d.modelData.kind === "playlist" ? "list" : "music"; Layout.fillWidth: true; Layout.fillHeight: true }
                T { text: d.modelData.name === "individually" ? qsTr("Single files") : d.modelData.name; font.weight: Font.Medium; Layout.fillWidth: true; Layout.topMargin: 5 }
                T { text: [qsTranslate("Common", "%n file(s)", "", d.modelData.count), d.modelData.sizeText].filter(Boolean).join(" · "); dim: true; font.pixelSize: 12; Layout.fillWidth: true }
            }
            HoverHandler { cursorShape: Qt.PointingHandCursor }
        }
    }
    ListView {
        visible: s.inside && count > 0
        Layout.fillWidth: true
        Layout.fillHeight: true
        model: Library.files
        clip: true
        spacing: 2
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: Scroll {}
        delegate: Rectangle {
            id: f
            required property var modelData
            required property int index
            width: ListView.view.width - 10
            height: 56
            radius: 10
            color: h.hovered ? Theme.inner : "transparent"
            HoverHandler { id: h }
            TapHandler { onDoubleTapped: App.openPath(f.modelData.path) }
            RowLayout {
                anchors { fill: parent; leftMargin: 8; rightMargin: 8 }
                spacing: 14
                Cover { source: "image://cover/" + f.modelData.path; Layout.preferredWidth: 42; Layout.preferredHeight: 42; radius: 7; glyph: "music" }
                ColumnLayout {
                    spacing: 1
                    T { text: f.modelData.tags.title || f.modelData.name; font.weight: Font.Medium; Layout.fillWidth: true }
                    T { text: [f.modelData.info, f.modelData.origin].filter(Boolean).join(" · "); dim: true; font.pixelSize: 12; Layout.fillWidth: true }
                }
                T { text: f.modelData.length; dim: true }
                T { text: f.modelData.size; dim: true; Layout.preferredWidth: 70; horizontalAlignment: Text.AlignRight }
                Btn { small: true; flat: true; glyph: "play"; tip: qsTr("Play"); onClicked: App.openPath(f.modelData.path) }
                Btn { small: true; flat: true; glyph: "tools"; tip: qsTranslate("Common", "Send to a tool"); onClicked: win.send([f.modelData.path]) }
                Btn { small: true; flat: true; glyph: "folder"; tip: qsTranslate("Common", "Show in folder"); onClicked: App.reveal(f.modelData.path) }
            }
        }
    }
    Sheet {
        id: sync
        visible: Sync.result.url !== undefined
        onClosed: Sync.clear()
        title: qsTr("Playlist synchronization")
        note: qsTr("%n item(s) at the source, %1 on the disk.", "", Sync.result.online ?? 0).arg((Sync.result.have ?? []).length)
        Repeater {
            model: [[qsTr("New"), Sync.result.new], [qsTr("No longer at the source"), Sync.result.removed], [qsTr("Twice"), Sync.result.duplicates]].filter(g => g[1]?.length)
            Line { required property var modelData; label: modelData[0] + ": " + modelData[1].length
                T { Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 6; elide: Text.ElideRight; text: modelData[1].slice(0, 12).map(x => "• " + x.title).join("\n") } }
        }
        T { dim: true; font.pixelSize: 13; wrapMode: Text.Wrap; Layout.fillWidth: true; text: qsTr("Nothing is deleted from the disk.") }
        buttons: [
            Btn { text: qsTranslate("Common", "Close"); onClicked: Sync.clear() },
            Btn { primary: true; glyph: "download"; enabled: (Sync.result.new ?? []).length > 0; text: enabled ? qsTr("Download new") : qsTr("Everything is up to date"); onClicked: { Sync.download(); win.toast(qsTranslate("Common", "Added to queue"), "ok") } }
        ]
    }
    Sheet {
        visible: Library.searched && !Library.busy
        onClosed: Library.closeDuplicates()
        width: Math.min(760, parent.width - 60)
        title: qsTr("Duplicates")
        note: Library.duplicates.length ? qsTr("The same video saved more than once. Nothing is deleted automatically, open the file in its folder.") : qsTr("No duplicates.")
        ListView {
            Layout.fillWidth: true
            implicitHeight: Math.min(contentHeight, 420)
            clip: true
            spacing: 10
            model: Library.duplicates
            ScrollBar.vertical: Scroll {}
            delegate: Column {
                required property var modelData
                width: ListView.view.width - 10
                T { text: modelData.id; dim: true; font.pixelSize: 12 }
                Repeater { model: modelData.files
                    RowLayout { required property var modelData; width: parent.width
                        T { text: modelData.path; elide: Text.ElideMiddle; Layout.fillWidth: true }
                        T { text: modelData.sizeText; dim: true }
                        Btn { small: true; flat: true; glyph: "folder"; tip: qsTranslate("Common", "Show in folder"); onClicked: App.reveal(modelData.path) } } }
            }
        }
        buttons: Btn { text: qsTranslate("Common", "Close"); onClicked: Library.closeDuplicates() }
    }
}
