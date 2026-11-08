/*
    Plasma MartinLock's orb, clock, chamfered prompt and quiet status, without Plasma.
    Authentication belongs to Lock.qml. Each output owns its own transient input.
    The space backdrop is static; only the small orb animates. Artwork is local-only.
*/
import QtQuick
import QtQuick.Shapes
import Quickshell.Services.Mpris
import Quickshell.Services.UPower
import ".."
import "../services"

Item {
    id: ui
    required property Lock controller
    readonly property real unit: Math.min(height, width * 1.25)
    readonly property color ink: Theme.dark ? Theme.ink : "#e6ecff"
    readonly property color dim: Theme.dark ? Theme.dim : "#a6afc3"
    readonly property color tint: controller.failed ? Theme.neg : controller.busy ? Theme.accent2 : Theme.accent
    property real keyLevel: 0
    property real shakeOffset: 0
    property date now: new Date()
    readonly property real lockedFor: (now.getTime() - controller.lockedAt) / 1000
    readonly property var upcoming: Brain.link.upcoming
    readonly property real upcomingIn: upcoming ? upcoming.at - now.getTime() / 1000 : -1
    readonly property var player: Mpris.players.values.find(p => p.playbackState === MprisPlaybackState.Playing)
                                 || Mpris.players.values[0] || null
    readonly property var battery: UPower.displayDevice
    readonly property bool hasBattery: battery && battery.ready && battery.isLaptopBattery
    readonly property int batteryPct: hasBattery ? Math.round(battery.percentage * 100) : 0
    readonly property bool charging: hasBattery && (battery.state === UPowerDeviceState.Charging || battery.state === UPowerDeviceState.FullyCharged)
    readonly property string welcome: {
        const lines = Brain.link.lockLines || {}
        return (lockedFor >= 7200 ? lines.long : lines.short)
            || ("Welcome back" + (Brain.link.userName ? ", " + Brain.link.userName : "") + ".")
    }
    function span(seconds) {
        const minutes = Math.floor(Math.max(0, seconds) / 60)
        if (!minutes) return "JUST NOW"
        if (minutes < 60) return minutes + " MIN"
        return Math.floor(minutes / 60) + " H" + (minutes % 60 ? " " + String(minutes % 60).padStart(2, "0") : "")
    }
    function wake() { controller.wake(); field.forceActiveFocus() }
    Timer { interval: 1000; repeat: true; running: ui.visible; onTriggered: ui.now = new Date() }
    Connections {
        target: ui.controller
        function onClearInputs() { field.clear() }
        function onRejected() { shake.restart() }
        function onAwakeChanged() { if (ui.controller.awake) field.forceActiveFocus() }
    }
    Component.onCompleted: field.forceActiveFocus()

    Rectangle { anchors.fill: parent; color: "#05070e" }
    Space {
        anchors.fill: parent
        visible: wallpaper.status !== Image.Ready
        animated: false
        tint: Theme.accent; tint2: Theme.accent2
        dim: 0.25
    }
    Image {
        id: wallpaper
        anchors.fill: parent
        source: Theme.dir && Theme.t.wallpaper ? "file://" + Theme.dir + "/wallpaper/" + Theme.t.wallpaper : ""
        fillMode: Image.PreserveAspectCrop
        sourceSize.width: 1920
        asynchronous: true
        scale: ui.controller.opening ? 1.06 : ui.controller.awake ? 1.03 : 1.025
        Behavior on scale { NumberAnimation { duration: ui.controller.opening ? 320 : 900; easing.type: Easing.OutCubic } }
    }
    Rectangle {
        anchors.fill: parent; color: "black"
        opacity: ui.controller.awake ? 0.48 : 0.30
        Behavior on opacity { NumberAnimation { duration: 450 } }
    }
    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        property bool seenMove: false
        cursorShape: ui.controller.awake ? Qt.ArrowCursor : Qt.BlankCursor
        onPressed: ui.wake()
        onPositionChanged: { if (seenMove) ui.wake(); seenMove = true }
    }
    Item {
        anchors.fill: parent
        opacity: ui.controller.opening ? 0 : 1
        Behavior on opacity { NumberAnimation { duration: 300; easing.type: Easing.InQuad } }
        Column {
            anchors.horizontalCenter: parent.horizontalCenter
            y: ui.height * (ui.controller.awake ? 0.085 : 0.13)
            scale: ui.controller.awake ? 0.82 : 1
            transformOrigin: Item.Top
            spacing: ui.unit * 0.004
            Behavior on y { NumberAnimation { duration: 700; easing.type: Easing.OutQuint } }
            Behavior on scale { NumberAnimation { duration: 700; easing.type: Easing.OutQuint } }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Qt.formatTime(ui.now, Qt.locale().timeFormat(Locale.ShortFormat).replace(/:ss|\.ss/, ""))
                font.family: Theme.display; font.weight: Font.ExtraLight
                font.pixelSize: ui.unit * 0.15; font.letterSpacing: -ui.unit * 0.004
                color: ui.ink
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Qt.formatDate(ui.now, "dddd  ·  d MMMM").toUpperCase()
                font.family: Theme.mono; font.pixelSize: Math.max(10, ui.unit * 0.0145)
                font.letterSpacing: ui.unit * 0.006; color: Theme.a(Theme.accent, 0.85)
            }
        }
        Item {
            id: orbBox
            width: ui.unit * 0.30; height: width
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.horizontalCenterOffset: ui.shakeOffset
            y: ui.height * 0.5 - height * 0.5 - (ui.controller.awake ? ui.unit * 0.035 : 0)
            Behavior on y { NumberAnimation { duration: 700; easing.type: Easing.OutQuint } }
            Orb {
                anchors.fill: parent
                mode: ui.controller.failed ? "error" : ui.controller.busy ? "thinking"
                    : ui.controller.opening ? "speaking" : ui.controller.awake ? "listening" : "idle"
                level: ui.keyLevel
                cG: ui.tint
                cC: Qt.lighter(ui.tint, 1.4)
                cB: Qt.darker(ui.tint, 2.4)
                showHud: true; sphereScale: 0.46
                scale: ui.controller.opening ? 1.35 : 1
                Behavior on scale { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
            }
        }
        Column {
            anchors.horizontalCenter: parent.horizontalCenter
            y: orbBox.y + orbBox.height * 0.92
            width: Math.min(ui.width - 40, ui.unit * 0.85)
            spacing: ui.unit * 0.018
            opacity: ui.controller.awake ? 0 : 1
            Behavior on opacity { NumberAnimation { duration: 380 } }
            Text {
                width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                text: "LOCKED " + ui.span(ui.lockedFor) + "  ·  "
                    + (Brain.online ? Brain.name.toUpperCase() + " IS STANDING BY" : "MARTIN IS RESTING")
                font.family: Theme.mono; font.pixelSize: Math.max(10, ui.unit * 0.011)
                font.letterSpacing: ui.unit * 0.003; color: ui.dim
            }
            Text {
                width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                visible: ui.upcomingIn > 0 && ui.upcomingIn < 21600
                text: ui.upcoming ? ui.upcoming.text + "  ·  " + (ui.upcomingIn < 60 ? "IN <1 MIN" : "IN " + ui.span(ui.upcomingIn)) : ""
                textFormat: Text.PlainText
                font.family: Theme.ui; font.pixelSize: Math.max(12, ui.unit * 0.015); color: Theme.neu
            }
        }
        Column {
            anchors.horizontalCenter: parent.horizontalCenter
            y: orbBox.y + orbBox.height * 0.92 + (ui.controller.awake ? 0 : ui.unit * 0.03)
            width: Math.min(ui.width - 40, ui.unit * 0.65)
            spacing: ui.unit * 0.018
            opacity: ui.controller.awake ? 1 : 0
            // Keep input alive while away so the waking character is not lost.
            Behavior on opacity { NumberAnimation { duration: 380 } }
            Behavior on y { NumberAnimation { duration: 600; easing.type: Easing.OutQuint } }
            Text {
                width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                text: ui.welcome; textFormat: Text.PlainText
                font.family: Theme.display; font.pixelSize: Math.max(16, ui.unit * 0.024); color: ui.ink
            }
            Item {
                id: capsule
                width: Math.min(parent.width, Math.max(260, ui.unit * 0.34))
                height: Math.max(40, ui.unit * 0.052)
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.horizontalCenterOffset: ui.shakeOffset
                Shape {
                    id: glass
                    anchors.fill: parent
                    preferredRendererType: Shape.CurveRenderer
                    readonly property real cut: height * 0.28
                    ShapePath {
                        strokeWidth: 1; strokeColor: Theme.a(ui.tint, 0.75)
                        fillColor: Qt.rgba(0.05, 0.07, 0.13, 0.8)
                        startX: glass.cut; startY: 0
                        PathLine { x: glass.width; y: 0 }
                        PathLine { x: glass.width; y: glass.height - glass.cut }
                        PathLine { x: glass.width - glass.cut; y: glass.height }
                        PathLine { x: 0; y: glass.height }
                        PathLine { x: 0; y: glass.cut }
                        PathLine { x: glass.cut; y: 0 }
                    }
                }
                Rectangle {
                    anchors.top: parent.bottom; anchors.horizontalCenter: parent.horizontalCenter
                    width: parent.width * (field.activeFocus ? 0.55 : 0); height: 1; color: ui.tint
                    Behavior on width { NumberAnimation { duration: 500 } }
                }
                TextInput {
                    id: field
                    anchors.fill: parent; anchors.leftMargin: 24; anchors.rightMargin: 48
                    focus: true
                    echoMode: TextInput.Password
                    passwordMaskDelay: 0
                    color: "transparent"; selectionColor: "transparent"; selectedTextColor: "transparent"
                    cursorVisible: false; cursorDelegate: Item {}
                    font.pixelSize: 1
                    maximumLength: 4096
                    readOnly: ui.controller.busy || ui.controller.failed || ui.controller.opening
                    inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase | Qt.ImhHiddenText
                    onActiveFocusChanged: if (!activeFocus) clear()
                    onTextEdited: { ui.keyLevel = 0.75; keyDecay.restart(); ui.controller.wake() }
                    onAccepted: ui.controller.respond(field)
                    Keys.onPressed: event => {
                        if (event.key === Qt.Key_Escape) {
                            field.clear()
                            ui.controller.sleep()
                            event.accepted = true
                        } else if (event.matches(StandardKey.Copy) || event.matches(StandardKey.Cut)) {
                            event.accepted = true
                        } else {
                            ui.controller.wake()
                            event.accepted = false
                        }
                    }
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter; x: 24
                    visible: !field.length
                    text: ui.controller.busy ? "VERIFYING //" : "PASSPHRASE //"
                    font.family: Theme.mono; font.pixelSize: 11; font.letterSpacing: 2; color: ui.dim
                }
                Row {
                    anchors.verticalCenter: parent.verticalCenter; x: 24
                    spacing: 6
                    Repeater {
                        model: Math.min(field.length, Math.floor((capsule.width - 80) / 12))
                        Rectangle {
                            width: 6; height: 6; rotation: 45; color: Qt.lighter(ui.tint, 1.4)
                            NumberAnimation on scale { from: 0.2; to: 1; duration: 180; easing.type: Easing.OutBack }
                        }
                    }
                }
                Text {
                    anchors.right: parent.right; anchors.rightMargin: 15; anchors.verticalCenter: parent.verticalCenter
                    text: "›"; font.family: Theme.ui; font.pixelSize: 28; color: ui.ink
                    MouseArea { anchors.fill: parent; anchors.margins: -8; onClicked: { ui.wake(); ui.controller.respond(field) } }
                }
            }
            Text {
                width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                text: ui.controller.message || (ui.controller.waiting ? "ENTER TO UNLOCK  ·  ESC TO CLEAR" : "")
                textFormat: Text.PlainText
                font.family: Theme.mono; font.pixelSize: Math.max(10, ui.unit * 0.011)
                font.letterSpacing: 1; color: ui.controller.message ? Theme.neg : ui.dim
            }
        }
        Row {
            anchors.left: parent.left; anchors.bottom: parent.bottom; anchors.margins: ui.unit * 0.035
            spacing: 12
            visible: ui.player !== null && ui.player.trackTitle !== ""
            opacity: ui.controller.awake ? 1 : 0.6
            Behavior on opacity { NumberAnimation { duration: 400 } }
            Image {
                width: ui.unit * 0.05; height: width
                anchors.verticalCenter: parent.verticalCenter
                // MPRIS artwork may be a remote URL. The lock never fetches it.
                source: ui.player && String(ui.player.trackArtUrl).startsWith("file://") ? ui.player.trackArtUrl : ""
                fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize: Qt.size(128, 128)
            }
            Column {
                width: Math.min(ui.width * 0.25, ui.unit * 0.26)
                anchors.verticalCenter: parent.verticalCenter
                Text {
                    width: parent.width; elide: Text.ElideRight; text: ui.player ? ui.player.trackTitle : ""
                    textFormat: Text.PlainText
                    font.family: Theme.ui; font.pixelSize: Math.max(11, ui.unit * 0.0135); color: ui.ink
                }
                Text {
                    width: parent.width; elide: Text.ElideRight; text: ui.player ? ui.player.trackArtist || ui.player.identity : ""
                    textFormat: Text.PlainText
                    font.family: Theme.ui; font.pixelSize: Math.max(10, ui.unit * 0.011); color: ui.dim
                }
            }
            Row {
                spacing: 12; anchors.verticalCenter: parent.verticalCenter
                MediaButton { text: "⏮"; enabled: ui.player && ui.player.canGoPrevious; onActivated: ui.player.previous() }
                MediaButton {
                    text: ui.player && ui.player.playbackState === MprisPlaybackState.Playing ? "⏸" : "▶"
                    enabled: ui.player && ui.player.canTogglePlaying; onActivated: ui.player.togglePlaying()
                }
                MediaButton { text: "⏭"; enabled: ui.player && ui.player.canGoNext; onActivated: ui.player.next() }
            }
        }
        Text {
            anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: ui.unit * 0.035
            visible: ui.hasBattery
            text: (ui.charging ? "⚡ " : "") + ui.batteryPct + "%"
            font.family: Theme.mono; font.pixelSize: Math.max(11, ui.unit * 0.0115)
            color: ui.batteryPct <= 15 && !ui.charging ? Theme.neg : ui.dim
        }
    }
    component MediaButton: Text {
        signal activated()
        font.family: Theme.glyphs; font.pixelSize: 20
        color: Theme.accent; opacity: enabled ? 1 : 0.35
        MouseArea { anchors.fill: parent; anchors.margins: -5; onClicked: parent.activated() }
    }
    NumberAnimation { id: keyDecay; target: ui; property: "keyLevel"; to: 0; duration: 380; easing.type: Easing.OutCubic }
    SequentialAnimation {
        id: shake
        NumberAnimation { target: ui; property: "shakeOffset"; to: -18; duration: 45 }
        NumberAnimation { target: ui; property: "shakeOffset"; to: 14; duration: 70 }
        NumberAnimation { target: ui; property: "shakeOffset"; to: -8; duration: 60 }
        NumberAnimation { target: ui; property: "shakeOffset"; to: 4; duration: 50 }
        NumberAnimation { target: ui; property: "shakeOffset"; to: 0; duration: 40 }
    }
}
