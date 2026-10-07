// What your agents just did, and what they need from you, as cards that slide in.
//   decisions  a job waiting on you: stays until you Approve / Deny (never auto-dismissed)
//   events     done / made / heads-up: a few seconds, then they settle into the Now sheet
import QtQuick
import Quickshell
import ".."
import "../services"

Column {
    id: ac
    property var shell
    property real screenW: 1536
    property real screenH: 864
    property real originX: 0
    property real originY: 0
    visible: !shell || (!shell.agentWorkOpen && !shell.notificationsOpen && !shell.readingOpen && !shell.resourceOpen && !shell.parametersOpen && !shell.resultsOpen && !shell.memoryOpen && !shell.routinesOpen && !shell.bundlesOpen && !shell.pocketsOpen && !shell.peekOpen && !shell.shelfOpen && !shell.mapOpen && !shell.displaysOpen)
    spacing: 10

    // transient events
    property var shown: []
    Connections {
        target: Stream
        function onLatestChanged() {
            const e = Stream.latest
            if (!e || e.kind === "talk") return
            ac.shown = ac.shown.concat([e]).slice(-3)
            ac.shell.sound(e.kind === "alert" ? "ask" : "window-open")
            expire.restart()
        }
    }
    Connections {
        target: Notifs
        function onLatestChanged() {
            const e = Notifs.latest
            if (!e || Notifs.quiet) return
            ac.shown = ac.shown.filter(item=>item.kind!=="notify" || item.appKey!==e.appKey).concat([e]).slice(-3)
            ac.shell.sound("focus")
            expire.restart()
        }
    }
    Timer { id: expire; interval: 7000; onTriggered: { ac.shown = ac.shown.slice(1); if (ac.shown.length) restart() } }

    Repeater {
        model: Brain.decisions
        delegate: Card {
            title: modelData.job.title || "A job"
            body: modelData.item.text || "Needs your decision"
            tone: Theme.neu
            glyph: "\u{F0026}"
            actions: modelData.item.kind === "approval" ? [["Approve", () => Brain.approve(modelData.job, true, modelData.item)], ["Deny", () => Brain.approve(modelData.job, false, modelData.item)]] : [["Answer", () => ac.shell.openWork(modelData.job.id)]]
        }
    }
    Repeater {
        model: ac.shown
        delegate: Card {
            title: modelData.kind==="notify" ? modelData.app+" · "+modelData.title : modelData.title
            body: modelData.body
            tone: modelData.kind === "fail" ? Theme.neg : modelData.kind === "alert" ? Theme.accent2 : modelData.kind === "done" ? Theme.pos : Theme.accent
            glyph: modelData.kind === "notify" ? "\u{F009A}" : modelData.kind === "done" ? "\u{F012C}" : modelData.kind === "made" ? "\u{F0219}" : modelData.kind === "alert" ? "\u{F009A}" : modelData.kind === "fail" ? "\u{F0159}" : "\u{F0E1E}"
            actions: modelData.kind === "made" ? [["Open", () => Brain.showArtifact(modelData.ref)]]
                   : modelData.kind === "notify" ? Notifs.actionsFor(modelData.key).slice(0,2).map(a=>[a.text,()=>Notifs.invoke(modelData.key,a.id)]).concat([["History",()=>ac.shell.openNotifications()]]) : []
        }
    }

    component Card: Item {
        id: card
        property string title
        property string body
        property color tone: Theme.accent
        property string glyph: ""
        property var actions: []
        width: ac.width
        height: col.implicitHeight + 26
        // slide in from the right
        property real slide: 1
        Component.onCompleted: slideIn.start()
        NumberAnimation { id: slideIn; target: card; property: "slide"; from: 1; to: 0; duration: Theme.slow; easing.type: Easing.OutQuint }
        transform: Translate { x: card.slide * 60 }
        opacity: 1 - card.slide
        Glass {
            anchors.fill: parent
            radius: Theme.id === "monolith" ? 0 : Theme.id === "vanguard" ? 3 : 18
            sx: ac.originX; sy: ac.originY + card.y
            screenW: ac.screenW; screenH: ac.screenH
            glow: card.tone; glowAmount: 0.35
        }
        Row {
            x: 14; y: 13
            spacing: 12
            Rectangle {
                width: 30; height: 30
                radius: Theme.id === "monolith" ? 0 : 10
                color: Theme.a(card.tone, 0.18)
                Text { anchors.centerIn: parent; text: card.glyph; font.family: Theme.glyphs; font.pixelSize: Theme.font(15); color: card.tone }
            }
            Column {
                id: col
                width: card.width - 70
                spacing: 3
                Text { width: parent.width; text: card.title; elide: Text.ElideRight; font.family: Theme.ui; font.pixelSize: Theme.font(13); font.weight: Font.DemiBold; color: Theme.ink }
                Text { width: parent.width; text: card.body; textFormat:Text.PlainText; wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight; font.family: Theme.ui; font.pixelSize: Theme.font(12); color: Theme.soft }
                Row {
                    visible: card.actions.length > 0
                    spacing: 8
                    topPadding: 6
                    Repeater {
                        model: card.actions
                        MouseArea {
                            width: at.implicitWidth + 24; height: 28
                            hoverEnabled: true
                            onClicked: { ac.shell.sound("press"); modelData[1]() }
                            Rectangle {
                                anchors.fill: parent
                                radius: Theme.id === "monolith" ? 0 : 14
                                color: index === 0 ? (parent.containsMouse ? Qt.lighter(card.tone, 1.1) : card.tone) : parent.containsMouse ? Theme.a(Theme.ink, 0.14) : Theme.a(Theme.ink, 0.07)
                            }
                            Text { id: at; anchors.centerIn: parent; text: modelData[0]; font.family: Theme.ui; font.pixelSize: Theme.font(12); font.weight: Font.DemiBold; color: index === 0 ? Theme.accentInk : Theme.ink }
                        }
                    }
                }
            }
        }
    }
}
