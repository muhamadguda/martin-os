/*
    MARTIN OS power sequence (the logout / restart / shut down screen).

    The orb sits at the centre with a ring that drains as the auto-action countdown runs;
    the choices are glass discs beneath it. Touch any key or the mouse and the countdown
    stops. Escape (or a click on the backdrop) cancels.

    Contract with ksmserver-logout-greeter (signals, sdtype, maysd, spdMethods, canLogout,
    softwareUpdatePending, screenGeometry) follows Plasma's Breeze Logout.qml (GPL-2.0+).
*/
import QtQuick
import "timer.js" as AutoTrigger

Item {
    id: root
    width: screenGeometry.width
    height: screenGeometry.height

    signal logoutRequested()
    signal haltRequested()
    signal haltUpdateRequested()
    signal suspendRequested(int spdMethod)
    signal rebootRequested()
    signal rebootRequested2(int opt)
    signal rebootUpdateRequested()
    signal cancelRequested()
    signal lockScreenRequested()
    signal cancelSoftwareUpdateRequested()

    readonly property string display: "Inter Variable"
    readonly property string mono: "JetBrainsMono Nerd Font"
    readonly property color ink: "#e6ecff"
    readonly property color dim: "#8f9ab4"
    readonly property color cyan: "#22d3ee"
    readonly property real u: height / 1080

    readonly property bool showAll: sdtype === ShutdownType.ShutdownTypeDefault
    property real timeout: 30
    property real remaining: timeout
    property bool leaving: false

    function doDefault() {
        switch (sdtype) {
        case ShutdownType.ShutdownTypeReboot:
            softwareUpdatePending ? rebootUpdateRequested() : rebootRequested(); break
        case ShutdownType.ShutdownTypeHalt:
            softwareUpdatePending ? haltUpdateRequested() : haltRequested(); break
        default:
            logoutRequested()
        }
    }
    function act(fn) {
        countdown.running = false
        leaving = true
        fn()
    }
    function stopCountdown() { AutoTrigger.cancelAutoTrigger() }

    // What the countdown will do, in plain words.
    readonly property string pending: {
        const s = Math.max(0, Math.ceil(remaining))
        switch (sdtype) {
        case ShutdownType.ShutdownTypeReboot: return (softwareUpdatePending ? "UPDATING & RESTARTING IN " : "RESTARTING IN ") + s + "s"
        case ShutdownType.ShutdownTypeHalt: return (softwareUpdatePending ? "UPDATING & SHUTTING DOWN IN " : "SHUTTING DOWN IN ") + s + "s"
        default: return "LOGGING OUT IN " + s + "s"
        }
    }

    Timer {
        id: countdown
        interval: 100
        repeat: true
        running: true
        onTriggered: {
            root.remaining -= 0.1
            if (root.remaining <= 0) { running = false; root.act(root.doDefault) }
        }
        Component.onCompleted: AutoTrigger.addCancelAutoTriggerCallback(function () { countdown.running = false })
    }

    // Backdrop: deep scrim over the (KWin-blurred) desktop.
    Rectangle {
        anchors.fill: parent
        color: "#05070e"
        opacity: 0
        NumberAnimation on opacity { to: 0.86; duration: 350; easing.type: Easing.OutCubic }
    }
    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        onPositionChanged: root.stopCountdown()
        onClicked: root.cancelRequested()
    }
    Keys.onPressed: event => {
        root.stopCountdown()
        if (event.key === Qt.Key_Escape) { root.cancelRequested(); event.accepted = true }
    }

    Item {
        id: stage
        anchors.fill: parent
        opacity: root.leaving ? 0 : 1
        scale: 0.97
        Component.onCompleted: scale = 1
        Behavior on opacity { NumberAnimation { duration: 220 } }
        Behavior on scale { NumberAnimation { duration: 420; easing.type: Easing.OutQuint } }

        // ---- orb + countdown ring -------------------------------------------------------
        Item {
            id: core
            width: Math.round(root.height * 0.24)
            height: width
            anchors.horizontalCenter: parent.horizontalCenter
            y: root.height * 0.2

            Orb {
                anchors.fill: parent
                mode: root.leaving ? "offline" : countdown.running ? "thinking" : "idle"
                showHud: false
                sphereScale: 0.46
            }
            // 60 ticks; the lit arc is the time left.
            Repeater {
                model: 60
                delegate: Item {
                    anchors.fill: parent
                    rotation: index * 6
                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: -root.height * 0.02
                        width: Math.max(1, 2 * root.u)
                        height: (index % 5 === 0 ? 10 : 5) * root.u
                        radius: width / 2
                        readonly property bool lit: countdown.running && index / 60 < root.remaining / root.timeout
                        color: lit ? "#c084fc" : Qt.rgba(1, 1, 1, 0.10)
                        Behavior on color { ColorAnimation { duration: 300 } }
                    }
                }
            }
        }

        Text {
            id: title
            anchors.horizontalCenter: parent.horizontalCenter
            y: core.y + core.height + root.height * 0.05
            text: "Power"
            font.family: root.display
            font.weight: Font.Light
            font.pixelSize: Math.round(root.height * 0.034)
            color: root.ink
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: title.bottom
            anchors.topMargin: root.height * 0.01
            text: countdown.running ? root.pending : "CHOOSE, OR PRESS ESC TO STAY"
            font.family: root.mono
            font.pixelSize: Math.round(root.height * 0.0115)
            font.letterSpacing: root.height * 0.005
            color: countdown.running ? Qt.alpha("#d8b4fe", 0.85) : Qt.alpha(root.dim, 0.85)
        }

        // ---- choices ----------------------------------------------------------------
        Row {
            id: choices
            anchors.horizontalCenter: parent.horizontalCenter
            y: root.height * 0.62
            spacing: root.height * 0.045

            component Disc: Item {
                id: disc
                property string glyph
                property string label
                property bool primary: false
                signal activated()
                width: root.height * 0.085
                height: width + root.height * 0.04
                activeFocusOnTab: true
                Keys.onReturnPressed: activated()
                Keys.onEnterPressed: activated()
                Keys.onSpacePressed: activated()
                readonly property bool hot: activeFocus || m.containsMouse

                Rectangle {
                    id: ring
                    width: parent.width; height: width; radius: 3
                    color: disc.hot ? Qt.alpha(root.cyan, 0.16) : Qt.rgba(1, 1, 1, 0.05)
                    border.width: 1
                    border.color: disc.hot ? Qt.alpha(root.cyan, 0.8) : disc.primary ? Qt.alpha(root.cyan, 0.35) : Qt.rgba(1, 1, 1, 0.12)
                    scale: m.pressed ? 0.94 : disc.hot ? 1.06 : 1.0
                    Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                    Behavior on color { ColorAnimation { duration: 160 } }
                    Behavior on border.color { ColorAnimation { duration: 160 } }
                    Brackets { anchors.fill: parent; len: 10; th: 1.5; color: disc.hot ? root.cyan : Qt.alpha(root.cyan, 0.4) }
                    Text {
                        anchors.centerIn: parent
                        text: disc.glyph
                        font.family: root.mono
                        font.pixelSize: Math.round(parent.width * 0.36)
                        color: disc.hot ? "#ffffff" : root.ink
                    }
                }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom
                    text: disc.label
                    font.family: root.mono
                    font.pixelSize: Math.round(root.height * 0.0105)
                    font.letterSpacing: root.height * 0.003
                    color: disc.hot ? root.cyan : Qt.alpha(root.dim, 0.9)
                }
                MouseArea {
                    id: m
                    anchors.fill: ring
                    hoverEnabled: true
                    onEntered: root.stopCountdown()
                    onClicked: disc.activated()
                }
            }

            Disc {
                glyph: "\u{F0904}"; label: "SLEEP"
                visible: spdMethods.SuspendState && root.showAll
                onActivated: root.act(() => root.suspendRequested(2))
            }
            Disc {
                glyph: "\u{F0717}"; label: "HIBERNATE"
                visible: spdMethods.HibernateState && root.showAll
                onActivated: root.act(() => root.suspendRequested(4))
            }
            Disc {
                id: rebootDisc
                glyph: "\u{F0709}"; label: softwareUpdatePending ? "UPDATE & RESTART" : "RESTART"
                primary: sdtype === ShutdownType.ShutdownTypeReboot
                visible: maysd && (sdtype === ShutdownType.ShutdownTypeReboot || root.showAll)
                onActivated: root.act(() => softwareUpdatePending ? root.rebootUpdateRequested() : root.rebootRequested())
            }
            Disc {
                glyph: "\u{F0709}"; label: "RESTART ONLY"
                visible: maysd && softwareUpdatePending && (sdtype === ShutdownType.ShutdownTypeReboot || root.showAll)
                onActivated: root.act(() => root.rebootRequested())
            }
            Disc {
                id: haltDisc
                glyph: "\u{F0425}"; label: softwareUpdatePending ? "UPDATE & SHUT DOWN" : "SHUT DOWN"
                primary: sdtype === ShutdownType.ShutdownTypeHalt || root.showAll
                visible: maysd && (sdtype === ShutdownType.ShutdownTypeHalt || root.showAll)
                onActivated: root.act(() => softwareUpdatePending ? root.haltUpdateRequested() : root.haltRequested())
            }
            Disc {
                glyph: "\u{F0425}"; label: "SHUT DOWN ONLY"
                visible: maysd && softwareUpdatePending && (sdtype === ShutdownType.ShutdownTypeHalt || root.showAll)
                onActivated: root.act(() => root.haltRequested())
            }
            Disc {
                id: logoutDisc
                glyph: "\u{F0343}"; label: "LOG OUT"
                primary: sdtype === ShutdownType.ShutdownTypeNone
                visible: canLogout && (sdtype === ShutdownType.ShutdownTypeNone || root.showAll)
                onActivated: root.act(() => root.logoutRequested())
            }
            Disc {
                glyph: "\u{F0156}"; label: "STAY"
                onActivated: root.cancelRequested()
            }
        }
    }

    // Arrow keys move between discs; focus starts on the action the countdown would take.
    Component.onCompleted: {
        const first = sdtype === ShutdownType.ShutdownTypeReboot ? rebootDisc
                    : sdtype === ShutdownType.ShutdownTypeNone ? logoutDisc : haltDisc
        if (first.visible) first.forceActiveFocus()
        else root.forceActiveFocus()
    }
    Keys.onLeftPressed: { root.stopCountdown(); nextItemInFocusChain(false).forceActiveFocus() }
    Keys.onRightPressed: { root.stopCountdown(); nextItemInFocusChain(true).forceActiveFocus() }
}
