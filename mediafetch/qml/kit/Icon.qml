import QtQuick
import QtQuick.Shapes

// 24x24 outline icons drawn in code, so they follow the theme and stay sharp.
Item {
    id: i
    property string name
    property real size: 20
    property color color: Theme.text
    implicitWidth: size
    implicitHeight: size
    readonly property var paths: ({
        home: "M4 11 L12 4 L20 11 M6 9.5 V20 H18 V9.5 M10 20 V14 H14 V20",
        download: "M12 4 V15 M7 10.5 L12 15.5 L17 10.5 M5 20 H19",
        queue: "M4 6 H20 M4 12 H20 M4 18 H13 M17 15.5 V20.5 L21 18 Z",
        music: "M9 18 V6 L19 4 V16 M9 18 A2.5 2.5 0 1 1 4 18 A2.5 2.5 0 1 1 9 18 M19 16 A2.5 2.5 0 1 1 14 16 A2.5 2.5 0 1 1 19 16",
        library: "M5 4 V20 M9 4 V20 M13 5 L18.5 19.5 M3 20 H21",
        tools: "M4 4 H10 V10 H4 Z M14 4 H20 V10 H14 Z M4 14 H10 V20 H4 Z M14 14 H20 V20 H14 Z",
        settings: "M4 7 H13 M19 7 H20 M16 9.5 A2.5 2.5 0 1 1 16 4.5 A2.5 2.5 0 1 1 16 9.5 M4 17 H5 M11 17 H20 M8 19.5 A2.5 2.5 0 1 1 8 14.5 A2.5 2.5 0 1 1 8 19.5",
        log: "M5 4 H19 V20 H5 Z M8 9 L11 12 L8 15 M12.5 15.5 H16",
        search: "M10.5 17 A6.5 6.5 0 1 1 10.5 4 A6.5 6.5 0 1 1 10.5 17 M15.5 15.5 L20 20",
        convert: "M4 9 H18 L14.5 5.5 M20 15 H6 L9.5 18.5",
        film: "M4 5 H20 V19 H4 Z M8 5 V19 M16 5 V19 M4 9.7 H8 M4 14.3 H8 M16 9.7 H20 M16 14.3 H20",
        tag: "M4 4 H12 L20.5 12.5 L12.5 20.5 L4 12 Z M8.5 8.5 H8.6",
        image: "M4 5 H20 V19 H4 Z M4 16 L9 11 L13 15 L16 12.5 L20 16 M15 9 H15.1",
        disc: "M12 21 A9 9 0 1 1 12 3 A9 9 0 1 1 12 21 M12 14.5 A2.5 2.5 0 1 1 12 9.5 A2.5 2.5 0 1 1 12 14.5",
        globe: "M12 21 A9 9 0 1 1 12 3 A9 9 0 1 1 12 21 M3 12 H21 M12 3 C7.5 8 7.5 16 12 21 M12 3 C16.5 8 16.5 16 12 21",
        info: "M12 21 A9 9 0 1 1 12 3 A9 9 0 1 1 12 21 M12 11 V16.5 M12 7.6 H12.1",
        warn: "M12 4 L21 19.5 H3 Z M12 10 V14 M12 16.7 H12.1",
        check: "M5 12.5 L10 17.5 L19.5 7",
        close: "M6 6 L18 18 M18 6 L6 18",
        plus: "M12 5 V19 M5 12 H19",
        pause: "M9 5 V19 M15 5 V19",
        play: "M7 5 L19 12 L7 19 Z",
        stop: "M7 7 H17 V17 H7 Z",
        retry: "M19.5 12 A7.5 7.5 0 1 1 17 6.4 M17.5 3 V7 H13.5",
        folder: "M3.5 6 H9.5 L11.5 8.5 H20.5 V19 H3.5 Z",
        file: "M6 3.5 H14 L18.5 8 V20.5 H6 Z M14 3.5 V8 H18.5",
        up: "M6 14.5 L12 8.5 L18 14.5",
        down: "M6 9.5 L12 15.5 L18 9.5",
        left: "M14.5 6 L8.5 12 L14.5 18",
        right: "M9.5 6 L15.5 12 L9.5 18",
        trash: "M4.5 7 H19.5 M9.5 7 V4 H14.5 V7 M6.5 7 L7.5 20 H16.5 L17.5 7 M10.5 11 V16 M13.5 11 V16",
        copy: "M8.5 8.5 H19.5 V20 H8.5 Z M15.5 8.5 V4 H4.5 V15.5 H8.5",
        link: "M10 14 L14 10 M8.5 11 L6 13.5 A3.2 3.2 0 0 0 10.5 18 L13 15.5 M15.5 13 L18 10.5 A3.2 3.2 0 0 0 13.5 6 L11 8.5",
        list: "M9 6 H20 M9 12 H20 M9 18 H20 M4.5 6 H4.6 M4.5 12 H4.6 M4.5 18 H4.6",
        sidebar: "M4 5 H20 V19 H4 Z M9.5 5 V19",
        lock: "M6 11 H18 V20 H6 Z M8.5 11 V8 A3.5 3.5 0 0 1 15.5 8 V11",
        chip: "M7 7 H17 V17 H7 Z M10 3.5 V7 M14 3.5 V7 M10 17 V20.5 M14 17 V20.5 M3.5 10 H7 M3.5 14 H7 M17 10 H20.5 M17 14 H20.5",
        sync: "M5 10 A7.5 7.5 0 0 1 18.5 8 M19 4 V8.5 H14.5 M19 14 A7.5 7.5 0 0 1 5.5 16 M5 20 V15.5 H9.5",
        paint: "M12 20.5 A8.5 8.5 0 1 1 20.5 12 C20.5 15 17 14.5 15.5 14.5 C13 14.5 14.5 17.5 13.5 19.5 C13.2 20.2 12.7 20.5 12 20.5 M8 12 H8.1 M10 8 H10.1 M15 8 H15.1",
        save: "M5 4.5 H16 L19.5 8 V19.5 H5 Z M8 4.5 V9 H14.5 V4.5 M8 19.5 V13.5 H16.5 V19.5"
    })
    Shape {
        width: 24; height: 24
        scale: i.size / 24
        transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: i.color
            strokeWidth: 1.7
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: i.paths[i.name] ?? "" }
        }
    }
}
