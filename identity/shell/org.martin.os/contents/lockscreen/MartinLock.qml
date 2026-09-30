/*
    MARTIN OS lock screen UI.

    The orb is the lock: it breathes while you're away, wakes (cyan) when you touch a key,
    pulses with every keystroke, thinks (violet) while PAM checks the password, flashes
    red and shakes on a wrong one, and blooms open when it's right.

    Authentication wiring mirrors Plasma's LockScreenUi.qml (GPL-2.0-or-later): respond(),
    startAuthenticating(), grace lock, password-less unlock, PasswordSync across screens.
    Performance: the backdrop is a pre-rendered image; only the small orb is a live shader;
    every animation is opacity/scale/translate.
*/
import QtQml
import QtQuick
import QtQuick.Shapes
import org.kde.plasma.private.mpris as Mpris
import org.kde.kscreenlocker as ScreenLocker
import org.kde.plasma.private.sessions
import org.kde.plasma.private.keyboardindicator as KeyboardIndicator
import org.kde.plasma.workspace.components as PW
import org.kde.plasma.private.battery

Item {
    id: ui

    readonly property string display: "Inter Variable"
    readonly property string mono: "JetBrainsMono Nerd Font"
    readonly property color ink: "#e6ecff"
    readonly property color dim: "#8f9ab4"
    readonly property color cyan: "#22d3ee"
    readonly property color red: "#fb7185"

    property bool awake: false          // prompt shown (the user is here)
    property bool busy: false           // PAM is checking
    property bool failed: false         // brief red flash after a wrong password
    property bool opening: false        // success: bloom and quit
    property bool noPassword: false     // unlocked without a prompt: needs one click
    property real keyLevel: 0           // orb pulse per keystroke

    function say(msg) {
        if (!msg) return
        if (!root.notification) root.notification = msg
        else if (root.notification.includes(msg)) root.notificationRepeated()
        else root.notification += "\n" + msg
    }
    function wake() {
        if (!awake) {
            awake = true
            Window.window.requestActivate()
            authenticator.startAuthenticating()
        }
        idleTimer.restart()
    }
    function sleep() {
        if (field.text.length || busy || noPassword) return
        awake = false
    }
    function submit() {
        if (!awake || busy || authenticator.graceLocked) return
        busy = true
        authenticator.respond(field.text)
    }

    Connections {
        target: authenticator
        function onFailed(kind) {
            if (kind != 0) return               // non-interactive (fingerprint, smartcard)
            ui.busy = false
            ui.say("Access denied")
            ui.failed = true
            failFlash.restart()
            graceLockTimer.restart()
            messageTimer.restart()
            shake.restart()
            field.forceActiveFocus()
        }
        function onSucceeded() {
            ui.busy = false
            if (authenticator.hadPrompt) {
                ui.opening = true
                quitSafety.start()
            } else {
                ui.noPassword = true
                ui.awake = true
                unlockButton.forceActiveFocus()
            }
        }
        function onInfoMessageChanged() { ui.say(authenticator.infoMessage) }
        function onErrorMessageChanged() { ui.say(authenticator.errorMessage) }
        function onPromptChanged(msg) { ui.say(authenticator.prompt) }
        function onPromptForSecretChanged(msg) { field.forceActiveFocus() }
    }

    SessionManagement { id: sessions }
    Connections {
        target: sessions
        function onAboutToSuspend() { root.clearPassword() }
    }
    KeyboardIndicator.KeyState { id: capsLock; key: Qt.Key_CapsLock }
    BatteryControlModel { id: battery }
    MartinLink { id: link }               // lock lines + next reminder from the daemon
    Mpris.Mpris2Model { id: mpris }
    readonly property var player: mpris.currentPlayer
    readonly property double lockedAt: Date.now()
    property double now: Date.now()
    Timer { interval: 1000; running: true; repeat: true; onTriggered: ui.now = Date.now() }
    readonly property real lockedFor: (now - lockedAt) / 1000
    function span(s) {
        s = Math.max(0, Math.round(s))
        if (s < 60) return "JUST NOW"
        var m = Math.floor(s / 60); if (m < 60) return m + " MIN"
        var h = Math.floor(m / 60); m = m % 60
        return h + " H" + (m ? " " + (m < 10 ? "0" : "") + m : "")
    }
    // The prompt's first words: fresh each lock (phrases.py via the daemon).
    readonly property string welcome: {
        var L = link.lockLines || {}
        var line = lockedFor >= 7200 ? L.long : L.short
        return line || ("Welcome back, " + kscreenlocker_userName)
    }
    readonly property var upcoming: link.upcoming
    readonly property bool martinActive: link.online && ["listening", "thinking", "speaking"].indexOf(link.state) >= 0
    readonly property bool voiceUnlock: !!(link.voiceUnlock && link.voiceUnlock.available)
    readonly property real upcomingIn: upcoming ? upcoming.at - now / 1000 : -1

    Timer { id: idleTimer; interval: 12000; onTriggered: ui.sleep() }
    Timer { id: messageTimer; interval: 3500; onTriggered: root.notification = "" }
    Timer { id: failFlash; interval: 1300; onTriggered: ui.failed = false }
    Timer {
        id: graceLockTimer
        interval: 1500
        onTriggered: { root.clearPassword(); authenticator.startAuthenticating() }
    }
    // The bloom takes 320 ms; never let an animation hiccup keep you locked in.
    Timer { id: quitSafety; interval: 360; onTriggered: Qt.quit() }

    // ---- backdrop -------------------------------------------------------------------
    Rectangle { anchors.fill: parent; color: "#05070e" }
    Image {
        id: backdrop
        anchors.fill: parent
        source: "backdrop.png"
        fillMode: Image.PreserveAspectCrop
        asynchronous: false
        cache: false
        smooth: true
        scale: ui.opening ? 1.06 : (ui.awake ? 1.03 : 1.025)   // ≥ 1.025: the 10 px parallax never shows an edge
        transform: Translate { x: -ui.px * 14; y: -ui.py * 10 }
        Behavior on scale { NumberAnimation { duration: ui.opening ? 320 : 900; easing.type: Easing.OutCubic } }
    }
    // Darken a little when the prompt is up, so text stays crisp.
    Rectangle {
        anchors.fill: parent
        color: "#000000"
        opacity: ui.awake ? 0.28 : 0.0
        Behavior on opacity { NumberAnimation { duration: 450; easing.type: Easing.OutCubic } }
    }

    // pointer, -1..1 from the centre (drives a gentle parallax)
    property real px: pointer.containsMouse ? (pointer.mouseX - width / 2) / (width / 2) : 0
    property real py: pointer.containsMouse ? (pointer.mouseY - height / 2) / (height / 2) : 0
    Behavior on px { NumberAnimation { duration: 600; easing.type: Easing.OutCubic } }
    Behavior on py { NumberAnimation { duration: 600; easing.type: Easing.OutCubic } }
    MouseArea {
        id: pointer
        anchors.fill: parent
        hoverEnabled: true
        property bool seenMove: false
        cursorShape: ui.awake ? Qt.ArrowCursor : Qt.BlankCursor
        onPressed: ui.wake()
        onPositionChanged: {
            if (seenMove) ui.wake()      // the first event fires on lock: ignore it
            seenMove = true
        }
    }

    // ---- everything that fades out on unlock ------------------------------------------
    Item {
        id: stage
        anchors.fill: parent
        opacity: ui.opening ? 0 : 1
        Behavior on opacity { NumberAnimation { duration: 300; easing.type: Easing.InQuad } }

        // Clock: huge and thin while away; rises and shrinks a touch when you're back.
        Column {
            id: clock
            anchors.horizontalCenter: parent.horizontalCenter
            y: ui.height * (ui.awake ? 0.085 : 0.13)
            scale: ui.awake ? 0.82 : 1.0
            transformOrigin: Item.Top
            spacing: ui.height * 0.004
            Behavior on y { NumberAnimation { duration: 700; easing.type: Easing.OutQuint } }
            Behavior on scale { NumberAnimation { duration: 700; easing.type: Easing.OutQuint } }

            property date now: new Date()
            Timer { interval: 1000; running: true; repeat: true; triggeredOnStart: true; onTriggered: clock.now = new Date() }

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Qt.formatTime(clock.now, Qt.locale().timeFormat(Locale.ShortFormat).replace(/:ss|\.ss/, ""))
                font.family: ui.display
                font.weight: Font.ExtraLight
                font.pixelSize: Math.round(ui.height * 0.15)
                font.letterSpacing: -ui.height * 0.004
                color: ui.ink
                renderType: Text.QtRendering
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Qt.formatDate(clock.now, "dddd  ·  d MMMM").toUpperCase()
                font.family: ui.mono
                font.pixelSize: Math.round(ui.height * 0.0145)
                font.letterSpacing: ui.height * 0.006
                color: Qt.alpha(ui.cyan, 0.75)
            }
        }

        // The orb. States map straight onto MARTIN's own moods.
        Item {
            id: orbBox
            width: Math.round(ui.height * 0.30)
            height: width
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.horizontalCenterOffset: ui.px * 8
            y: ui.height * 0.5 - height * 0.5 + (ui.awake ? -ui.height * 0.035 : 0) + ui.py * 6
            Behavior on y { NumberAnimation { duration: 700; easing.type: Easing.OutQuint } }

            Orb {
                id: orb
                anchors.fill: parent
                mode: ui.failed ? "error" : ui.busy ? "thinking" : ui.opening ? "speaking"
                      : ui.martinActive ? link.state : ui.awake ? "listening" : "idle"
                level: ui.martinActive ? link.level : ui.keyLevel
                showHud: true
                sphereScale: 0.46
                scale: ui.opening ? 1.35 : 1.0
                Behavior on scale { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
            }
            // Wrong password: a quick, damped horizontal shake of the orb and the field.
            SequentialAnimation {
                id: shake
                NumberAnimation { targets: [orbBox, capsule]; property: "anchors.horizontalCenterOffset"; to: -18; duration: 45; easing.type: Easing.OutQuad }
                NumberAnimation { targets: [orbBox, capsule]; property: "anchors.horizontalCenterOffset"; to: 14; duration: 70; easing.type: Easing.InOutQuad }
                NumberAnimation { targets: [orbBox, capsule]; property: "anchors.horizontalCenterOffset"; to: -8; duration: 60; easing.type: Easing.InOutQuad }
                NumberAnimation { targets: [orbBox, capsule]; property: "anchors.horizontalCenterOffset"; to: 4; duration: 50; easing.type: Easing.InOutQuad }
                NumberAnimation { targets: [orbBox, capsule]; property: "anchors.horizontalCenterOffset"; to: 0; duration: 40; easing.type: Easing.OutQuad }
            }
        }
        // Keystroke pulse decays like a VU meter.
        NumberAnimation { id: keyDecay; target: ui; property: "keyLevel"; to: 0; duration: 380; easing.type: Easing.OutCubic }

        // Away: a quiet status line under the orb.
        Column {
            anchors.horizontalCenter: parent.horizontalCenter
            y: orbBox.y + orbBox.height * 0.92
            spacing: ui.height * 0.012
            opacity: ui.awake ? 0 : 1
            Behavior on opacity { NumberAnimation { duration: 400 } }
            // What MARTIN says here (a challenge, "not quite", "welcome back"), or the status.
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: ui.martinActive
                text: link.state === "listening" ? "LISTENING" : link.state === "thinking" ? "CHECKING" : link.reply
                font.family: link.state === "speaking" ? ui.display : ui.mono
                font.pixelSize: Math.round(ui.height * (link.state === "speaking" ? 0.02 : 0.011))
                font.letterSpacing: link.state === "speaking" ? 0 : ui.height * 0.005
                color: link.state === "speaking" ? ui.ink : Qt.alpha(ui.cyan, 0.85)
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: !ui.martinActive
                text: "LOCKED " + ui.span(ui.lockedFor) + "  ·  " + (link.online ? link.name.toUpperCase() + " IS STANDING BY" : "MARTIN IS RESTING")
                font.family: ui.mono
                font.pixelSize: Math.round(ui.height * 0.011)
                font.letterSpacing: ui.height * 0.005
                color: Qt.alpha(ui.dim, 0.7)
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: ui.voiceUnlock && !ui.martinActive
                text: "SAY \u201C" + link.name.toUpperCase() + "\u201D TO UNLOCK BY VOICE"
                font.family: ui.mono
                font.pixelSize: Math.round(ui.height * 0.0105)
                font.letterSpacing: ui.height * 0.005
                color: Qt.alpha(ui.cyan, 0.6)
            }
            // the next reminder / timer, counting down
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: ui.upcomingIn > 0 && ui.upcomingIn < 6 * 3600
                spacing: ui.height * 0.01
                Rectangle { width: ui.height * 0.007; height: width; rotation: 45; color: "#fbbf24"; anchors.verticalCenter: parent.verticalCenter }
                Text {
                    text: ui.upcoming ? ui.upcoming.text : ""
                    font.family: ui.display; font.pixelSize: Math.round(ui.height * 0.015)
                    color: ui.ink
                }
                Text {
                    anchors.baseline: parent.children[1].baseline
                    text: "IN " + ui.span(ui.upcomingIn)
                    font.family: ui.mono; font.pixelSize: Math.round(ui.height * 0.011); font.letterSpacing: ui.height * 0.003
                    color: "#fbbf24"
                }
            }
        }

        // ---- the prompt ------------------------------------------------------------
        Column {
            id: prompt
            anchors.horizontalCenter: parent.horizontalCenter
            y: orbBox.y + orbBox.height * 0.92 + ui.height * (ui.awake ? 0.0 : 0.03)
            spacing: ui.height * 0.018
            opacity: ui.awake ? 1 : 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 380; easing.type: Easing.OutCubic } }
            Behavior on y { NumberAnimation { duration: 600; easing.type: Easing.OutQuint } }

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: ui.welcome
                font.family: ui.display
                font.pixelSize: Math.round(ui.height * 0.024)
                font.weight: Font.Normal
                color: ui.ink
            }

            // Glass capsule. The real TextInput is invisible; typed characters appear as
            // glowing points that pop in, so nothing about the password leaks visually.
            Item {
                id: capsule
                visible: !ui.noPassword
                width: Math.round(ui.height * 0.34)
                height: Math.round(ui.height * 0.052)
                anchors.horizontalCenter: parent.horizontalCenter

                Brackets {
                    anchors.fill: parent
                    z: 1
                    len: 12; th: 2
                    color: ui.failed ? ui.red : ui.cyan
                    opacity: field.activeFocus ? 1 : 0.55
                }
                Shape {     // glass with the MARTIN chamfer (top-left, bottom-right)
                    id: glass
                    anchors.fill: parent
                    preferredRendererType: Shape.CurveRenderer
                    readonly property real c: height * 0.28
                    property color edge: ui.failed ? Qt.alpha(ui.red, 0.8)
                                         : field.activeFocus ? Qt.alpha(ui.cyan, 0.65) : Qt.rgba(1, 1, 1, 0.12)
                    Behavior on edge { ColorAnimation { duration: 250 } }
                    ShapePath {
                        strokeWidth: 1; strokeColor: glass.edge
                        fillColor: Qt.rgba(0.05, 0.07, 0.13, 0.72)
                        startX: glass.c; startY: 0
                        PathLine { x: glass.width; y: 0 }
                        PathLine { x: glass.width; y: glass.height - glass.c }
                        PathLine { x: glass.width - glass.c; y: glass.height }
                        PathLine { x: 0; y: glass.height }
                        PathLine { x: 0; y: glass.c }
                        PathLine { x: glass.c; y: 0 }
                    }
                }
                // Focus glow under the capsule.
                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.top: parent.bottom
                    anchors.topMargin: -1
                    width: parent.width * (field.activeFocus ? 0.55 : 0.0)
                    height: 1
                    color: ui.failed ? ui.red : ui.cyan
                    opacity: 0.9
                    Behavior on width { NumberAnimation { duration: 500; easing.type: Easing.OutQuint } }
                }

                TextInput {
                    id: field
                    anchors.fill: parent
                    anchors.leftMargin: parent.height * 0.6
                    anchors.rightMargin: parent.height * 1.1
                    verticalAlignment: TextInput.AlignVCenter
                    echoMode: TextInput.Password
                    color: "transparent"
                    selectionColor: "transparent"
                    selectedTextColor: "transparent"
                    cursorVisible: false
                    cursorDelegate: Item {}
                    focus: true
                    enabled: !authenticator.graceLocked && !ui.busy
                    font.pixelSize: 1
                    text: PasswordSync.password
                    persistentSelection: false
                    inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase

                    onTextChanged: {
                        if (text.length) {
                            ui.wake()
                            ui.keyLevel = 0.75
                            keyDecay.restart()
                        }
                    }
                    onAccepted: ui.submit()
                    Keys.onPressed: event => {
                        if (event.key === Qt.Key_Escape) {
                            root.clearPassword()
                            ui.awake = false
                            event.accepted = true
                            return
                        }
                        ui.wake()
                        event.accepted = false
                    }
                    Connections {
                        target: root
                        function onClearPassword() {
                            field.forceActiveFocus()
                            field.text = ""
                            field.text = Qt.binding(() => PasswordSync.password)
                        }
                    }
                }
                Binding { target: PasswordSync; property: "password"; value: field.text }

                // Placeholder / dots.
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.leftMargin: parent.height * 0.6
                    visible: field.text.length === 0
                    text: ui.busy ? "VERIFYING //" : "PASSPHRASE //"
                    font.family: ui.mono
                    font.pixelSize: Math.round(parent.height * 0.26)
                    font.letterSpacing: parent.height * 0.08
                    color: Qt.alpha(ui.dim, 0.75)
                }
                Row {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.leftMargin: parent.height * 0.6
                    spacing: parent.height * 0.16
                    Repeater {
                        model: Math.min(field.text.length, 22)
                        delegate: Rectangle {
                            width: capsule.height * 0.14
                            height: width
                            rotation: 45
                            color: ui.busy ? "#d8b4fe" : ui.failed ? ui.red : "#a5f3fc"
                            scale: 0
                            Component.onCompleted: pop.start()
                            NumberAnimation on scale { id: pop; running: false; from: 0.2; to: 1; duration: 180; easing.type: Easing.OutBack }
                        }
                    }
                }

                // Submit: a circle with a chevron drawn from two bars (no icon theme needed).
                Item {
                    id: go
                    width: parent.height * 0.74
                    height: width
                    anchors.right: parent.right
                    anchors.rightMargin: (parent.height - height) / 2
                    anchors.verticalCenter: parent.verticalCenter
                    Rectangle {
                        anchors.fill: parent
                        radius: 2
                        color: goMouse.containsMouse || field.text.length ? Qt.alpha(ui.cyan, 0.22) : Qt.rgba(1, 1, 1, 0.06)
                        Behavior on color { ColorAnimation { duration: 200 } }
                    }
                    Text { anchors.centerIn: parent; anchors.horizontalCenterOffset: 1; text: "\u{F0142}"; font.family: ui.mono; font.pixelSize: Math.round(parent.height * 0.6); color: ui.ink }
                    MouseArea { id: goMouse; anchors.fill: parent; hoverEnabled: true; onClicked: ui.submit() }
                }
            }

            // Password-less unlock (e.g. fingerprint already accepted).
            Rectangle {
                id: unlockButton
                visible: ui.noPassword
                width: Math.round(ui.height * 0.2)
                height: Math.round(ui.height * 0.05)
                radius: 2
                anchors.horizontalCenter: parent.horizontalCenter
                color: activeFocus || unlockMouse.containsMouse ? Qt.alpha(ui.cyan, 0.25) : Qt.rgba(1, 1, 1, 0.08)
                border.width: 1
                border.color: Qt.alpha(ui.cyan, 0.6)
                activeFocusOnTab: true
                Keys.onReturnPressed: Qt.quit()
                Keys.onEnterPressed: Qt.quit()
                Text { anchors.centerIn: parent; text: "UNLOCK"; font.family: ui.mono; font.pixelSize: parent.height * 0.3; font.letterSpacing: parent.height * 0.1; color: ui.ink }
                MouseArea { id: unlockMouse; anchors.fill: parent; hoverEnabled: true; onClicked: Qt.quit() }
            }

            // Messages: caps lock, PAM prompts, failures, fingerprint/smartcard hints.
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                width: capsule.width * 1.3
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                text: {
                    const parts = []
                    if (capsLock.locked) parts.push("CAPS LOCK IS ON")
                    if (root.notification) parts.push(root.notification.toUpperCase())
                    if (!parts.length && (authenticator.authenticatorTypes & ScreenLocker.Authenticator.Fingerprint))
                        parts.push("OR TOUCH THE FINGERPRINT READER")
                    if (!parts.length && (authenticator.authenticatorTypes & ScreenLocker.Authenticator.Smartcard))
                        parts.push("OR INSERT YOUR SMARTCARD")
                    return parts.join("   ·   ")
                }
                font.family: ui.mono
                font.pixelSize: Math.round(ui.height * 0.011)
                font.letterSpacing: ui.height * 0.003
                color: root.notification || capsLock.locked ? Qt.alpha(ui.red, 0.95) : Qt.alpha(ui.dim, 0.8)
            }
        }

        // ---- footer: power, session, layout ------------------------------------------
        Row {
            anchors.bottom: parent.bottom
            anchors.bottomMargin: ui.height * 0.035
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: ui.height * 0.035
            opacity: ui.awake ? 1 : 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 400 } }

            component Chip: Text {
                id: chip
                signal activated()
                font.family: ui.mono
                font.pixelSize: Math.round(ui.height * 0.0115)
                font.letterSpacing: ui.height * 0.004
                color: chipMouse.containsMouse ? ui.cyan : Qt.alpha(ui.dim, 0.9)
                Behavior on color { ColorAnimation { duration: 150 } }
                MouseArea { id: chipMouse; anchors.fill: parent; anchors.margins: -10; hoverEnabled: true; onClicked: chip.activated() }
            }
            Chip { text: "SLEEP"; visible: sessions.canSuspend; onActivated: sessions.suspend() }
            Chip { text: "SWITCH USER"; visible: sessions.canSwitchUser; onActivated: sessions.switchUser() }
            Chip {
                PW.KeyboardLayoutSwitcher { id: layouts; anchors.fill: parent; acceptedButtons: Qt.NoButton }
                visible: layouts.hasMultipleKeyboardLayouts
                text: "⌨  " + (layouts.layoutNames ? String(layouts.layoutNames.shortName).toUpperCase() : "")
                onActivated: layouts.keyboardLayout.switchToNextLayout()
            }
        }

        // What's playing, bottom-left: art, title, and the three controls.
        Row {
            id: media
            anchors.left: parent.left
            anchors.bottom: parent.bottom
            anchors.margins: ui.height * 0.035
            spacing: ui.height * 0.014
            visible: ui.player !== null && (ui.player.track || "") !== ""
            opacity: ui.awake ? 1 : 0.6
            Behavior on opacity { NumberAnimation { duration: 400 } }
            Item {
                width: ui.height * 0.05; height: width
                anchors.verticalCenter: parent.verticalCenter
                Rectangle { anchors.fill: parent; color: Qt.rgba(0.05, 0.07, 0.13, 0.7); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.12) }
                Image {
                    anchors.fill: parent; anchors.margins: 1
                    source: ui.player ? (ui.player.artUrl || "") : ""
                    fillMode: Image.PreserveAspectCrop; asynchronous: true
                    sourceSize: Qt.size(128, 128)
                }
            }
            Column {
                anchors.verticalCenter: parent.verticalCenter
                spacing: 2
                Text {
                    text: ui.player ? ui.player.track : ""
                    width: Math.min(implicitWidth, ui.height * 0.26); elide: Text.ElideRight
                    font.family: ui.display; font.pixelSize: Math.round(ui.height * 0.0135); color: ui.ink
                }
                Text {
                    text: ui.player ? (ui.player.artist || ui.player.identity || "") : ""
                    width: Math.min(implicitWidth, ui.height * 0.26); elide: Text.ElideRight
                    font.family: ui.display; font.pixelSize: Math.round(ui.height * 0.011); color: ui.dim
                }
            }
            Row {
                anchors.verticalCenter: parent.verticalCenter
                spacing: ui.height * 0.006
                component Ctl: Text {
                    id: ctl
                    signal activated()
                    font.family: ui.mono; font.pixelSize: Math.round(ui.height * 0.02)
                    color: ctlMouse.containsMouse ? ui.cyan : ui.ink
                    MouseArea { id: ctlMouse; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; onClicked: ctl.activated() }
                }
                Ctl { text: "\u{F04AE}"; visible: ui.player && ui.player.canGoPrevious; onActivated: ui.player.Previous() }
                Ctl { text: ui.player && ui.player.playbackStatus === Mpris.PlaybackStatus.Playing ? "\u{F03E4}" : "\u{F040A}"
                      onActivated: ui.player.PlayPause() }
                Ctl { text: "\u{F04AD}"; visible: ui.player && ui.player.canGoNext; onActivated: ui.player.Next() }
            }
        }

        // Battery, bottom-right, always visible (a lock screen you glance at).
        Text {
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.margins: ui.height * 0.035
            visible: battery.hasInternalBatteries
            text: (battery.pluggedIn ? "⚡ " : "") + battery.percent + "%"
            font.family: ui.mono
            font.pixelSize: Math.round(ui.height * 0.0115)
            font.letterSpacing: ui.height * 0.003
            color: battery.percent <= 15 && !battery.pluggedIn ? ui.red : Qt.alpha(ui.dim, 0.85)
        }
    }

    // Arrive softly.
    opacity: 0
    NumberAnimation on opacity { from: 0; to: 1; duration: 500; easing.type: Easing.OutCubic }
    Component.onCompleted: field.forceActiveFocus()
}
