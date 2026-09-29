// MARTIN's hands, made visible: a click-through overlay that shows what martin-ui is doing.
//   qml Fx.qml        (martin-fx.service) — listens on ws://127.0.0.1:47801
// Messages: {"kind": "press|open|set|type|key|focus|act|menu", "rect": [x,y,w,h] (screen),
//            "win": [x,y,w,h], "verb": "Press", "label": "New Tab", "keys": ["Ctrl","S"]}
// The surface is a layer-shell overlay with no input and no keyboard focus, mapped only
// while an effect is playing.
import QtQuick
import QtQuick.Window
import QtQuick.Effects
import QtWebSockets
import org.kde.layershell as LS

Window {
    id: win
    width: Screen.width
    height: Screen.height
    color: "transparent"
    title: "martin-fx"
    flags: Qt.FramelessWindowHint | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus
    visible: false

    LS.Window.layer: LS.Window.LayerOverlay
    LS.Window.anchors: LS.Window.AnchorTop | LS.Window.AnchorBottom | LS.Window.AnchorLeft | LS.Window.AnchorRight
    LS.Window.keyboardInteractivity: LS.Window.KeyboardInteractivityNone
    LS.Window.exclusionZone: -1
    LS.Window.scope: "martin-fx"
    LS.Window.activateOnShow: false

    readonly property var tints: ({
        press: "#22d3ee", open: "#22d3ee", act: "#38bdf8", menu: "#38bdf8",
        set: "#a78bfa", type: "#a78bfa", key: "#60a5fa", focus: "#2dd4bf", risky: "#fb7185"
    })
    property string kind: "press"
    property color accent: tints[kind] || "#22d3ee"
    property var rect: null          // [x,y,w,h] of the control
    property var winRect: null       // [x,y,w,h] of the window being driven
    property string verb: ""
    property string label: ""
    property var keys: []
    property real live: 0            // 0..1 overall fade
    property int seq: 0

    Behavior on accent { ColorAnimation { duration: 180 } }

    function handle(msg) {
        var m
        try { m = JSON.parse(msg) } catch (e) { return }
        kind = m.kind || "press"
        verb = m.verb || ""
        label = m.label || ""
        keys = m.keys || []
        if (m.win) winRect = m.win
        rect = m.rect || null
        seq++
        if (!visible) {
            // the ghost glides in from just above-left of the first target
            var c = center()
            ghost.jump(c.x - 70, c.y - 50)
            visible = true
        }
        fadeOut.stop()
        live = 1
        var t = center()
        ghost.glide(t.x, t.y)
        if (rect && (kind === "press" || kind === "open" || kind === "act" || kind === "menu"))
            ripple.fire(t.x, t.y)
        idle.restart()
    }

    function center() {
        if (rect) return { x: rect[0] + rect[2] / 2, y: rect[1] + rect[3] / 2 }
        if (winRect) return { x: winRect[0] + winRect[2] / 2, y: winRect[1] + winRect[3] - 70 }
        return { x: width / 2, y: height - 140 }
    }

    Behavior on live { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
    Timer { id: idle; interval: 1500; onTriggered: { win.live = 0; fadeOut.start() } }
    Timer { id: fadeOut; interval: 320; onTriggered: { win.visible = false; win.winRect = null; win.rect = null } }

    WebSocketServer {
        host: "127.0.0.1"
        port: 47801
        listen: true
        onClientConnected: function(sock) {
            sock.onTextMessageReceived.connect(function(m) { win.handle(m) })
        }
    }

    Item {
        anchors.fill: parent
        opacity: win.live

        // ---- the window MARTIN is driving: faint outline + bright HUD corners
        Item {
            id: frame
            visible: win.winRect !== null
            x: win.winRect ? win.winRect[0] - 6 : 0
            y: win.winRect ? win.winRect[1] - 6 : 0
            width: win.winRect ? win.winRect[2] + 12 : 0
            height: win.winRect ? win.winRect[3] + 12 : 0
            Behavior on x { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
            Behavior on y { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
            Behavior on width { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
            Behavior on height { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }

            Rectangle {
                anchors.fill: parent
                radius: 12
                color: "transparent"
                border.width: 1
                border.color: Qt.alpha(win.accent, 0.35)
            }
            Repeater {
                model: 4
                Item {
                    readonly property bool isRight: index % 2 === 1
                    readonly property bool isBottom: index > 1
                    x: isRight ? frame.width - 26 : 0
                    y: isBottom ? frame.height - 26 : 0
                    width: 26; height: 26
                    Rectangle { x: 0; y: parent.isBottom ? 23 : 0; width: 26; height: 3; radius: 1.5; color: win.accent }
                    Rectangle { x: parent.isRight ? 23 : 0; y: 0; width: 3; height: 26; radius: 1.5; color: win.accent }
                }
            }
            layer.enabled: true
            layer.effect: MultiEffect {
                shadowEnabled: true; shadowColor: win.accent; shadowBlur: 0.8
                shadowHorizontalOffset: 0; shadowVerticalOffset: 0; shadowOpacity: 0.9
            }
        }

        // ---- the control itself
        Rectangle {
            id: ring
            visible: win.rect !== null
            readonly property real pad: 5
            x: win.rect ? win.rect[0] - pad : 0
            y: win.rect ? win.rect[1] - pad : 0
            width: win.rect ? win.rect[2] + 2 * pad : 0
            height: win.rect ? win.rect[3] + 2 * pad : 0
            radius: Math.min(12, height / 2)
            color: Qt.alpha(win.accent, 0.08)
            border.width: 2
            border.color: win.accent
            Behavior on x { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
            Behavior on y { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
            Behavior on width { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
            Behavior on height { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
            layer.enabled: true
            layer.effect: MultiEffect {
                shadowEnabled: true; shadowColor: win.accent; shadowBlur: 1.0
                shadowHorizontalOffset: 0; shadowVerticalOffset: 0; shadowOpacity: 1
            }
            // breathe while waiting (typing, confirmation)
            SequentialAnimation on opacity {
                running: win.visible && (win.kind === "type" || win.kind === "set" || win.kind === "risky")
                loops: Animation.Infinite
                NumberAnimation { from: 1; to: 0.55; duration: 520; easing.type: Easing.InOutSine }
                NumberAnimation { from: 0.55; to: 1; duration: 520; easing.type: Easing.InOutSine }
            }
        }

        // ---- ripple where it "presses"
        Item {
            id: ripple
            function fire(cx, cy) { x = cx; y = cy; rip.restart() }
            Repeater {
                model: 2
                Rectangle {
                    id: rr
                    property real s: 0
                    x: -width / 2; y: -height / 2
                    width: 16 + s * 70; height: width; radius: width / 2
                    color: "transparent"
                    border.width: 2
                    border.color: win.accent
                    opacity: (1 - s) * 0.9
                    Connections {
                        target: rip
                        function onStarted() { rr.s = 0; grow.start() }
                    }
                    SequentialAnimation {
                        id: grow
                        PauseAnimation { duration: 230 + index * 110 }
                        NumberAnimation { target: rr; property: "s"; from: 0; to: 1; duration: 520; easing.type: Easing.OutCubic }
                    }
                }
            }
            SequentialAnimation { id: rip; PauseAnimation { duration: 1 } }
        }

        // ---- the ghost cursor: MARTIN's fingertip
        Item {
            id: ghost
            width: 0; height: 0
            function jump(px, py) { gx.enabled = false; gy.enabled = false; x = px; y = py; gx.enabled = true; gy.enabled = true }
            function glide(px, py) { x = px; y = py }
            Behavior on x { id: gx; NumberAnimation { duration: 230; easing.type: Easing.OutCubic } }
            Behavior on y { id: gy; NumberAnimation { duration: 230; easing.type: Easing.OutCubic } }
            Rectangle {
                x: -22; y: -22; width: 44; height: 44; radius: 22
                color: Qt.alpha(win.accent, 0.28)
                layer.enabled: true
                layer.effect: MultiEffect { blurEnabled: true; blur: 1.0; blurMax: 24 }
            }
            Rectangle {
                x: -7; y: -7; width: 14; height: 14; radius: 7
                color: "white"
                border.width: 2; border.color: win.accent
            }
        }

        // ---- what it's doing, in words
        Rectangle {
            id: pill
            visible: win.verb !== "" || win.label !== "" || win.keys.length > 0
            readonly property var c: win.center()
            readonly property var r: win.rect ? win.rect : (win.winRect ? [win.winRect[0], win.winRect[1] + win.winRect[3] - 110, win.winRect[2], 40] : [win.width / 2 - 100, win.height - 200, 200, 40])
            readonly property bool below: r[1] + r[3] + 64 < win.height - 70
            x: Math.max(12, Math.min(win.width - width - 12, r[0] + r[2] / 2 - width / 2))
            y: below ? r[1] + r[3] + 16 : r[1] - height - 16
            Behavior on x { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
            Behavior on y { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
            width: row.implicitWidth + 30
            height: 38
            radius: 19
            color: "#e60a0e19"
            border.width: 1
            border.color: Qt.alpha(win.accent, 0.45)
            layer.enabled: true
            layer.effect: MultiEffect {
                shadowEnabled: true; shadowColor: "#000000"; shadowBlur: 0.7; shadowOpacity: 0.6; shadowVerticalOffset: 4
            }
            Row {
                id: row
                anchors.centerIn: parent
                spacing: 10
                Rectangle {
                    width: 8; height: 8; radius: 4; color: win.accent
                    anchors.verticalCenter: parent.verticalCenter
                    SequentialAnimation on opacity {
                        running: win.visible; loops: Animation.Infinite
                        NumberAnimation { from: 1; to: 0.35; duration: 600 }
                        NumberAnimation { from: 0.35; to: 1; duration: 600 }
                    }
                }
                Text {
                    visible: win.verb !== ""
                    text: win.verb.toUpperCase()
                    color: win.accent
                    font.family: "Inter"; font.pixelSize: 12; font.weight: Font.DemiBold; font.letterSpacing: 1.6
                    anchors.verticalCenter: parent.verticalCenter
                }
                Text {
                    visible: win.label !== ""
                    text: win.label.length > 46 ? win.label.slice(0, 45) + "…" : win.label
                    color: "#eef2ff"
                    font.family: "Inter"; font.pixelSize: 14; font.weight: Font.Medium
                    anchors.verticalCenter: parent.verticalCenter
                }
                Repeater {
                    model: win.keys
                    Row {
                        spacing: 6
                        anchors.verticalCenter: parent.verticalCenter
                        Text {
                            visible: index > 0; text: "+"; color: Qt.alpha("#eef2ff", 0.5)
                            font.family: "Inter"; font.pixelSize: 13
                            anchors.verticalCenter: parent.verticalCenter
                        }
                        Rectangle {
                            width: Math.max(26, kc.implicitWidth + 14); height: 24; radius: 6
                            color: Qt.alpha("#ffffff", 0.08)
                            border.width: 1; border.color: Qt.alpha(win.accent, 0.55)
                            Text {
                                id: kc; anchors.centerIn: parent; text: modelData
                                color: "#eef2ff"; font.family: "Inter"; font.pixelSize: 12; font.weight: Font.DemiBold
                            }
                        }
                    }
                }
            }
        }
    }
}
