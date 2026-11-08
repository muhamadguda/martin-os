/*
    MONOLITH: your day is a line, and MARTIN marks it.

    A black spine on the left edge (the rest of the screen belongs to your work):
      top       dot-matrix hours over minutes, the date in mono
      missions  square keys; the one you're in is inverted; + begins a new one
      the day   06:00 → 24:00 as one vertical line. ● what got done (by you or him),
                a red NOW, ○ what's next (his watches, your reminders). One colour: red =
                live, nowhere else.
      corner    the orb, bottom-left (a corner: the easiest target on a screen)
    Hover opens the spine into the day with words; Super+Space opens the command column.
*/
import QtQuick
import Quickshell
import Quickshell.Wayland
import ".."
import "../common"
import "../services"
import "../realms"

PanelWindow {
    id: sp
    required property var modelData
    required property var shell
    MonolithSheet {screenModel:sp.modelData;shell:sp.shell}
    screen: modelData
    anchors { top: true; bottom: true; left: true }
    exclusiveZone: rail
    implicitWidth: 420
    color: "transparent"
    WlrLayershell.layer: WlrLayer.Top
    WlrLayershell.namespace: "martin-spine"
    WlrLayershell.keyboardFocus: command.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    mask: Region { item: body }

    readonly property int rail: 58
    property bool wide: hover.hovered && !command.open
    readonly property real w: command.open ? 400 : wide ? 360 : rail
    readonly property color red: Theme.accent

    Item {
        id: body
        width: wv.value
        height: parent.height
        QtObject { id: wv; property real value: sp.w; Behavior on value { NumberAnimation { duration: Theme.base; easing.type: Easing.OutCubic } } }
        HoverHandler { id: hover }
        Rectangle { anchors.fill: parent; color: Theme.bg }
        Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Theme.a(Theme.ink,0.16) }
        Canvas {
            anchors.right:parent.right;width:5;height:parent.height
            onHeightChanged:requestPaint()
            onPaint:{const g=getContext("2d");g.reset();g.fillStyle=Theme.a(Theme.ink,0.12);for(let y=16;y<height;y+=16)g.fillRect(y%64===16 ? 0 : 3,y,y%64===16 ? 5 : 2,1)}
        }

        // ---------------- time ----------------
        Column {
            id: timeCol
            x: (sp.rail - width) / 2; y: 16
            spacing: -6
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: Now.pad(Now.now.getHours()); font.family: Theme.display; font.pixelSize: Theme.font(30); font.weight: Font.Black; color: Brain.live ? sp.red : Theme.ink }
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: Now.pad(Now.now.getMinutes()); font.family: Theme.display; font.pixelSize: Theme.font(30); font.weight: Font.Black; color: Brain.live ? sp.red : Theme.ink }
            Item { width: 1; height: 10 }
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: Qt.formatDate(Now.now, "ddd").toUpperCase(); font.family: Theme.mono; font.pixelSize: Theme.font(9); font.letterSpacing: 1.4; color: Theme.dim }
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: Qt.formatDate(Now.now, "dd.MM"); font.family: Theme.mono; font.pixelSize: Theme.font(9); color: Theme.dim }
            Rectangle { width:18;height:1;anchors.horizontalCenter:parent.horizontalCenter;color:Theme.a(Theme.ink,0.25) }
        }
        // the date line, wide
        Column {
            x: sp.rail + 6; y: 22
            opacity: body.width > 200 ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: Theme.fast } }
            Text { text: Qt.formatDate(Now.now, "dddd").toUpperCase(); font.family: Theme.mono; font.pixelSize: Theme.font(12); font.letterSpacing: 3; color: Theme.ink }
            Text { text: Brain.live ? "● " + Brain.state.toUpperCase() : Brain.online ? "MARTIN · STANDING BY" : "MARTIN · OFFLINE"; font.family: Theme.mono; font.pixelSize: Theme.font(9); font.letterSpacing: 2; color: Brain.live ? sp.red : Theme.dim }
        }

        // ---------------- missions: square keys ----------------
        Column {
            id: keys
            x: (sp.rail - 38) / 2; y: timeCol.y + timeCol.height + 22
            spacing: 6
            Repeater {
                model: Missions.preview(Math.max(1, Math.min(4, Math.floor((sp.height - 400) / 44))))
                MouseArea {
                    id: key
                    readonly property bool here: modelData === Missions.current
                    width: 38; height: 38
                    hoverEnabled: true
                    onClicked: { sp.shell.sound("select"); Missions.go(modelData) }
                    Rectangle {
                        anchors.fill: parent
                        color: key.here ? Theme.ink : key.containsMouse ? Theme.a(Theme.ink,0.12) : "transparent"
                        Behavior on color { ColorAnimation { duration:Theme.fast } }
                        border.width: 1; border.color: key.here ? Theme.ink : Qt.rgba(1, 1, 1, 0.35)
                    }
                    Text { anchors.centerIn: parent; text: Missions.label(modelData).charAt(0).toUpperCase(); font.family: Theme.mono; font.pixelSize: Theme.font(15); font.bold: true; color: key.here ? "#000" : Theme.ink }
                    Rectangle {      // windows count as a notch
                        visible: Missions.windowsOf(modelData).length > 0
                        anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 3
                        width: 4; height: 4; color: key.here ? "#000" : Theme.ink
                    }
                    Text {
                        x: 48; anchors.verticalCenter: parent.verticalCenter
                        opacity: body.width > 200 ? 1 : 0
                        width: Math.max(0, body.width - 76); elide: Text.ElideRight
                        text: Missions.label(modelData).toUpperCase() + "   " + Missions.windowsOf(modelData).length
                        font.family: Theme.mono; font.pixelSize: Theme.font(11); font.letterSpacing: 1.6
                        color: key.here ? Theme.ink : Theme.soft
                    }
                }
            }
            MouseArea {
                width: 38; height: 38
                hoverEnabled: true
                onClicked: sp.shell.openMissions()
                Rectangle { anchors.fill: parent; color: "transparent"; border.width: 1; border.color: parent.containsMouse ? Theme.ink : Qt.rgba(1, 1, 1, 0.2) }
                Text { anchors.centerIn: parent; text: "+"; font.family: Theme.mono; font.pixelSize: Theme.font(18); color: Theme.dim }
            }
        }

        // ---------------- the day ----------------
        Item {
            id: day
            x: 0; width: parent.width
            y: keys.y + keys.height + 26
            height: Math.max(0, parent.height - y - 126)
            readonly property real t0: 6 * 60
            readonly property real t1: 24 * 60
            function yAt(mins) { return Math.max(0, Math.min(1, (mins - t0) / (t1 - t0))) * height }
            function minsOf(ts) { const s = String(ts || ""); return (+s.slice(11, 13)) * 60 + (+s.slice(14, 16)) }
            readonly property real nowMins: Now.now.getHours() * 60 + Now.now.getMinutes()
            Rectangle { x: sp.rail / 2; width: 1; height: parent.height; color: Qt.rgba(1, 1, 1, 0.22) }
            Rectangle { x: sp.rail / 2; width: 1; height: day.yAt(day.nowMins); color: Qt.rgba(1, 1, 1, 0.75) }   // lived part
            Repeater {        // hour ticks
                model: 19
                Rectangle { x: sp.rail / 2 - (index % 6 === 0 ? 6 : 3); y: day.yAt((6 + index) * 60); width: index % 6 === 0 ? 12 : 6; height: 1; color: Qt.rgba(1, 1, 1, index % 6 === 0 ? 0.5 : 0.22) }
            }
            Repeater {        // what happened
                model: Stream.events.filter(e => e.kind !== "talk" || true)
                Item {
                    readonly property real yy: day.yAt(day.minsOf(modelData.ts))
                    y: yy - 3; width: body.width; height: 6
                    Rectangle {
                        x: sp.rail / 2 - 3; width: 7; height: 7; radius: 3.5
                        color: modelData.kind === "fail" ? sp.red : modelData.kind === "talk" ? Qt.rgba(1, 1, 1, 0.45) : Theme.ink
                    }
                }
            }
            // labels when wide: the last few things that happened, the next few
            Column {
                x: sp.rail + 4; width: body.width - sp.rail - 18
                y: Math.max(0, day.yAt(day.nowMins) - height - 16)
                spacing: 6
                opacity: body.width > 200 ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: Theme.fast } }
                Repeater {
                    model: Stream.events.filter(e => e.kind !== "talk").slice(-6)
                    Row {
                        spacing: 10
                        Text { text: Stream.time(modelData.ts); font.family: Theme.mono; font.pixelSize: Theme.font(10); color: Theme.dim }
                        Text { width: day.width - sp.rail - 80; elide: Text.ElideRight; text: modelData.title.toUpperCase(); font.family: Theme.mono; font.pixelSize: Theme.font(10); font.letterSpacing: 0.8; color: modelData.kind === "fail" ? sp.red : Theme.ink }
                    }
                }
            }
            Item {           // NOW
                y: day.yAt(day.nowMins) - 5
                width: body.width; height: 10
                Rectangle { x: sp.rail / 2 - 5; width: 11; height: 11; radius: 5.5; color: sp.red
                    SequentialAnimation on opacity { running:( Brain.live) && !Theme.reducedMotion; loops: Animation.Infinite
                        NumberAnimation { to: 0.25; duration: Theme.motion(450) } NumberAnimation { to: 1; duration: Theme.motion(450) } } }
                Rectangle { x: sp.rail / 2 + 9; y: 5; width: body.width > 200 ? body.width - sp.rail / 2 - 24 : 10; height: 1; color: sp.red }
                Text { x: sp.rail / 2 + 12; y: -14; visible: body.width > 200; text: "NOW  " + Now.hhmm; font.family: Theme.mono; font.pixelSize: Theme.font(9); font.letterSpacing: 2; color: sp.red }
            }
            Repeater {        // what's next
                model: Now.next.slice(0, 8)
                Item {
                    y: day.yAt(day.nowMins + modelData.mins) - 4
                    width: body.width; height: 8
                    Rectangle { x: sp.rail / 2 - 4; width: 9; height: 9; radius: 4.5; color: "#000"; border.width: 1; border.color: Theme.ink }
                    Row {
                        x: sp.rail + 4; spacing: 10
                        opacity: body.width > 200 ? 1 : 0
                        Text { text: modelData.at; font.family: Theme.mono; font.pixelSize: Theme.font(10); color: Theme.dim }
                        Text { text: modelData.title.toUpperCase(); font.family: Theme.mono; font.pixelSize: Theme.font(10); font.letterSpacing: 0.8; color: Theme.soft }
                    }
                }
            }
        }

        CaptureAccessControl {shell:sp.shell;compact:true;x:(sp.rail-width)/2;anchors.bottom:shelf.top;anchors.bottomMargin:6}
        ShelfControl { id:shelf; shell:sp.shell; compact:true; x:(sp.rail-width)/2; anchors.bottom:seat.top; anchors.bottomMargin:10 }

        // ---------------- the orb, bottom-left ----------------
        OrbSeat {
            id: seat
            shelfTarget:shelf
            x: (sp.rail - size) / 2
            anchors.bottom: parent.bottom; anchors.bottomMargin: 14
            size: 42
            onActivated:sp.shell.openIntent()
            onTalk: { sp.shell.dismiss(); Brain.listen() }
        }

        Text {
            anchors.left: seat.right; anchors.leftMargin: 14
            anchors.verticalCenter: seat.verticalCenter
            opacity: body.width > 200 ? 1 : 0
            text: Brain.decisions.length ? Brain.decisions.length + " WAITING ON YOU" : Brain.jobs.length ? Brain.jobs.length + " JOB" + (Brain.jobs.length > 1 ? "S" : "") + " RUNNING" : "CLICK THE ORB / CHOOSE A DIRECTION"
            font.family: Theme.mono; font.pixelSize: Theme.font(10); font.letterSpacing: 1.6
            color: Brain.waiting.length ? sp.red : Theme.dim
            Accessible.role:Accessible.Button; Accessible.name:"Open agent activity"
            Accessible.onPressAction:sp.shell.openWork()
            activeFocusOnTab:true
            Keys.onReturnPressed:sp.shell.openWork()
            MouseArea { anchors.fill:parent; hoverEnabled:true; cursorShape:Qt.PointingHandCursor; onClicked:sp.shell.openWork() }
        }

        // ---------------- command column ----------------
        Command { id: command; anchors.fill: parent; shell: sp.shell; rail: sp.rail }
    }

    function closeIntent() { command.open = false }
    function openIntent() { command.toggle() }

    Timer {
        interval: 3000; running: true; repeat: true; triggeredOnStart: true
        onTriggered: {
            const p = seat.mapToItem(null, 0, 0)
            Brain.link.reportAnchor({ kind: "panel", x: p.x, y: p.y, w: seat.width, winW: sp.screen.width, winH: sp.screen.height, edge: "left", sphere: 0.54, hud: false })
        }
    }
}
