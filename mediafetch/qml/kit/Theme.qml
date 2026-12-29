pragma Singleton
import QtQuick

QtObject {
    readonly property bool dark: App.cfg.theme === "system" ? Qt.styleHints.colorScheme !== Qt.ColorScheme.Light : App.cfg.theme !== "light"
    readonly property var accents: ({ orange: ["#FFA14F", "#C2560B"], blue: ["#6FB1FF", "#1F63C6"], green: ["#5FD39A", "#147A4B"], purple: ["#B79BFF", "#6A3FD0"] })
    readonly property color accent: accents[App.cfg.accent]?.[0] ?? accents.orange[0]          // fills, always with dark text
    readonly property color accentText: (accents[App.cfg.accent] ?? accents.orange)[dark ? 0 : 1]  // text and icons on the background
    readonly property color accentInk: "#1D1206"
    readonly property color bg: dark ? "#121214" : "#EDEDF0"
    readonly property color panel: dark ? "#1C1C1F" : "#F8F8FA"
    readonly property color card: dark ? "#242428" : "#FFFFFF"
    readonly property color inner: dark ? "#303035" : "#EFEFF3"
    readonly property color hover: dark ? "#3A3A40" : "#E3E3E9"
    readonly property color border: dark ? "#35353B" : "#DADAE1"
    readonly property color text: dark ? "#F4F4F6" : "#19191C"
    readonly property color dim: dark ? "#A3A3AB" : "#5D5D66"
    readonly property color ok: dark ? "#5FD39A" : "#147A4B"
    readonly property color okBg: dark ? "#1F3A2E" : "#DDF3E7"
    readonly property color warn: dark ? "#F5D36B" : "#8A6100"
    readonly property color bad: dark ? "#FF8A80" : "#B3261E"
    readonly property color badBg: dark ? "#40262A" : "#FBE3E1"
    readonly property string font: Qt.platform.os === "windows" ? "Segoe UI Variable Text" : Qt.application.font.family
    readonly property string display: Qt.platform.os === "windows" ? "Segoe UI Variable Display" : Qt.application.font.family
    readonly property string mono: Qt.platform.os === "windows" ? "Cascadia Mono" : "monospace"
}
