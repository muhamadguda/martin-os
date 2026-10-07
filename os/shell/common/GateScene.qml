// Four compositions for entry and lock. Only Lock.qml can authenticate or unlock.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Shapes
import ".."
import "../services"

Item {
    id: gate
    property var controller: null
    property bool lockMode: false
    property bool preview: false
    readonly property bool awake: lockMode && !!controller && controller.awake
    readonly property bool failed: lockMode && !!controller && controller.failed
    readonly property bool busy: lockMode && !!controller && controller.busy
    readonly property bool opening: lockMode && !!controller && controller.opening
    readonly property real u: Math.min(height, width*0.75)
    readonly property bool leftLayout: ["monolith","solace","atlas","tide"].indexOf(Theme.id)>=0
    readonly property color signalColor: failed ? Theme.neg : busy ? Theme.accent2 : Theme.accent
    property date now: new Date()
    property real keyLevel: 0
    property real shakeOffset: 0
    readonly property string welcome: Theme.id === "atlas" ? "All your places, exactly where you left them." : Theme.id === "tide" ? "Let the world wait a moment." : Theme.id === "observatory" ? "Your constellation is waiting." : Theme.id === "solace" ? "Your space is waiting." : Theme.id === "monolith" ? "BACK TO WHAT MATTERS" : Theme.id === "vanguard" ? "YOUR CREW IS STANDING BY" : "Everything is where you left it."
    function wake() { if (controller) controller.wake(); field.forceActiveFocus() }
    Timer { interval: 1000; running: gate.visible; repeat: true; onTriggered: gate.now = new Date() }
    RealmBackdrop { anchors.fill: parent }
    MouseArea { anchors.fill: parent; enabled: gate.lockMode; onPressed: gate.wake() }
    Text {
        x: gate.leftLayout ? gate.width*0.14 : 40; y: 36
        text: Theme.label("Martin OS  /  " + Theme.name)
        font.family: Theme.mono; font.pixelSize: Theme.font(12); font.letterSpacing: Theme.upper ? 2 : 0.6; color: Theme.dim
    }
    Column {
        x: gate.leftLayout ? gate.width*0.14 : (gate.width-width)/2
        y: Theme.id === "solace" ? gate.height*0.27 : gate.leftLayout ? gate.height*0.24 : gate.height*0.12
        spacing: Theme.id === "monolith" ? 4 : 10
        opacity: gate.opening ? 0 : 1
        Behavior on opacity { NumberAnimation { duration: Theme.motion(300) } }
        Text {
            text: gate.lockMode ? Qt.formatTime(gate.now,"hh:mm") : Theme.id === "atlas" ? "Unfold your map." : Theme.id === "tide" ? "Room to breathe." : Theme.id === "observatory" ? "Open your sky." : Theme.id === "monolith" ? "READY." : Theme.id === "solace" ? "Welcome home." : Theme.id === "vanguard" ? "SYSTEM ONLINE" : "Welcome back."
            font.family: Theme.display
            font.pixelSize: Theme.font(gate.lockMode ? gate.u*0.14 : Math.min(gate.u*0.075,gate.width*0.065))
            font.weight: Theme.id === "monolith" ? Font.Black : Theme.id === "halo" ? Font.Light : Font.Normal
            font.letterSpacing: Theme.id === "vanguard" ? 3 : -2; color: Theme.ink
        }
        Text {
            text: gate.lockMode ? Qt.formatDate(gate.now,Theme.upper ? "ddd  ·  dd.MM.yyyy" : "dddd, d MMMM") : gate.welcome
            font.family: Theme.id === "solace" ? Theme.display : Theme.mono
            font.pixelSize: Theme.font(Theme.id === "solace" ? 22 : 12)
            font.letterSpacing: Theme.upper ? 1.5 : 0; color: Theme.dim
        }
        Rectangle { visible: Theme.id === "monolith"; width: 58; height: 5; color: Theme.accent }
    }
    Item {
        id: orbBox
        width: gate.u*(Theme.id === "solace" ? 0.25 : 0.34); height: width
        x: (gate.leftLayout ? gate.width*0.72 : gate.width*0.5)-width/2+gate.shakeOffset
        y: gate.height*(Theme.id === "vanguard" ? 0.50 : 0.46)-height/2
        scale: gate.opening ? 1.4 : 1; opacity: gate.opening ? 0 : 1
        Behavior on scale { NumberAnimation { duration: Theme.motion(340) } }
        Behavior on opacity { NumberAnimation { duration: Theme.motion(340) } }
        Orb {reducedMotion:Theme.reducedMotion;
            themeColors: Theme.c
            anchors.fill: parent
            mode: gate.failed ? "error" : gate.busy ? "thinking" : gate.awake ? "listening" : "idle"
            level: gate.keyLevel
            showHud: Theme.id === "vanguard" || Theme.id === "halo"; sphereScale: 0.46
        }
    }
    Column {
        width: Math.min(400,gate.width*(gate.leftLayout ? 0.38 : 0.70))
        x: orbBox.x+(orbBox.width-width)/2; y: orbBox.y+orbBox.height+14; spacing: 14
        opacity: gate.opening ? 0 : 1
        Text {
            width: parent.width; horizontalAlignment: Text.AlignHCenter
            text: gate.lockMode ? gate.awake ? "Welcome back"+(Brain.link.userName ? ", "+Brain.link.userName : "")+"." : "Click or type to unlock" : Brain.online ? "Martin is ready when you are." : "Your apps are ready. Martin is connecting…"
            textFormat: Text.PlainText; wrapMode: Text.WordWrap
            font.family: Theme.id === "solace" ? Theme.display : Theme.ui; font.pixelSize: Theme.font(Theme.id === "solace" ? 21 : 15); color: Theme.soft
        }
        Item {
            id: capsule
            width: parent.width; height: 52; visible: gate.lockMode
            Rectangle {
                anchors.fill: parent; visible: Theme.id !== "vanguard"
                radius: Theme.id === "monolith" ? 0 : Theme.id === "solace" ? 12 : 26
                color: Theme.id === "monolith" ? Theme.ink : Theme.a(Theme.surface,0.96)
                border.width: 1; border.color: gate.signalColor
            }
            Shape {
                anchors.fill: parent; visible: Theme.id === "vanguard"
                ShapePath {
                    strokeColor: gate.signalColor; strokeWidth: 1; fillColor: Theme.surface
                    startX: 12; startY: 0
                    PathLine { x: capsule.width; y: 0 }
                    PathLine { x: capsule.width; y: capsule.height-12 }
                    PathLine { x: capsule.width-12; y: capsule.height }
                    PathLine { x: 0; y: capsule.height }
                    PathLine { x: 0; y: 12 }
                    PathLine { x: 12; y: 0 }
                }
            }
            TextInput {
                id: field
                anchors.fill: parent; anchors.leftMargin: 18; anchors.rightMargin: 70
                verticalAlignment: TextInput.AlignVCenter; focus: gate.lockMode
                echoMode: TextInput.Password; passwordMaskDelay: 0; maximumLength: 4096
                color: Theme.id === "monolith" ? Theme.bg : Theme.ink; font.family: Theme.mono; font.pixelSize: Theme.font(17)
                readOnly: !gate.lockMode || gate.preview || gate.busy || gate.failed || gate.opening
                inputMethodHints: Qt.ImhSensitiveData | Qt.ImhHiddenText | Qt.ImhNoPredictiveText
                onActiveFocusChanged: if (!activeFocus) clear()
                onTextEdited: { gate.keyLevel=0.6; decay.restart(); gate.wake() }
                onAccepted: if (gate.controller && !gate.preview) gate.controller.respond(field)
                Keys.onPressed: e => {
                    if (e.key === Qt.Key_Escape) { clear(); if (gate.controller) gate.controller.sleep(); e.accepted=true }
                    else if (e.matches(StandardKey.Copy) || e.matches(StandardKey.Cut)) e.accepted=true
                    else { gate.wake(); e.accepted=false }
                }
            }
            Text {
                x: 18; anchors.verticalCenter: parent.verticalCenter; visible: field.length===0
                text: gate.busy ? "Checking…" : "Your password"
                font.family: Theme.ui; font.pixelSize: Theme.font(14); color: Theme.id === "monolith" ? "#555555" : Theme.dim
            }
            Text {
                anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter
                text: "Unlock"; font.family: Theme.ui; font.pixelSize: Theme.font(12); color: Theme.id === "monolith" ? Theme.bg : Theme.accent
                MouseArea {
                    anchors.fill: parent; anchors.margins: -10; enabled: !gate.preview && !gate.busy
                    onClicked: { gate.wake(); if (gate.controller) gate.controller.respond(field) }
                }
            }
        }
        Text {
            width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; visible: gate.lockMode
            text: gate.controller && gate.controller.message ? gate.controller.message : "Use your computer password. Press Enter or click Unlock."
            textFormat: Text.PlainText; font.family: Theme.ui; font.pixelSize: Theme.font(12); color: gate.failed ? Theme.neg : Theme.dim
        }
    }
    Text {
        x: gate.leftLayout ? gate.width*0.14 : 40; anchors.bottom: parent.bottom; anchors.bottomMargin: 36
        text: gate.lockMode ? Theme.label("Your work stays here.") : Theme.label("A space for your intentions.")
        font.family: Theme.id === "solace" ? Theme.display : Theme.mono; font.pixelSize: Theme.font(Theme.id === "solace" ? 18 : 11); color: Theme.dim
    }
    Text {
        anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 36
        text: Theme.id === "vanguard" ? gate.lockMode ? "ACCESS // PROTECTED" : "CREW // READY" : Theme.name
        font.family: Theme.mono; font.pixelSize: Theme.font(11); color: Theme.dim
    }
    Connections {
        target: gate.controller
        function onClearInputs() { field.clear() }
        function onRejected() { shake.restart() }
        function onAwakeChanged() { if (gate.awake) field.forceActiveFocus() }
    }
    Component.onCompleted: if (lockMode) field.forceActiveFocus()
    NumberAnimation { id: decay; target: gate; property: "keyLevel"; to: 0; duration: Theme.motion(300) }
    SequentialAnimation {
        id: shake
        NumberAnimation { target: gate; property: "shakeOffset"; to: -12; duration: Theme.motion(50) }
        NumberAnimation { target: gate; property: "shakeOffset"; to: 12; duration: Theme.motion(70) }
        NumberAnimation { target: gate; property: "shakeOffset"; to: 0; duration: Theme.motion(70) }
    }
}
