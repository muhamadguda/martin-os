// The brief: what the intent line shows before you type. Not a menu: the moment.
//   greeting + MARTIN's read of it · missions to continue · what needs you / what he made
//   · quick asks · your frequent apps as a quiet row of icons
import QtQuick
import Quickshell
import Quickshell.Widgets
import ".."
import "../common"
import "../services"

Column {
    id: br
    property var shell
    required property var intentModel
    signal done()
    signal ask(string text)
    spacing: 18
    IntentFeedback { width:br.width; visible:!!br.intentModel.message; intentModel:br.intentModel }
    Flow {
        width: br.width; spacing: 12
        Repeater {
            model: br.intentModel.paths
            MouseArea {
                id: path
                required property var modelData
                width: pathLabel.implicitWidth; height: 34
                hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                Accessible.role: Accessible.Button; Accessible.name: modelData.title+". "+modelData.sub
                Accessible.onPressAction: { if (br.intentModel.run(path.modelData)) br.done() }
                onClicked: { if (br.intentModel.run(path.modelData)) br.done() }
                Text { id: pathLabel; anchors.verticalCenter: parent.verticalCenter; text: path.modelData.title; font.family: Theme.ui; font.pixelSize: Theme.font(13); color: Theme.accent; font.underline: path.containsMouse }
            }
        }
    }
    Text {
        width:br.width; visible:!!text
        text:br.intentModel.paths.filter(item=>item.contextSource && item.contextSource!=="current mission").map(item=>item.sub).join(" · ")
        wrapMode:Text.WordWrap;maximumLineCount:2;elide:Text.ElideRight
        font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.dim
        Accessible.role:Accessible.StaticText
    }
    // stagger in
    property real t: 0
    onVisibleChanged: if (visible) { t = 0; rise.restart() }
    NumberAnimation { id: rise; target: br; property: "t"; from: 0; to: 1; duration: Theme.slow; easing.type: Easing.OutQuint }

    Column {
        spacing: 4
        opacity: br.t; transform: Translate { y: (1 - br.t) * 10 }
        Text {
            text: "Good " + Now.part + "."
            font.family: Theme.display; font.pixelSize: Theme.font(28); font.weight: Font.DemiBold; font.letterSpacing: -0.6
            color: Theme.ink
        }
        Text {
            width: br.width
            wrapMode: Text.WordWrap
            text: {
                const bits = []
                if (Brain.waiting.length) bits.push(Brain.waiting.length + (Brain.waiting.length > 1 ? " things need" : " thing needs") + " your OK")
                if (Brain.jobs.length) bits.push(Brain.name + " is working on " + Brain.jobs.length + (Brain.jobs.length > 1 ? " jobs" : " job"))
                const nx = Now.next.length ? Now.next[0] : null
                if (nx) bits.push("next: " + nx.title + " at " + nx.at)
                if (Now.ambient) bits.push(Now.ambient)
                return bits.length ? bits.join(" · ") : "All quiet. Ask anything, open anything, or begin something new."
            }
            font.family: Theme.ui; font.pixelSize: Theme.font(13)
            color: Theme.soft
        }
    }

    // continue: missions
    Column {
        spacing: 8
        opacity: Math.max(0, br.t * 1.4 - 0.2); transform: Translate { y: (1 - br.t) * 16 }
        Text { text: "Continue"; font.family: Theme.ui; font.pixelSize: Theme.font(11); font.weight: Font.DemiBold; font.letterSpacing: 0.4; color: Theme.dim }
        Row {
            spacing: 8
            Repeater {
                model: Missions.list.slice(0, 4)
                MouseArea {
                    id: mc
                    readonly property var wins: Missions.windowsOf(modelData)
                    width: mrow.implicitWidth + 24; height: 40
                    hoverEnabled: true
                    onClicked: { br.shell.sound("focus"); Missions.resume(modelData); br.done() }
                    Rectangle {
                        anchors.fill: parent; radius: 20
                        color: mc.containsMouse ? Theme.a(Theme.ink, 0.12) : Theme.a(Theme.ink, 0.06)
                        border.width: 1; border.color: modelData === Missions.current ? Theme.a(Theme.accent, 0.6) : Qt.rgba(1, 1, 1, 0.08)
                        Behavior on color { ColorAnimation { duration: Theme.fast } }
                    }
                    Row {
                        id: mrow
                        anchors.centerIn: parent; spacing: 8
                        Text { anchors.verticalCenter: parent.verticalCenter; text: Missions.label(modelData); font.family: Theme.ui; font.pixelSize: Theme.font(13); font.weight: Font.Medium; color: Theme.ink }
                        Repeater { model: mc.wins.slice(0, 3); IconImage { anchors.verticalCenter: parent.verticalCenter; implicitSize: 16; source: Apps.iconFor(modelData.wayland ? modelData.wayland.appId : "") } }
                    }
                }
            }
            MouseArea {
                width: 40; height: 40
                hoverEnabled: true
                onClicked: { br.done(); br.shell.openMissions() }
                Rectangle { anchors.fill: parent; radius: 20; color: "transparent"; border.width: 1; border.color: parent.containsMouse ? Theme.accent : Qt.rgba(1, 1, 1, 0.18) }
                Text { anchors.centerIn: parent; text: "+"; font.family: Theme.ui; font.pixelSize: Theme.font(20); font.weight: Font.Light; color: Theme.accent }
            }
        }
    }

    // what he made / what needs you
    Column {
        spacing: 8
        visible: made.length > 0
        readonly property var made: Stream.events.filter(e => e.kind === "made").slice(-3).reverse()
        opacity: Math.max(0, br.t * 1.6 - 0.4)
        Text { text: "Made for you"; font.family: Theme.ui; font.pixelSize: Theme.font(11); font.weight: Font.DemiBold; font.letterSpacing: 0.4; color: Theme.dim }
        Row {
            spacing: 8
            Repeater {
                model: parent.parent.made
                MouseArea {
                    width: Math.min(230, at.implicitWidth + 44); height: 40
                    hoverEnabled: true
                    onClicked: { Brain.showArtifact(modelData.ref); br.done() }
                    Rectangle { anchors.fill: parent; radius: 14; color: parent.containsMouse ? Theme.a(Theme.accent, 0.22) : Theme.a(Theme.accent, 0.12) }
                    Text { x: 12; anchors.verticalCenter: parent.verticalCenter; text: "\u{F0219}"; font.family: Theme.glyphs; font.pixelSize: Theme.font(14); color: Theme.accent }
                    Text { id: at; x: 32; width: parent.width - 42; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight; text: modelData.title; font.family: Theme.ui; font.pixelSize: Theme.font(12); color: Theme.ink }
                }
            }
        }
    }

    // quick asks
    Flow {
        width: br.width
        spacing: 8
        opacity: Math.max(0, br.t * 1.8 - 0.6)
        Repeater {
            model: ["What's on my plate today?", "Summarise my inbox", "Play something I'd like", "Plan my afternoon", "What did I miss?"]
            MouseArea {
                width: qt.implicitWidth + 26; height: 34
                hoverEnabled: true
                onClicked: br.ask(modelData)
                Rectangle {
                    anchors.fill: parent; radius: 17
                    color: parent.containsMouse ? Theme.a(Theme.accent2, 0.26) : Theme.a(Theme.accent2, 0.12)
                    Behavior on color { ColorAnimation { duration: Theme.fast } }
                }
                Text { id: qt; anchors.centerIn: parent; text: modelData; font.family: Theme.ui; font.pixelSize: Theme.font(12); color: Theme.ink }
            }
        }
    }

    // frequent apps: a quiet row
    Row {
        spacing: 6
        opacity: Math.max(0, br.t * 2 - 0.8)
        Repeater {
            model: Apps.frequent
            MouseArea {
                id: fa
                width: 44; height: 44
                hoverEnabled: true
                onClicked: { const app=modelData; br.shell.sound("launch"); br.done(); Apps.launch(app) }
                Rectangle { anchors.fill: parent; radius: 12; color: fa.containsMouse ? Theme.a(Theme.ink, 0.10) : "transparent"; Behavior on color { ColorAnimation { duration: Theme.fast } } }
                IconImage { anchors.centerIn: parent; implicitSize: 30; source: Quickshell.iconPath(modelData.icon, "application-x-executable") }
                GlassTip { text: modelData.name; shown: fa.containsMouse; anchors.horizontalCenter: parent.horizontalCenter; y: -height - 6 }
            }
        }
    }
}
