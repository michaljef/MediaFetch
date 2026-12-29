import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import kit

Screen {
    id: s
    property bool past: false
    readonly property var sum: Queue.summary
    fill: true
    title: qsTranslate("Common", "Queue")
    subtitle: sum.open ? [sum.active ? qsTr("%n running", "", sum.active) : "", sum.waiting ? qsTr("%n waiting", "", sum.waiting) : "", sum.paused ? qsTr("%n paused", "", sum.paused) : "", sum.speedText].filter(Boolean).join(" · ") : qsTr("Nothing is running")
    glyph: "queue"
    actions: [
        Btn { visible: s.sum.active + s.sum.waiting > 0; glyph: "pause"; text: qsTr("Pause all"); onClicked: Queue.bulk("pause") },
        Btn { visible: s.sum.paused > 0; glyph: "play"; text: qsTr("Resume"); primary: true; onClicked: Queue.bulk("resume") }
    ]
    tabs: [
        Segmented {
            value: s.past ? "past" : Queue.filter
            onChosen: v => { s.past = v === "past"; if (!s.past) Queue.filter = v }
            options: [{ id: "all", label: qsTranslate("Common", "All") }, { id: "open", label: qsTr("In progress"), count: s.sum.open }, { id: "done", label: qsTr("Finished"), count: s.sum.done }, { id: "failed", label: qsTr("Failed"), count: s.sum.failed }, { id: "past", label: qsTr("History") }]
        },
        Item { Layout.fillWidth: true },
        Btn { visible: !s.past && s.sum.failed > 0; small: true; glyph: "retry"; text: qsTr("Retry failed"); onClicked: Queue.bulk("retry") },
        Btn { visible: !s.past && s.sum.done + s.sum.failed > 0; small: true; flat: true; text: qsTr("Clear finished"); onClicked: Queue.bulk("clear") },
        Btn { visible: s.past && Queue.history.length > 0; small: true; flat: true; text: qsTr("Clear history"); onClicked: Queue.bulk("history") }
    ]
    Empty { visible: s.past ? Queue.history.length === 0 : list.count === 0; glyph: s.past ? "log" : "download"; title: s.past ? qsTr("History is empty") : qsTr("Nothing here"); note: s.past ? "" : qsTr("Downloads, conversions, encoding and tag edits line up here.") }
    ListView {
        id: list
        visible: !s.past && count > 0
        Layout.fillWidth: true
        Layout.fillHeight: true
        model: Queue.rows
        clip: true
        spacing: 10
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: Scroll {}
        delegate: Rectangle {
            id: d
            required property var job
            required property int index
            readonly property bool failed: job.state === "failed"
            width: ListView.view.width - 10
            height: Math.max(92, body.implicitHeight + 28)
            radius: 16
            color: Theme.card
            border.color: Theme.border
            RowLayout {
                id: body
                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 14; rightMargin: 14 }
                spacing: 16
                Cover { source: d.job.thumb; Layout.preferredWidth: 104; Layout.preferredHeight: 62; radius: 9 }
                ColumnLayout {
                    spacing: 5
                    RowLayout {
                        spacing: 10
                        T { text: d.job.title; bold: true; font.pixelSize: 15; Layout.fillWidth: true }
                        Rectangle {
                            implicitWidth: lab.implicitWidth + 18; implicitHeight: 22; radius: 11
                            color: d.job.state === "completed" ? Theme.okBg : d.failed ? Theme.badBg : Theme.inner
                            T { id: lab; anchors.centerIn: parent; text: d.job.label; font.pixelSize: 12; color: d.job.state === "completed" ? Theme.ok : d.failed ? Theme.bad : d.job.active ? Theme.accentText : Theme.dim }
                        }
                    }
                    Bar { visible: d.job.active || (d.job.state === "paused" && d.job.progress > 0); value: d.job.progress; busy: d.job.active && d.job.progress <= 0; fill: d.job.active ? Theme.accent : Theme.dim; Layout.fillWidth: true }
                    RowLayout {
                        visible: !d.failed
                        T { text: [d.job.kind, d.job.platform, d.job.active ? d.job.status : d.job.result].filter(Boolean).join(" · "); dim: true; font.pixelSize: 13; Layout.fillWidth: true }
                        T { visible: text !== ""; text: d.job.active ? [d.job.progress > 0 ? Math.floor(d.job.progress) + " %" : "", d.job.line].filter(Boolean).join(" · ") : ""; dim: true; font.pixelSize: 13 }
                    }
                    T { visible: d.failed; text: d.job.error; color: Theme.bad; font.pixelSize: 13; wrapMode: Text.Wrap; maximumLineCount: 4; elide: Text.ElideRight; Layout.fillWidth: true }
                }
                RowLayout {
                    spacing: 2
                    Btn { visible: d.job.state === "queued"; flat: true; small: true; glyph: "up"; tip: qsTr("Earlier"); onClicked: Queue.move(d.job.id, -1) }
                    Btn { visible: d.job.state === "queued"; flat: true; small: true; glyph: "down"; tip: qsTr("Later"); onClicked: Queue.move(d.job.id, 1) }
                    Btn { visible: (d.job.active || d.job.state === "queued") && d.job.pausable; flat: true; glyph: "pause"; tip: qsTr("Pause"); onClicked: Queue.act("pause", d.job.id) }
                    Btn { visible: d.job.state === "paused"; flat: true; glyph: "play"; tip: qsTr("Resume"); onClicked: Queue.act("resume", d.job.id) }
                    Btn { visible: d.failed || d.job.state === "cancelled"; flat: true; glyph: "retry"; tip: qsTranslate("Common", "Try again"); onClicked: Queue.act("retry", d.job.id) }
                    Btn { visible: d.job.state === "completed" && d.job.file !== ""; flat: true; glyph: "play"; tip: qsTranslate("Common", "Open"); onClicked: App.openPath(d.job.file) }
                    Btn { visible: d.job.state === "completed" && d.job.files > 0; flat: true; glyph: "tools"; tip: qsTranslate("Common", "Send to a tool"); onClicked: win.send(Queue.outputs(d.job.id)) }
                    Btn { visible: d.job.dest !== ""; flat: true; glyph: "folder"; tip: qsTranslate("Common", "Show in folder"); onClicked: App.reveal(d.job.file || d.job.dest) }
                    Btn { flat: true; glyph: "close"; tip: d.job.active || ["queued", "paused"].includes(d.job.state) ? qsTranslate("Common", "Cancel") : qsTranslate("Common", "Remove from the list")
                        onClicked: Queue.act(d.job.active || ["queued", "paused"].includes(d.job.state) ? "cancel" : "remove", d.job.id) }
                }
            }
        }
    }
    ListView {
        id: past
        visible: s.past && count > 0
        Layout.fillWidth: true
        Layout.fillHeight: true
        model: s.past ? Queue.history : []
        clip: true
        spacing: 4
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: Scroll {}
        delegate: Rectangle {
            id: h
            required property var modelData
            width: ListView.view.width - 10
            height: 50
            radius: 10
            color: hv.hovered ? Theme.inner : "transparent"
            HoverHandler { id: hv }
            RowLayout {
                anchors { fill: parent; leftMargin: 12; rightMargin: 8 }
                spacing: 14
                Icon { name: h.modelData.state === "completed" ? "check" : h.modelData.state === "failed" ? "warn" : "close"; color: h.modelData.state === "completed" ? Theme.ok : h.modelData.state === "failed" ? Theme.bad : Theme.dim }
                T { text: h.modelData.title; Layout.fillWidth: true }
                T { text: h.modelData.kind; dim: true; font.pixelSize: 13 }
                T { text: h.modelData.when; dim: true; font.pixelSize: 13 }
                Btn { small: true; flat: true; visible: h.modelData.url !== ""; glyph: "download"; tip: qsTr("Download again"); onClicked: win.goLink(h.modelData.url) }
                Btn { small: true; flat: true; visible: h.modelData.file !== ""; glyph: "folder"; tip: qsTranslate("Common", "Show in folder"); onClicked: App.reveal(h.modelData.file) }
            }
        }
    }
}
