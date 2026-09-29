/*
    MARTIN OS login (SDDM, Qt 6).

    Same language as the lock screen: nebula backdrop, the orb as the gate, a bracketed
    passphrase field, mono readouts. The orb idles, wakes cyan when you type, thinks while
    SDDM checks, flashes red and shakes on failure, blooms on success.
    Session defaults to Plasma (Wayland); the SESSION chip cycles through the others.
*/
import QtQuick
import SddmComponents 2.0

Rectangle {
    id: root
    width: 1920
    height: 1080
    color: "#05070e"

    FontLoader { id: inter; source: "InterVariable.ttf" }
    readonly property string display: inter.status === FontLoader.Ready ? inter.name : "sans-serif"
    readonly property string mono: "JetBrainsMono Nerd Font"
    readonly property color ink: "#e6ecff"
    readonly property color dim: "#8f9ab4"
    readonly property color faint: "#4f5870"
    readonly property color cyan: "#22d3ee"
    readonly property color red: "#fb7185"
    readonly property real u: height / 1080

    property bool busy: false
    property bool failed: false
    property bool opening: false
    property real keyLevel: 0
    property int userIndex: Math.max(0, userModel.lastIndex)
    readonly property string userName: userModel.data(userModel.index(userIndex, 0), Qt.UserRole + 1) || userModel.lastUser
    readonly property string realName: userModel.data(userModel.index(userIndex, 0), Qt.UserRole + 2) || userName

    // Plasma (Wayland) by default: this machine is MARTIN OS.
    // SDDM's SessionModel roles: UserRole+2 = file, UserRole+4 = name.
    function sessionField(i, role) { return (sessionModel.data(sessionModel.index(i, 0), role) || "").toString() }
    function sessionLabel(i) { return sessionField(i, Qt.UserRole + 4) || sessionField(i, Qt.DisplayRole) || sessionField(i, Qt.UserRole + 2) }
    property int sessionIndex: {
        let fallback = sessionModel.lastIndex
        for (let i = 0; i < sessionModel.rowCount(); i++) {
            const id = sessionField(i, Qt.UserRole + 2) + " " + sessionLabel(i)
            if (/plasma/i.test(id) && !/x11/i.test(id)) return i
            if (/plasma/i.test(id)) fallback = i
        }
        return fallback
    }
    readonly property string sessionName: sessionLabel(sessionIndex)

    function pad(n) { return n < 10 ? "0" + n : "" + n }
    function submit() {
        if (busy || !field.text.length) return
        busy = true
        sddm.login(userName, field.text, sessionIndex)
    }

    Connections {
        target: sddm
        function onLoginFailed() {
            root.busy = false
            root.failed = true
            field.text = ""
            field.forceActiveFocus()
            failTimer.restart()
            shake.restart()
        }
        function onLoginSucceeded() {
            root.busy = false
            root.opening = true
        }
    }
    Timer { id: failTimer; interval: 1400; onTriggered: root.failed = false }

    // ---- backdrop ---------------------------------------------------------------------
    Image {
        anchors.fill: parent
        source: "backdrop.png"
        fillMode: Image.PreserveAspectCrop
        scale: root.opening ? 1.06 : 1.0
        Behavior on scale { NumberAnimation { duration: 400; easing.type: Easing.OutCubic } }
    }

    Item {
        id: stage
        anchors.fill: parent
        opacity: root.opening ? 0 : 1
        Behavior on opacity { NumberAnimation { duration: 350 } }

        // Top-left readout
        Text {
            x: 44 * root.u; y: 40 * root.u
            text: "MARTIN OS  //  LOGIN  //  " + (sddm.hostName || "LOCALHOST").toUpperCase()
            font.family: root.mono
            font.pixelSize: Math.round(11 * root.u)
            font.letterSpacing: 3 * root.u
            color: root.dim
        }

        // Clock: mono, with a seconds tick bar
        Column {
            id: clock
            property date now: new Date()
            Timer { interval: 1000; running: true; repeat: true; triggeredOnStart: true; onTriggered: clock.now = new Date() }
            anchors.horizontalCenter: parent.horizontalCenter
            y: root.height * 0.11
            spacing: 10 * root.u
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.pad(clock.now.getHours()) + ":" + root.pad(clock.now.getMinutes())
                font.family: root.mono
                font.weight: Font.Light
                font.pixelSize: Math.round(118 * root.u)
                color: root.ink
            }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 3 * root.u
                Repeater {
                    model: 60
                    Rectangle {
                        width: 2 * root.u
                        height: (index % 5 === 0 ? 8 : 4) * root.u
                        anchors.bottom: parent.bottom
                        color: index <= clock.now.getSeconds() ? root.cyan : Qt.rgba(1, 1, 1, 0.12)
                    }
                }
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Qt.formatDate(clock.now, "dddd  //  dd.MM.yyyy").toUpperCase()
                font.family: root.mono
                font.pixelSize: Math.round(13 * root.u)
                font.letterSpacing: 5 * root.u
                color: Qt.alpha(root.cyan, 0.8)
            }
        }

        // The orb
        Item {
            id: orbBox
            width: Math.round(root.height * 0.28)
            height: width
            anchors.horizontalCenter: parent.horizontalCenter
            y: root.height * 0.52 - height * 0.5
            Orb {
                anchors.fill: parent
                mode: root.failed ? "error" : root.busy ? "thinking" : root.opening ? "speaking"
                      : (field.text.length || field.activeFocus) ? "listening" : "idle"
                level: root.keyLevel
                sphereScale: 0.46
                scale: root.opening ? 1.35 : 1
                Behavior on scale { NumberAnimation { duration: 350; easing.type: Easing.OutCubic } }
            }
        }
        NumberAnimation { id: keyDecay; target: root; property: "keyLevel"; to: 0; duration: 380; easing.type: Easing.OutCubic }

        // Who + passphrase
        Column {
            id: prompt
            anchors.horizontalCenter: parent.horizontalCenter
            y: orbBox.y + orbBox.height * 0.95
            spacing: 18 * root.u

            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 14 * root.u
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    visible: userModel.count > 1
                    text: "‹"
                    font.family: root.mono; font.pixelSize: Math.round(22 * root.u); color: root.dim
                    MouseArea { anchors.fill: parent; anchors.margins: -10; onClicked: root.userIndex = (root.userIndex + userModel.count - 1) % userModel.count }
                }
                Text {
                    text: "Welcome back, " + root.realName
                    font.family: root.display
                    font.pixelSize: Math.round(26 * root.u)
                    font.weight: Font.Light
                    color: root.ink
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    visible: userModel.count > 1
                    text: "›"
                    font.family: root.mono; font.pixelSize: Math.round(22 * root.u); color: root.dim
                    MouseArea { anchors.fill: parent; anchors.margins: -10; onClicked: root.userIndex = (root.userIndex + 1) % userModel.count }
                }
            }

            Item {
                id: capsule
                width: Math.round(root.height * 0.36)
                height: Math.round(root.height * 0.054)
                anchors.horizontalCenter: parent.horizontalCenter
                Rectangle {
                    anchors.fill: parent
                    radius: 2
                    color: Qt.rgba(0.03, 0.05, 0.10, 0.78)
                    border.width: 1
                    border.color: root.failed ? Qt.alpha(root.red, 0.8) : field.activeFocus ? Qt.alpha(root.cyan, 0.45) : Qt.rgba(1, 1, 1, 0.12)
                    Behavior on border.color { ColorAnimation { duration: 200 } }
                }
                Brackets { anchors.fill: parent; len: 12 * root.u; th: 2; color: root.failed ? root.red : root.cyan; opacity: field.activeFocus ? 1 : 0.5 }

                TextInput {
                    id: field
                    anchors.fill: parent
                    anchors.leftMargin: 20 * root.u
                    anchors.rightMargin: 56 * root.u
                    verticalAlignment: TextInput.AlignVCenter
                    echoMode: TextInput.Password
                    color: "transparent"
                    selectionColor: "transparent"
                    selectedTextColor: "transparent"
                    cursorDelegate: Item {}
                    font.pixelSize: 2
                    focus: true
                    enabled: !root.busy
                    onTextChanged: if (text.length) { root.failed = false; root.keyLevel = 0.75; keyDecay.restart() }
                    Keys.onReturnPressed: root.submit()
                    Keys.onEnterPressed: root.submit()
                    Keys.onEscapePressed: field.text = ""
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    x: 20 * root.u
                    visible: field.text.length === 0
                    text: root.busy ? "VERIFYING //" : root.failed ? "ACCESS DENIED //" : "PASSPHRASE //"
                    font.family: root.mono
                    font.pixelSize: Math.round(13 * root.u)
                    font.letterSpacing: 4 * root.u
                    color: root.failed ? root.red : root.dim
                }
                Row {
                    anchors.verticalCenter: parent.verticalCenter
                    x: 20 * root.u
                    spacing: 7 * root.u
                    Repeater {
                        model: Math.min(field.text.length, 24)
                        Rectangle {
                            width: 8 * root.u; height: width; radius: 1
                            color: root.busy ? "#d8b4fe" : "#a5f3fc"
                            scale: 0
                            Component.onCompleted: pop.start()
                            NumberAnimation on scale { id: pop; running: false; from: 0.2; to: 1; duration: 160; easing.type: Easing.OutBack }
                        }
                    }
                }
                MouseArea {
                    width: parent.height * 0.74; height: width
                    anchors.right: parent.right
                    anchors.rightMargin: (parent.height - height) / 2
                    anchors.verticalCenter: parent.verticalCenter
                    hoverEnabled: true
                    onClicked: root.submit()
                    Rectangle { anchors.fill: parent; radius: 2; color: parent.containsMouse || field.text.length ? Qt.alpha(root.cyan, 0.22) : Qt.rgba(1, 1, 1, 0.06) }
                    Text { anchors.centerIn: parent; text: "\u{F0142}"; font.family: root.mono; font.pixelSize: Math.round(parent.height * 0.6); color: root.ink }
                }
                // Failure shake
                SequentialAnimation {
                    id: shake
                    NumberAnimation { target: capsule; property: "anchors.horizontalCenterOffset"; to: -16; duration: 45 }
                    NumberAnimation { target: capsule; property: "anchors.horizontalCenterOffset"; to: 12; duration: 70 }
                    NumberAnimation { target: capsule; property: "anchors.horizontalCenterOffset"; to: -6; duration: 60 }
                    NumberAnimation { target: capsule; property: "anchors.horizontalCenterOffset"; to: 0; duration: 50 }
                }
            }

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: keyboard.capsLock
                text: "CAPS LOCK IS ON"
                font.family: root.mono
                font.pixelSize: Math.round(11 * root.u)
                font.letterSpacing: 3 * root.u
                color: root.red
            }
        }

        // Bottom: session chip (left), power (centre)
        component Chip: Item {
            id: chip
            property string label
            signal activated()
            width: chipText.implicitWidth + 28 * root.u
            height: 32 * root.u
            Rectangle { anchors.fill: parent; radius: 2; color: m.containsMouse ? Qt.rgba(1, 1, 1, 0.06) : "transparent"; border.width: 1; border.color: m.containsMouse ? Qt.rgba(0.6, 0.85, 1, 0.18) : "transparent" }
            Brackets { anchors.fill: parent; len: 6 * root.u; th: 1.2; color: root.cyan; opacity: m.containsMouse ? 1 : 0 }
            Text {
                id: chipText
                anchors.centerIn: parent
                text: chip.label
                font.family: root.mono
                font.pixelSize: Math.round(11 * root.u)
                font.letterSpacing: 3 * root.u
                color: m.containsMouse ? root.cyan : root.dim
            }
            MouseArea { id: m; anchors.fill: parent; hoverEnabled: true; onClicked: chip.activated() }
        }
        Chip {
            x: 40 * root.u
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 36 * root.u
            label: "SESSION  //  " + root.sessionName.toUpperCase()
            onActivated: root.sessionIndex = (root.sessionIndex + 1) % sessionModel.rowCount()
        }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 36 * root.u
            spacing: 10 * root.u
            Chip { label: "SLEEP"; visible: sddm.canSuspend; onActivated: sddm.suspend() }
            Chip { label: "RESTART"; visible: sddm.canReboot; onActivated: sddm.reboot() }
            Chip { label: "SHUT DOWN"; visible: sddm.canPowerOff; onActivated: sddm.powerOff() }
        }
    }

    Component.onCompleted: field.forceActiveFocus()
}
