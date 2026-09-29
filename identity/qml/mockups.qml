// Design mockups for the MARTIN bar: qml mockups.qml -- OUT.png [horizon|console|visor]
import QtQuick
import QtQuick.Window
import QtQuick.Effects
import org.kde.kirigami as Kirigami

Window {
    id: win
    readonly property var args: Qt.application.arguments.slice(Qt.application.arguments.indexOf("--") + 1)
    readonly property string out: args[0] || "/tmp/mock.png"
    readonly property string variant: args[1] || "horizon"
    width: 160; height: 90; visible: true; color: "black"

    readonly property string mono: "JetBrainsMono Nerd Font"
    readonly property string display: "Inter Variable"
    readonly property color cyan: "#22d3ee"
    readonly property color ink: "#e6ecff"
    readonly property color dim: "#7f8aa6"
    readonly property var apps: ["systemsettings", "plasmadiscover", "org.kde.dolphin", "chromium", "utilities-terminal", "applications-multimedia", "accessories-text-editor"]
    readonly property int activeApp: 4

    component Brackets: Item {
        property color color: win.cyan
        property real len: 10
        property real th: 1.5
        Rectangle { width: parent.len; height: parent.th; color: parent.color }
        Rectangle { width: parent.th; height: parent.len; color: parent.color }
        Rectangle { x: parent.width - parent.len; width: parent.len; height: parent.th; color: parent.color }
        Rectangle { x: parent.width - parent.th; width: parent.th; height: parent.len; color: parent.color }
        Rectangle { y: parent.height - parent.th; width: parent.len; height: parent.th; color: parent.color }
        Rectangle { y: parent.height - parent.len; width: parent.th; height: parent.len; color: parent.color }
        Rectangle { x: parent.width - parent.len; y: parent.height - parent.th; width: parent.len; height: parent.th; color: parent.color }
        Rectangle { x: parent.width - parent.th; y: parent.height - parent.len; width: parent.th; height: parent.len; color: parent.color }
    }
    // Luminous glyph icon: desaturated + cyan-tinted, full colour when active.
    component Glyph: Item {
        property string name
        property bool on: false
        property real size: 40
        width: size; height: size
        Kirigami.Icon { id: ic; anchors.fill: parent; source: parent.name; visible: false; layer.enabled: true }
        MultiEffect {
            anchors.fill: parent
            source: ic
            saturation: parent.on ? 0.15 : -1.0
            brightness: parent.on ? 0.05 : 0.30
            colorization: parent.on ? 0.0 : 0.60
            colorizationColor: win.cyan
            opacity: parent.on ? 1 : 0.78
            shadowEnabled: parent.on
            shadowColor: win.cyan
            shadowBlur: 0.8
            shadowOpacity: 0.7
            shadowVerticalOffset: 0
            shadowHorizontalOffset: 0
        }
    }
    component Gauge: Column {   // segmented HUD meter
        property string label
        property real value: 0.5
        property color tint: win.cyan
        property int segs: 10
        spacing: 5
        Text { text: parent.label; font.family: win.mono; font.pixelSize: 10; font.letterSpacing: 2; color: win.dim }
        Row {
            spacing: 2
            Repeater {
                model: parent.parent.segs
                Rectangle { width: 6; height: 10; color: index < Math.round(parent.parent.value * parent.parent.segs) ? parent.parent.tint : Qt.rgba(1, 1, 1, 0.1) }
            }
        }
    }

    Item {
        id: shot
        width: 1920; height: 1080

        Image { anchors.fill: parent; source: "../wallpaper/MartinOS/contents/images/1920x1080.png" }
        // A fake window so the scene reads like a desktop in use.
        Rectangle {
            x: 330; y: 130; width: 1260; height: 700; radius: 4
            color: Qt.rgba(0.04, 0.05, 0.10, 0.92); border.width: 1; border.color: Qt.rgba(0.55, 0.8, 1, 0.12)
            visible: win.variant !== "horizon"
            Text { x: 24; y: 18; text: "Work : claude — Konsole"; font.family: win.display; font.pixelSize: 13; color: win.dim }
        }
        Rectangle {
            x: 380; y: 120; width: 1160; height: 620; radius: 4
            color: Qt.rgba(0.04, 0.05, 0.10, 0.92); border.width: 1; border.color: Qt.rgba(0.55, 0.8, 1, 0.12)
            visible: win.variant === "horizon"
            Text { x: 24; y: 18; text: "Work : claude — Konsole"; font.family: win.display; font.pixelSize: 13; color: win.dim }
        }

        // ================= A: HORIZON =================
        Item {
            anchors.fill: parent
            visible: win.variant === "horizon"
            // Apps ride the horizon arc on both sides of the orb.
            Repeater {
                model: win.apps
                delegate: Item {
                    readonly property int side: index < 3 ? -1 : 1
                    readonly property int k: index < 3 ? 3 - index : index - 2
                    readonly property real dx: side * (110 + k * 112)
                    x: 960 + dx - 22
                    y: 2322 - Math.sqrt(1417 * 1417 - dx * dx) - 22
                    width: 44; height: 44
                    Glyph { anchors.fill: parent; name: modelData; on: index === win.activeApp; size: 44 }
                    Brackets { anchors.fill: parent; anchors.margins: -8; visible: index === win.activeApp; len: 8 }
                    Rectangle { visible: index === win.activeApp || index === 2 || index === 3; anchors.horizontalCenter: parent.horizontalCenter; y: 56; width: index === win.activeApp ? 18 : 8; height: 2; color: index === win.activeApp ? win.cyan : Qt.rgba(1, 1, 1, 0.45) }
                }
            }
            Repeater {   // rail: dotted arc the apps ride on
                model: 90
                Rectangle {
                    readonly property real dx: (index - 45) * 16
                    x: 960 + dx; y: 2322 - Math.sqrt(1417 * 1417 - dx * dx) + 30
                    width: 2; height: 2
                    color: Qt.rgba(0.13, 0.83, 0.93, 0.45 - Math.abs(index - 45) / 110)
                }
            }
            Item {   // the orb on the horizon
                x: 960 - 60; y: 905 - 60
                width: 120; height: 120
                Rectangle { anchors.centerIn: parent; width: 150; height: 150; radius: 75; color: Qt.alpha(win.cyan, 0.08) }
                Image { anchors.fill: parent; source: "orb-still.png"; smooth: true }
            }
            Text { x: 960 - width / 2; y: 905 + 74; text: "MARTIN · READY"; font.family: win.mono; font.pixelSize: 10; font.letterSpacing: 3; color: win.dim }
            // Corner readouts, no bar.
            Column {
                x: 48; y: 1080 - 150
                spacing: 6
                Text { text: "TUE 29.09.2026"; font.family: win.mono; font.pixelSize: 11; font.letterSpacing: 3; color: Qt.alpha(win.cyan, 0.85) }
                Text { text: "20:39"; font.family: win.mono; font.pixelSize: 54; font.weight: Font.Light; color: win.ink }
                Row { spacing: 3; Repeater { model: 60; Rectangle { width: 2; height: index % 5 === 0 ? 8 : 4; anchors.bottom: parent.bottom; color: index < 23 ? win.cyan : Qt.rgba(1, 1, 1, 0.12) } } }
            }
            Row {
                x: 1920 - width - 48; y: 1080 - 110
                spacing: 28
                Gauge { label: "PWR 84%"; value: 0.84 }
                Gauge { label: "NET ▲▼"; value: 0.7; segs: 5 }
                Gauge { label: "VOL 60"; value: 0.6 }
                Gauge { label: "CPU 12"; value: 0.12; tint: "#a78bfa" }
            }
        }

        // ================= B: CONSOLE =================
        Item {
            anchors.fill: parent
            visible: win.variant === "console"
            component Module: Item {
                property string title
                height: 76
                Rectangle { anchors.fill: parent; radius: 2; color: Qt.rgba(0.03, 0.04, 0.09, 0.82); border.width: 1; border.color: Qt.rgba(0.55, 0.8, 1, 0.14) }
                Brackets { anchors.fill: parent; len: 10; color: Qt.alpha(win.cyan, 0.8) }
                Text { x: 12; y: 7; text: parent.title; font.family: win.mono; font.pixelSize: 8; font.letterSpacing: 2.5; color: win.dim }
            }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                y: 1080 - 76 - 18
                spacing: 10
                Module {   // Martin
                    title: "MARTIN"
                    width: 250
                    Image { x: 6; y: 8; width: 64; height: 64; source: "orb-still.png" }
                    Column {
                        x: 76; y: 26; spacing: 3
                        Text { text: "LISTENING"; font.family: win.mono; font.pixelSize: 9; font.letterSpacing: 2; color: win.cyan }
                        Text { text: "“open my downloads…”"; font.family: win.display; font.pixelSize: 13; color: win.ink }
                    }
                }
                Module {   // apps
                    title: "APPS"
                    width: win.apps.length * 58 + 16
                    Row {
                        x: 12; y: 24; spacing: 18
                        Repeater {
                            model: win.apps
                            Item {
                                width: 40; height: 40
                                Glyph { anchors.fill: parent; name: modelData; on: index === win.activeApp }
                                Rectangle { visible: index === win.activeApp || index === 2; anchors.horizontalCenter: parent.horizontalCenter; y: 44; width: index === win.activeApp ? 16 : 7; height: 2; color: index === win.activeApp ? win.cyan : Qt.rgba(1, 1, 1, 0.45) }
                            }
                        }
                    }
                }
                Module {   // now playing
                    title: "NOW PLAYING"
                    width: 250
                    Rectangle { x: 12; y: 22; width: 44; height: 44; color: "#1db954"; radius: 2 }
                    Column {
                        x: 66; y: 24; spacing: 4
                        Text { text: "Midnight City"; font.family: win.display; font.pixelSize: 13; color: win.ink }
                        Text { text: "M83"; font.family: win.display; font.pixelSize: 11; color: win.dim }
                        Row { spacing: 2; Repeater { model: 28; Rectangle { width: 3; height: 2 + Math.abs(Math.sin(index * 1.3)) * 10; anchors.bottom: parent.bottom; color: index < 11 ? win.cyan : Qt.rgba(1, 1, 1, 0.15) } } }
                    }
                }
                Module {   // system
                    title: "SYSTEM"
                    width: 250
                    Row { x: 12; y: 30; spacing: 18
                        Gauge { label: "PWR"; value: 0.84; segs: 6 }
                        Gauge { label: "NET"; value: 0.8; segs: 4 }
                        Gauge { label: "VOL"; value: 0.6; segs: 6 }
                    }
                }
                Module {   // clock
                    title: "TUE 29.09"
                    width: 150
                    Text { x: 14; y: 24; text: "20:39"; font.family: win.mono; font.pixelSize: 30; font.weight: Font.Light; color: win.ink }
                    Row { x: 16; y: 62; spacing: 2; Repeater { model: 20; Rectangle { width: 2; height: 4; color: index < 8 ? win.cyan : Qt.rgba(1, 1, 1, 0.12) } } }
                }
            }
        }

        // ================= C: VISOR =================
        Item {
            anchors.fill: parent
            visible: win.variant === "visor"
            Rectangle {
                width: parent.width; height: 34
                color: Qt.rgba(0.02, 0.03, 0.07, 0.85)
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Qt.alpha(win.cyan, 0.35) }
                Row {
                    x: 14; anchors.verticalCenter: parent.verticalCenter; spacing: 14
                    Image { width: 34; height: 34; anchors.verticalCenter: parent.verticalCenter; source: "orb-still.png" }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: "MARTIN  //  READY  //  CODEX"; font.family: win.mono; font.pixelSize: 10; font.letterSpacing: 2.5; color: win.dim }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: "▸  KONSOLE  —  Work : claude"; font.family: win.mono; font.pixelSize: 10; font.letterSpacing: 1.5; color: win.ink }
                }
                Text { anchors.centerIn: parent; text: "20:39:23   TUE 29.09"; font.family: win.mono; font.pixelSize: 12; font.letterSpacing: 2; color: win.ink }
                Row {
                    anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter; spacing: 18
                    Repeater {
                        model: [["CPU", 0.12, "#a78bfa"], ["MEM", 0.46, "#22d3ee"], ["NET", 0.7, "#22d3ee"], ["VOL", 0.6, "#22d3ee"], ["PWR", 0.84, "#34d399"]]
                        Row {
                            spacing: 6
                            Text { anchors.verticalCenter: parent.verticalCenter; text: modelData[0]; font.family: win.mono; font.pixelSize: 9; font.letterSpacing: 2; color: win.dim }
                            Row { anchors.verticalCenter: parent.verticalCenter; spacing: 2; Repeater { model: 8; Rectangle { width: 4; height: 9; color: index < Math.round(modelData[1] * 8) ? modelData[2] : Qt.rgba(1, 1, 1, 0.1) } } }
                        }
                    }
                }
            }
            // Dock, risen (it hides until the pointer touches the bottom edge).
            Item {
                anchors.horizontalCenter: parent.horizontalCenter
                y: 1080 - 84
                width: win.apps.length * 70 + 30; height: 70
                Rectangle { anchors.fill: parent; radius: 2; color: Qt.rgba(0.03, 0.04, 0.09, 0.8); border.width: 1; border.color: Qt.rgba(0.55, 0.8, 1, 0.14) }
                Brackets { anchors.fill: parent; len: 12 }
                Row {
                    anchors.centerIn: parent; spacing: 22
                    Repeater {
                        model: win.apps
                        Item {
                            width: index === win.activeApp - 1 ? 60 : index === win.activeApp ? 52 : 46; height: width
                            anchors.bottom: parent.bottom
                            Glyph { anchors.fill: parent; size: parent.width; name: modelData; on: index === win.activeApp || index === win.activeApp - 1 }
                        }
                    }
                }
                Text { x: (win.activeApp - 1) * 68 + 8; y: -26; text: "[ SPOTIFY ]"; font.family: win.mono; font.pixelSize: 10; font.letterSpacing: 2; color: win.cyan }
            }
        }

        // Label
        Text {
            x: 48; y: win.variant === "visor" ? 60 : 36
            text: win.variant === "horizon" ? "A  //  HORIZON" : win.variant === "console" ? "B  //  CONSOLE" : "C  //  VISOR"
            font.family: win.mono; font.pixelSize: 22; font.letterSpacing: 6; color: "#ffffff"
            style: Text.Raised; styleColor: "#000"
        }
    }

    Timer { interval: 1200; running: true; onTriggered: shot.grabToImage(r => { r.saveToFile(win.out); Qt.quit() }) }
}
