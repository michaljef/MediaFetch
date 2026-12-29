import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import kit
import "pages"

ApplicationWindow {
    id: win
    width: 1280
    height: 820
    minimumWidth: 900
    minimumHeight: 600
    visible: true
    title: "MediaFetch"
    color: Theme.bg
    property string page: "home"
    property bool narrow: width < 1040
    property bool folded: narrow
    property bool leaving: false
    property var dropped: []
    signal arrived(string page, var payload)

    readonly property var places: [
        { id: "home", glyph: "home", label: qsTr("Home"), file: "HomePage" },
        { id: "queue", glyph: "queue", label: qsTranslate("Common", "Queue"), file: "QueuePage" },
        { id: "music", glyph: "music", label: qsTranslate("Common", "Music"), file: "MusicPage" },
        { id: "library", glyph: "library", label: qsTranslate("Common", "Library"), file: "LibraryPage" },
        { id: "tools", glyph: "tools", label: qsTranslate("Common", "Tools"), file: "ToolsPage" },
        { id: "log", glyph: "log", label: qsTranslate("Common", "Log"), file: "LogPage", low: true },
        { id: "settings", glyph: "settings", label: qsTranslate("Common", "Settings"), file: "SettingsPage", low: true }
    ]
    readonly property var tools: [
        { id: "convert", glyph: "convert", label: qsTranslate("Common", "Converter"), file: "ConvertPage", note: qsTr("Video, audio and images between formats, trimming and GIF. FFmpeg.") },
        { id: "encode", glyph: "chip", label: qsTranslate("Common", "Video encoder"), file: "EncodePage", note: qsTr("HandBrake with profiles, hardware encoding and batches.") },
        { id: "tags", glyph: "tag", label: qsTranslate("Common", "Music tags"), file: "TagsPage", note: qsTr("Titles, artists, albums and covers for one track or hundreds.") },
        { id: "meta", glyph: "file", label: qsTranslate("Common", "File metadata"), file: "MetaPage", note: qsTr("Photos, videos and PDFs: editing, location, cleaning and undo.") },
        { id: "images", glyph: "image", label: qsTranslate("Common", "Images"), file: "ImagesPage", note: qsTr("Bulk download and conversion, animated format for Discord, ZIP.") },
        { id: "inspect", glyph: "list", label: qsTranslate("Common", "Format inspector"), file: "InspectPage", note: qsTr("Every stream of a video. Pick exactly the combination you want.") },
        { id: "cd", glyph: "disc", label: qsTranslate("Common", "CD export"), file: "CdPage", note: qsTr("44.1 kHz, 16-bit, track order and splitting into discs.") }
    ]
    readonly property var all: places.concat(tools)

    function go(name, payload) {
        page = name
        const l = loaders.itemAt(all.findIndex(p => p.id === name))
        l.active = true
        if (payload !== undefined) arrived(name, payload)
    }
    function send(paths) { dropped = paths; sender.open() }
    function goLink(text) { go("home", text) }

    onActiveChanged: if (active) App.lookAtClipboard()
    onClosing: e => {
        if (!leaving && Queue.summary.active > 0) { e.accepted = false; closer.open() }
    }

    component NavItem: AbstractButton {
        id: n
        property var place
        readonly property bool on: win.page === place.id || (place.id === "tools" && win.tools.some(t => t.id === win.page))
        Layout.fillWidth: true
        implicitHeight: 42
        Accessible.name: place.label
        onClicked: win.go(place.id)
        background: Rectangle {
            radius: 12
            color: n.on ? Theme.inner : n.hovered ? Theme.panel : "transparent"
            border.width: n.on || n.visualFocus ? 1 : 0
            border.color: n.visualFocus ? Theme.accentText : Theme.border
        }
        contentItem: Item {
            Icon { x: 8; name: n.place.glyph; color: n.on ? Theme.accentText : Theme.text; anchors.verticalCenter: parent.verticalCenter }
            T { x: 42; visible: !win.folded; text: n.place.label; font.weight: Font.Medium; anchors.verticalCenter: parent.verticalCenter }
            Rectangle {
                visible: n.place.id === "queue" && Queue.summary.open > 0
                anchors { right: parent.right; rightMargin: win.folded ? -4 : 6; verticalCenter: parent.verticalCenter; verticalCenterOffset: win.folded ? -10 : 0 }
                width: Math.max(20, badge.implicitWidth + 12); height: 20; radius: 10
                color: Theme.accent
                T { id: badge; anchors.centerIn: parent; text: Queue.summary.open; color: Theme.accentInk; font.pixelSize: 11; bold: true }
            }
        }
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        ToolTip.visible: win.folded && hovered
        ToolTip.text: place.label
        ToolTip.delay: 400
    }

    ColumnLayout {
        id: side
        width: win.folded ? 68 : 248
        anchors { left: parent.left; top: parent.top; bottom: parent.bottom; margins: 12 }
        spacing: 4
        RowLayout {
            Layout.preferredHeight: 48
            Layout.bottomMargin: 4
            spacing: 10
            Image { visible: !win.folded; source: "../assets/icon.png"; sourceSize: Qt.size(64, 64); Layout.preferredWidth: 32; Layout.preferredHeight: 32; Layout.leftMargin: 6; mipmap: true }
            T { visible: !win.folded; text: "MediaFetch"; font.family: Theme.display; font.pixelSize: 18; font.weight: Font.Bold; Layout.fillWidth: true }
            Btn { glyph: "sidebar"; flat: true; tip: win.folded ? qsTr("Expand sidebar") : qsTranslate("Common", "Collapse sidebar"); onClicked: win.folded = !win.folded; Layout.alignment: Qt.AlignHCenter }
        }
        AbstractButton {
            Layout.fillWidth: true
            Layout.bottomMargin: 8
            implicitHeight: 42
            Accessible.name: qsTranslate("Common", "Search")
            onClicked: palette.open()
            background: Rectangle { radius: 12; color: Theme.panel; border.color: parent.visualFocus ? Theme.accentText : Theme.border }
            contentItem: Item {
                Icon { x: 8; name: "search"; color: Theme.dim; anchors.verticalCenter: parent.verticalCenter }
                T { x: 42; visible: !win.folded; text: qsTr("Search…"); dim: true; anchors.verticalCenter: parent.verticalCenter }
                T { visible: !win.folded; text: Qt.platform.os === "osx" ? "⌘K" : "Ctrl K"; dim: true; font.pixelSize: 11; anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter } }
            }
        }
        Repeater { model: win.places.filter(p => !p.low); NavItem { required property var modelData; place: modelData } }
        Item { Layout.fillHeight: true }
        Rectangle {
            visible: Queue.summary.active > 0 && !win.folded
            Layout.fillWidth: true
            Layout.bottomMargin: 6
            implicitHeight: 62
            radius: 12
            color: Theme.panel
            border.color: Theme.border
            ColumnLayout {
                anchors { fill: parent; margins: 12 }
                RowLayout {
                    T { text: qsTr("%n running", "", Queue.summary.active); font.pixelSize: 13; Layout.fillWidth: true }
                    T { text: Queue.summary.speedText ?? ""; dim: true; font.pixelSize: 12 }
                }
                Bar { Layout.fillWidth: true; value: Queue.summary.progress }
            }
            TapHandler { onTapped: win.go("queue") }
        }
        Rectangle { Layout.fillWidth: true; Layout.bottomMargin: 6; implicitHeight: 1; color: Theme.border }
        Repeater { model: win.places.filter(p => p.low); NavItem { required property var modelData; place: modelData } }
    }

    Rectangle {
        id: panel
        anchors { left: side.right; right: parent.right; top: parent.top; bottom: parent.bottom; margins: 12 }
        radius: 18
        color: Theme.panel
        border.color: Theme.border
        DropArea {
            anchors.fill: parent
            onDropped: e => {
                const files = (e.urls ?? []).filter(u => u.toString().startsWith("file:"))
                if (files.length) win.send(files)
                else if (e.text) win.goLink(e.text)
            }
        }
        Repeater {
            id: loaders
            model: win.all.length
            Loader {
                required property int index
                anchors.fill: parent
                active: index === 0
                visible: win.all[index].id === win.page
                source: "pages/" + win.all[index].file + ".qml"
            }
        }
    }

    // ---- toasts
    Column {
        anchors { right: parent.right; bottom: parent.bottom; margins: 30 }
        spacing: 8
        z: 10
        Repeater {
            model: ListModel { id: toasts }
            Rectangle {
                id: t
                required property int index
                required property string message
                required property string kind
                required property string link
                width: Math.min(440, row.implicitWidth + 34)
                height: Math.max(48, row.implicitHeight + 22)
                radius: 12
                color: Theme.card
                border.color: kind === "error" ? Theme.bad : Theme.border
                RowLayout {
                    id: row
                    anchors { fill: parent; leftMargin: 14; rightMargin: 12 }
                    spacing: 10
                    Icon { name: t.kind === "error" ? "warn" : t.link ? "link" : "check"; color: t.kind === "error" ? Theme.bad : Theme.ok }
                    T { text: t.message; wrapMode: Text.Wrap; Layout.fillWidth: true; Layout.maximumWidth: 300; maximumLineCount: 5; elide: Text.ElideRight }
                    Btn { visible: t.link !== ""; small: true; primary: true; text: qsTr("Use"); onClicked: { win.goLink(t.link); toasts.remove(t.index) } }
                    Btn { small: true; flat: true; glyph: "close"; tip: qsTranslate("Common", "Close"); onClicked: toasts.remove(t.index) }
                }
                Timer { running: true; interval: t.kind === "error" ? 9000 : t.link ? 8000 : 3500; onTriggered: toasts.remove(t.index) }
            }
        }
    }
    function toast(message, kind, link) {
        if (toasts.count > 3) toasts.remove(0)
        toasts.append({ message: message, kind: kind, link: link ?? "" })
    }
    Connections {
        target: App
        function onToast(text, kind) { win.toast(text, kind) }
        function onClipboardFound(url) { win.toast(qsTr("There is a link in the clipboard: %1").arg(url.length > 60 ? url.slice(0, 60) + "…" : url), "ok", url) }
    }
    Connections {
        target: Queue
        function onFinished(title, ok) {
            win.toast(ok ? qsTr("Done: %1").arg(title) : qsTr("Failed: %1").arg(title), ok ? "ok" : "error")
            if (!win.active && Queue.summary.active === 0) win.alert(0)
        }
    }

    // ---- command palette
    Popup {
        id: palette
        parent: Overlay.overlay
        x: (parent.width - width) / 2
        y: 90
        width: 560
        modal: true
        focus: true
        padding: 10
        Overlay.modal: Rectangle { color: "#88000000" }
        background: Rectangle { radius: 16; color: Theme.panel; border.color: Theme.border }
        onOpened: { query.text = ""; query.forceActiveFocus() }
        readonly property var hits: {
            const q = query.text.trim().toLowerCase()
            const plainText = s => s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "")
            const found = win.all.filter(p => !q || plainText(p.label + " " + (p.note ?? "")).includes(plainText(q)))
            return q ? found.concat([{ id: "", glyph: App.linkCount(q) ? "link" : "search", label: App.linkCount(q) ? qsTr("Open link") : qsTr("Search YouTube: %1").arg(query.text.trim()) }]) : found
        }
        function run(hit) {
            if (!hit) return
            const text = query.text
            close()
            hit.id ? win.go(hit.id) : win.goLink(text)
        }
        contentItem: ColumnLayout {
            spacing: 8
            Field {
                id: query
                glyph: "search"; big: true
                Layout.fillWidth: true
                placeholderText: qsTr("A page, a tool, a link or a search")
                Keys.onDownPressed: list.incrementCurrentIndex()
                Keys.onUpPressed: list.decrementCurrentIndex()
                onTextChanged: list.currentIndex = App.linkCount(text) ? palette.hits.length - 1 : 0
                onAccepted: palette.run(palette.hits[list.currentIndex])
            }
            ListView {
                id: list
                Layout.fillWidth: true
                implicitHeight: Math.min(contentHeight, 380)
                clip: true
                model: palette.hits
                delegate: Rectangle {
                    id: d
                    required property var modelData
                    required property int index
                    width: ListView.view.width
                    height: 42
                    radius: 10
                    color: ListView.isCurrentItem || h.hovered ? Theme.inner : "transparent"
                    HoverHandler { id: h; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: palette.run(d.modelData) }
                    Icon { x: 14; name: d.modelData.glyph; color: Theme.accentText; anchors.verticalCenter: parent.verticalCenter }
                    T { x: 48; width: parent.width - 60; text: d.modelData.label; anchors.verticalCenter: parent.verticalCenter }
                }
            }
        }
    }

    // ---- what to do with dropped or chosen files
    Sheet {
        id: sender
        title: qsTr("What shall we do with it?")
        note: qsTr("Selected: %1").arg(win.dropped.length)
        Repeater {
            model: win.tools.filter(t => t.id !== "inspect")
            Btn { required property var modelData; Layout.fillWidth: true; glyph: modelData.glyph; text: modelData.label; onClicked: { sender.close(); win.go(modelData.id, win.dropped) } }
        }
        buttons: Btn { text: qsTranslate("Common", "Cancel"); flat: true; onClicked: sender.close() }
    }
    Sheet {
        id: closer
        title: qsTr("%n job(s) still running", "", Queue.summary.active)
        note: qsTr("MediaFetch does not run in the background. If you close it, the jobs stop and wait paused in the queue next time. Downloads then continue, encoding starts over.")
        buttons: [
            Btn { text: qsTr("Stay"); onClicked: closer.close() },
            Btn { text: qsTr("Stop and close"); primary: true; onClicked: { win.leaving = true; win.close() } }
        ]
    }

    Shortcut { sequences: ["Ctrl+K"]; onActivated: palette.open() }
    Shortcut { sequences: ["Ctrl+,"]; onActivated: win.go("settings") }
    Shortcut { sequences: ["Ctrl+B"]; onActivated: win.folded = !win.folded }
    Shortcut { sequences: ["Ctrl+N"]; onActivated: win.go("home", "") }
    Shortcut { sequences: ["Ctrl+Shift+V"]; onActivated: win.goLink(App.clipboard()) }
    Instantiator {
        model: 5
        Shortcut { required property int index; sequence: "Ctrl+" + (index + 1); onActivated: win.go(win.places[index].id) }
    }
}
