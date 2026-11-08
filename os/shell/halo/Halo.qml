/*
    The Halo: the one persistent thing on a Halo screen. A capsule of liquid glass at the
    bottom that is MARTIN's presence and your single point of intent.

      rest     orb · his sentence (greeting, what's next, what needs you) · time
      live     springs open while he listens / thinks / speaks: his words stream in large
               type over a voice waveform; the wallpaper light rises with him
      intent   Super+Space or a click: one line for everything. Ask him, open an app,
               go to or start a mission, or run a command (lock, quiet, theme…). Empty, it
               offers your frequent apps, the last exchange and quick asks.

    Shape changes are springs (lightly underdamped), so it moves like one living object.
*/
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../common"
import "../services"
import "../realms"

PanelWindow {
    id: win
    required property var modelData
    required property var shell
    HaloSheet {screenModel:win.modelData;shell:win.shell}
    screen: modelData
    anchors.bottom: true
    implicitWidth: Math.min(1000, (modelData ? modelData.width : 1000) - 24)
    implicitHeight: 640
    exclusiveZone: gap + restH + 8
    color: "transparent"
    WlrLayershell.layer: WlrLayer.Top
    WlrLayershell.namespace: "martin-halo"
    WlrLayershell.keyboardFocus: intent ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    mask: Region { item: cap }

    readonly property int gap: 16
    readonly property int restH: 54
    property bool intent: false
    function openIntent() { if (!intent) { intent = true; win.shell.sound("open"); field.text = IntentDraft.text; sharedIntent.text=field.text; field.forceActiveFocus(); field.cursorPosition=field.text.length } }
    function closeIntent() { if (intent) { intent = false; win.shell.sound("close") } }
    readonly property bool live: Brain.live && !intent
    readonly property string mode: intent ? "intent" : live ? "live" : "rest"

    // ---------------- size per mode ----------------
    readonly property real targetW: Math.min(win.width - 16, mode === "intent" ? 760 : mode === "live" ? Math.min(760, Math.max(560, liveText.implicitWidth + 140)) : Math.max(420, restRow.implicitWidth + 76))
    readonly property real targetH: mode === "intent" ? (q ? Math.min(560, restH + 30 + searchCategories.implicitHeight + results.contentHeight + (results.count ? 14 : 0)) : restH + brief.implicitHeight + 34)
                                  : mode === "live" ? Math.min(300, restH + 26 + liveText.paintedHeight + 18) : restH
    Item {
        id: cap
        width: wSpring.value
        height: hSpring.value
        x: (win.width - width) / 2
        y: win.height - win.gap - height
        QtObject { id: wSpring; property real value: win.targetW; Behavior on value { SpringAnimation { spring: 3.2; damping: 0.36; epsilon: 0.25 } } }
        QtObject { id: hSpring; property real value: win.targetH; Behavior on value { SpringAnimation { spring: 3.2; damping: 0.40; epsilon: 0.25 } } }
        readonly property real r: Math.min(height / 2, 28)

        Glass {
            anchors.fill: parent
            radius: cap.r
            sx: (win.screen.width - win.width) / 2 + cap.x
            sy: win.screen.height - win.height + cap.y
            screenW: win.screen.width; screenH: win.screen.height
            glow: Brain.state === "thinking" ? Theme.accent2 : Theme.accent
            glowAmount: win.live ? 0.6 + Math.min(0.4, Brain.link.level * 2) : win.intent ? 0.25 : 0
            Behavior on glowAmount { NumberAnimation { duration: Theme.motion(220) } }
            tint: win.intent ? 0.62 : 0.48
        }
        MouseArea {
            id: capHover
            anchors.fill: parent
            enabled: !win.intent
            acceptedButtons: Qt.LeftButton | Qt.MiddleButton
            onClicked: m => m.button === Qt.MiddleButton ? Brain.cancel() : win.openIntent()
            hoverEnabled: true
            onContainsMouseChanged: if (containsMouse) win.shell.sound("hover")
        }
        Rectangle {
            anchors.fill:parent;anchors.margins:1;radius:cap.r-1;color:"transparent"
            border.width:1;border.color:Theme.a(Theme.accent,0.16)
            opacity:capHover.containsMouse && !win.intent ? 1 : 0
            Behavior on opacity { NumberAnimation { duration:Theme.base } }
        }

        // ---------------- the bottom row: always the orb + a line ----------------
        Item {
            id: bottomRow
            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
            height: win.restH
            OrbSeat {
                id: seat
                shelfTarget:shelf
                originX:(win.screen.width-win.width)/2;originY:win.screen.height-win.height
                x: 7; anchors.verticalCenter: parent.verticalCenter
                size: 40
                onActivated:win.shell.openIntent()
                onTalk: { win.shell.dismiss(); Brain.listen() }
            }
            // rest: his sentence
            Row {
                id: restRow
                visible: opacity > 0
                opacity: win.mode === "rest" ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: Theme.fast } }
                anchors.left: seat.right; anchors.leftMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                spacing: 14
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: win.restLine
                    font.family: Theme.ui; font.pixelSize: Theme.font(14)
                    color: Brain.waiting.length ? Theme.neu : Theme.ink
                    elide: Text.ElideRight
                    width: Math.min(implicitWidth, 420)
                }
                Rectangle {
                    visible: Brain.jobs.length > 0
                    anchors.verticalCenter: parent.verticalCenter
                    width: jobT.implicitWidth + 22; height: 24; radius: 12
                    color: Theme.a(Brain.waiting.length ? Theme.neu : Theme.accent, 0.16)
                    Accessible.role:Accessible.Button;Accessible.name:"Open working agents"
                    Accessible.onPressAction:win.shell.openWork()
                    MouseArea { anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor;onClicked:win.shell.openWork() }
                    Row {
                        anchors.centerIn: parent; spacing: 6
                        Rectangle {
                            width: 6; height: 6; radius: 3; anchors.verticalCenter: parent.verticalCenter
                            color: Brain.waiting.length ? Theme.neu : Theme.accent
                            SequentialAnimation on opacity { running:( Brain.jobs.length > 0) && !Theme.reducedMotion; loops: Animation.Infinite
                                NumberAnimation { to: 0.25; duration: Theme.motion(800); easing.type: Easing.InOutSine }
                                NumberAnimation { to: 1; duration: Theme.motion(800); easing.type: Easing.InOutSine } }
                        }
                        Text { id: jobT; text: Brain.jobs.length + (Brain.jobs.length > 1 ? " working" : " working"); font.family: Theme.ui; font.pixelSize: Theme.font(11); color: Theme.soft }
                    }
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: Now.hhmm
                    font.family: Theme.display; font.pixelSize: Theme.font(14); font.weight: Font.DemiBold
                    font.features: { "tnum": 1 }
                    color: Theme.dim
                }
                CaptureAccessControl {shell:win.shell;anchors.verticalCenter:parent.verticalCenter}
                ShelfControl { id:shelf; shell:win.shell; anchors.verticalCenter:parent.verticalCenter }
            }
            // live: header (what state) + waveform
            Row {
                visible: opacity > 0
                opacity: win.mode === "live" ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: Theme.fast } }
                anchors.left: seat.right; anchors.leftMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                spacing: 12
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: Brain.state === "listening" ? "Listening" : Brain.state === "thinking" ? "Working" : "Speaking"
                    font.family: Theme.ui; font.pixelSize: Theme.font(12); font.weight: Font.DemiBold; font.letterSpacing: 0.4
                    color: Brain.state === "thinking" ? Theme.accent2 : Theme.accent
                }
                Wave { anchors.verticalCenter: parent.verticalCenter; bars: 34; height: 22; color: Brain.state === "thinking" ? Theme.accent2 : Theme.accent }
            }
            MouseArea {     // stop him
                visible: win.mode === "live"
                anchors.right: parent.right; anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                width: 30; height: 30
                hoverEnabled: true
                onClicked: Brain.cancel()
                Rectangle { anchors.fill: parent; radius: 15; color: parent.containsMouse ? Theme.a(Theme.neg, 0.25) : Theme.a(Theme.ink, 0.08) }
                Rectangle { anchors.centerIn: parent; width: 10; height: 10; radius: 2; color: Theme.ink }
            }
            // intent: the line
            TextInput {
                id: field
                    Accessible.name:"Search and ask Martin";Accessible.searchEdit:true
                visible: win.intent
                anchors.left: seat.right; anchors.leftMargin: 14
                anchors.right: parent.right; anchors.rightMargin: 16
                anchors.verticalCenter: parent.verticalCenter
                font.family: Theme.ui; font.pixelSize: Theme.font(17)
                color: Theme.ink
                selectionColor: Theme.a(Theme.select, 0.5)
                clip: true
                onTextChanged: { sharedIntent.text=text; results.currentIndex = 0; win.shell.sound("type") }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    visible: !field.text
                    text: "Ask, open, or start a mission…"
                    font: field.font; color: Theme.faint
                }
                Keys.onPressed: e => {
                    if(sharedIntent.handleCategoryKey(e))return
                        const next=sharedIntent.navigationIndex(e,results.currentIndex,sharedIntent.items.length,true);if(next!==null){results.currentIndex=next;return}
                    if (e.key === Qt.Key_Escape) { win.closeIntent(); e.accepted = true }
                    else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) { win.run(results.currentIndex); e.accepted = true }
                }
            }

        }

        // ---------------- live: his words ----------------
        Text {
            id: liveText
            visible: opacity > 0
            opacity: win.mode === "live" ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: Theme.base } }
            anchors.left: parent.left; anchors.leftMargin: 24
            anchors.right: parent.right; anchors.rightMargin: 24
            anchors.bottom: bottomRow.top; anchors.bottomMargin: 2
            text: Brain.line
            wrapMode: Text.WordWrap
            maximumLineCount: 6
            elide: Text.ElideLeft
            font.family: Theme.display; font.pixelSize: Theme.font(19); font.weight: Font.Medium
            lineHeight: 1.18
            color: Theme.ink
        }

        // ---------------- intent: results above the line ----------------
        Brief {
            id: brief
            intentModel:sharedIntent
            visible: win.intent && !win.q
            opacity: visible ? 1 : 0
            anchors.left: parent.left; anchors.right: parent.right
            anchors.bottom: bottomRow.top; anchors.bottomMargin: 6
            anchors.leftMargin: 24; anchors.rightMargin: 24
            shell: win.shell
            onDone: win.closeIntent()
            onAsk: t => { win.closeIntent(); win.shell.sound("ask"); Brain.ask(t) }
        }
        IntentCategories {windowNamespace:"martin-halo";id:searchCategories;intentModel:sharedIntent;visible:win.intent && !!win.q;anchors {left:parent.left;right:parent.right;bottom:bottomRow.top;leftMargin:16;rightMargin:16;bottomMargin:6}}
        ListView {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
            id: results
            visible: win.intent && win.q
            anchors.left: parent.left; anchors.right: parent.right
            anchors.bottom: searchCategories.top
            anchors.bottomMargin:6
            anchors.leftMargin: 10; anchors.rightMargin: 10
            height: Math.min(contentHeight, cap.height - win.restH - 24 - searchCategories.implicitHeight)
            verticalLayoutDirection: ListView.BottomToTop
            interactive: contentHeight > height
            clip: true
            spacing: 2
            model: win.items
            header: IntentFeedback { width:results.width; intentModel:sharedIntent; selectedItem:win.items[results.currentIndex] || null }
            currentIndex: 0
            highlightMoveDuration: 120
            highlight: Rectangle {
                radius: 14
                color: Theme.a(Theme.accent, 0.16)
                border.width: 1; border.color: Theme.a(Theme.accent, 0.35)
            }
            delegate: IntentRow {
                width: results.width
                item: modelData
                current: ListView.isCurrentItem
                onPicked: win.run(index)
                onHovered: results.currentIndex = index
            }
        }
    }

    // ---------------- what the line says at rest ----------------
    readonly property string restLine: {
        if (Brain.waiting.length) return Brain.waiting[0].title + " needs your OK"
        if (Now.ambient) return Now.ambient
        const nx = Now.next.length ? Now.next[0] : null
        if (nx && nx.mins <= 30) return nx.title + (nx.mins <= 1 ? " now" : " in " + nx.mins + " min")
        if (!Brain.online) return "Martin is resting"
        return "Good " + Now.part + "."
    }

    // ---------------- intent: everything one line can do ----------------
    readonly property string q: field.text.trim()
    readonly property bool question: /\?$/.test(q) || q.split(/\s+/).length >= 4
        || /^(martin|hey|what|why|how|who|when|where|can|could|should|please|tell|explain|find|remind|summari[sz]e|play|write|draft|research|plan|book)\b/i.test(q)
    IntentModel { id:sharedIntent; shell:win.shell; presenting:win.intent;selectionView:results }
    Connections { target:sharedIntent; function onDismissRequested(){win.closeIntent()} function onCategoryChanged(){results.currentIndex=0} function onRestoreSelection(index){results.currentIndex=index} }
    readonly property var commands:sharedIntent.commands
    readonly property var items: sharedIntent.items
    function run(i) {
        const it = items[i]
        if (!it) return
        if (sharedIntent.run(it)) win.closeIntent()
    }

    // ---- tell MARTIN where his orb is, so the immersive stage grows out of it ----
    Timer {
        interval: 3000; running: true; repeat: true; triggeredOnStart: true
        onTriggered: {
            const p = seat.mapToItem(null, 0, 0)
            Brain.link.reportAnchor({ kind: "panel", x: (win.screen.width - win.width) / 2 + p.x, y: win.screen.height - win.height + p.y,
                                      w: seat.width, winW: win.screen.width, winH: win.screen.height, edge: "bottom", sphere: 0.54, hud: true })
        }
    }
}
