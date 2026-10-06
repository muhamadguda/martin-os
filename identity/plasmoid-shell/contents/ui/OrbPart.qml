// MARTIN's seat in the shell. The orb itself is untouched (Orb.qml); only its socket speaks
// the theme: a frosted iris ring (Halo), a hairline ring with a red live light (Monolith),
// a paper socket with a coral ring (Solace), a cut-corner amber bay (Vanguard).
import QtQuick
import QtQuick.Window
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore

MouseArea {
    id: seat
    readonly property real side: root.vertical ? parent.width : parent.height
    readonly property real pad: tk.layout === "cockpit" ? 0 : tk.layout === "rail" ? 4 : 0
    implicitWidth: root.vertical ? side : side + (tk.layout === "dock" ? 6 : tk.layout === "cockpit" ? 8 : 0)
    implicitHeight: root.vertical ? side : side
    hoverEnabled: true
    acceptedButtons: Qt.LeftButton | Qt.MiddleButton
    property bool wasExpanded: false
    onPressed: wasExpanded = root.expanded
    onContainsMouseChanged: if (containsMouse && !root.expanded) root.sound("hover")
    onClicked: mouse => {
        if (mouse.button === Qt.MiddleButton) { root.sound("ask"); if (root.link) root.link.listen(); return }
        root.expanded = !wasExpanded
    }

    readonly property color ring: root.mState === "thinking" ? tk.accent2 : root.live ? tk.accent
                                 : root.expanded || containsMouse ? tk.accent : tk.a(tk.ink, tk.dark ? 0.22 : 0.18)
    property real voice: root.live && root.link ? Math.min(1, root.link.level * 2.2) : 0
    Behavior on voice { NumberAnimation { duration: 90 } }
    readonly property real d: side - 2 * pad - (tk.layout === "pill" ? 10 : tk.layout === "dock" ? 8 : 6)

    // ---------- sockets ----------
    Item {
        id: socket
        width: seat.d; height: seat.d
        anchors.centerIn: parent

        // Halo + Solace: a round socket. Halo is glass (inner light from above), Solace paper.
        Rectangle {
            visible: tk.themeId === "halo" || tk.themeId === "solace"
            anchors.fill: parent
            radius: width / 2
            color: tk.themeId === "halo" ? Qt.rgba(0.03, 0.04, 0.09, 0.85) : "#1f1915"
            border.width: 1.5
            border.color: seat.ring
            Behavior on border.color { ColorAnimation { duration: tk.base } }
            Rectangle {   // glass: a soft highlight on the upper rim
                visible: tk.themeId === "halo"
                anchors.fill: parent; anchors.margins: 2
                radius: width / 2
                gradient: Gradient {
                    GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.16) }
                    GradientStop { position: 0.35; color: Qt.rgba(1, 1, 1, 0.0) }
                }
            }
        }
        // the glow halo while he is live (cheap: two rings, opacity only)
        Rectangle {
            visible: tk.themeId !== "monolith" && tk.themeId !== "vanguard"
            anchors.centerIn: parent
            width: parent.width + 8 + seat.voice * 10; height: width; radius: width / 2
            color: "transparent"
            border.width: 2
            border.color: tk.a(seat.ring, 0.35)
            opacity: root.live ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: tk.base } }
        }
        // Monolith: a hairline ring and a red REC light.
        Rectangle {
            visible: tk.themeId === "monolith"
            anchors.fill: parent
            radius: width / 2
            color: "#000000"
            border.width: 1
            border.color: root.expanded || seat.containsMouse ? tk.ink : tk.a(tk.ink, 0.35)
        }
        Rectangle {
            visible: tk.themeId === "monolith"
            width: 6; height: 6; radius: 3
            x: parent.width - 6; y: 0
            color: tk.accent
            opacity: root.live ? 1 : root.online ? 0 : 0.35
            SequentialAnimation on opacity {
                running: root.mState === "listening"
                loops: Animation.Infinite
                NumberAnimation { to: 0.2; duration: 500; easing.type: Easing.InOutSine }
                NumberAnimation { to: 1; duration: 500; easing.type: Easing.InOutSine }
            }
        }
        // Vanguard: a cut-corner bay with brackets.
        Canvas {
            id: bay
            visible: tk.themeId === "vanguard"
            anchors.fill: parent
            anchors.margins: -3
            property color c: seat.ring
            onCChanged: requestPaint()
            onWidthChanged: requestPaint()
            onPaint: {
                const g = getContext("2d"), w = width, h = height, k = 7
                g.reset()
                g.fillStyle = "rgba(10,9,7,0.92)"
                g.beginPath(); g.moveTo(k, 0); g.lineTo(w, 0); g.lineTo(w, h - k); g.lineTo(w - k, h); g.lineTo(0, h); g.lineTo(0, k); g.closePath(); g.fill()
                g.strokeStyle = c; g.lineWidth = 1.5
                g.beginPath(); g.moveTo(0, k + 8); g.lineTo(0, k); g.lineTo(k, 0); g.lineTo(k + 8, 0); g.stroke()
                g.beginPath(); g.moveTo(w, h - k - 8); g.lineTo(w, h - k); g.lineTo(w - k, h); g.lineTo(w - k - 8, h); g.stroke()
                g.globalAlpha = 0.35; g.lineWidth = 1
                g.strokeRect(0.5, 0.5, w - 1, h - 1)
            }
        }

        Orb {
            id: orb
            anchors.centerIn: parent
            width: parent.width * (tk.themeId === "vanguard" ? 1.18 : 1.14)
            height: width
            mode: root.online ? (root.expanded && root.mState === "idle" ? "listening" : root.mState) : "idle"
            level: root.link ? root.link.level : 0
            showHud: tk.themeId === "vanguard" || tk.themeId === "halo"
            sphereScale: tk.themeId === "monolith" ? 0.56 : 0.54
            scale: seat.pressed ? 0.92 : seat.containsMouse || root.expanded ? 1.05 : 1
            Behavior on scale { SpringAnimation { spring: tk.springK; damping: tk.springD; epsilon: 0.002 } }
            opacity: root.link && !root.link.docked && root.link.morphKind === "panel" ? 0 : 1
        }
    }

    PlasmaCore.ToolTipArea {
        anchors.fill: parent
        mainText: root.link ? root.link.name : "MARTIN"
        subText: !root.online ? "Offline" : root.mState === "listening" ? "Listening…"
               : root.mState === "thinking" ? (root.link.activity || "Thinking…")
               : root.mState === "speaking" ? "Speaking" : "Click: apps, search, ask  ·  Middle click: talk"
        location: Plasmoid.location
    }

    // ---- tell MARTIN where his orb is (absolute screen coordinates: winW/winH = screen) ----
    Timer { id: anchorDebounce; interval: 400; onTriggered: seat.reportAnchor() }
    Timer { interval: 5000; running: true; repeat: true; onTriggered: seat.reportAnchor() }
    Connections { target: root.link; function onOnlineChanged() { if (root.link.online) anchorDebounce.restart() } }
    onXChanged: anchorDebounce.restart()
    onYChanged: anchorDebounce.restart()
    Component.onCompleted: anchorDebounce.restart()
    function reportAnchor() {
        if (!root.link || !orb.Window.window) return
        const p = orb.mapToGlobal(0, 0)
        const sc = orb.Window.window.screen
        const sx = sc ? sc.virtualX : 0, sy = sc ? sc.virtualY : 0
        const sw = sc ? sc.width : Screen.width, sh = sc ? sc.height : Screen.height
        const loc = Plasmoid.location
        root.link.reportAnchor({ kind: "panel", x: p.x - sx, y: p.y - sy, w: orb.width, winW: sw, winH: sh,
                                 edge: loc === PlasmaCore.Types.LeftEdge ? "left" : loc === PlasmaCore.Types.TopEdge ? "top" : "bottom",
                                 sphere: orb.sphereScale, hud: orb.showHud })
    }
}
