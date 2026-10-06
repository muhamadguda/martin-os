// MARTIN in one line. The OS speaks in sentences, not badges.
//   Solace    serif italic: "Morning, guda. Quiet out there still." -> what he heard, what he
//             is doing, what he says, live, then back to calm
//   Vanguard  a callsign: MARTIN // NOMINAL -> LISTENING / the tool he is running / TX
import QtQuick
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore

MouseArea {
    id: sen
    readonly property bool cockpit: tk.themeId === "vanguard"
    readonly property var ml: root.link
    readonly property string st: root.mState
    readonly property string line: {
        if (!ml || !ml.online) return cockpit ? "LINK DOWN" : "Resting. I'll be back in a moment."
        if (st === "listening") return ml.partial ? "“" + ml.partial + "”" : (cockpit ? "LISTENING" : "I'm listening…")
        if (st === "thinking") return ml.activity || (cockpit ? "PROCESSING" : "Thinking it through…")
        if (st === "speaking") return ml.spoken >= 0 ? ml.reply.slice(0, ml.spoken) : ml.reply
        if (cockpit) return "NOMINAL"
        return ml.greeting || greeting()
    }
    function greeting() {
        const h = root.now.getHours()
        return h < 5 ? "Late night. I'm here if you need me." : h < 12 ? "Good morning." : h < 18 ? "Good afternoon." : "Good evening."
    }
    implicitWidth: cockpit ? 300 : 280
    implicitHeight: parent.height
    hoverEnabled: true
    onClicked: { root.sound("ask"); if (ml) ml.listen() }

    Row {
        anchors.fill: parent
        anchors.leftMargin: sen.cockpit ? 6 : 2
        spacing: 8
        Text {
            visible: sen.cockpit
            anchors.verticalCenter: parent.verticalCenter
            text: (sen.ml ? sen.ml.name : "MARTIN").toUpperCase() + "  //"
            font.family: tk.display; font.pixelSize: 12; font.letterSpacing: 2
            color: tk.accent
        }
        Text {
            id: t
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width - (sen.cockpit ? 110 : 4)
            text: sen.cockpit ? sen.line.toUpperCase() : sen.line
            elide: sen.st === "speaking" ? Text.ElideLeft : Text.ElideRight
            maximumLineCount: 1
            font.family: sen.cockpit ? tk.mono : tk.display
            font.italic: !sen.cockpit && sen.st === "idle"
            font.pixelSize: sen.cockpit ? 10 : 14
            font.letterSpacing: sen.cockpit ? 1.4 : 0
            color: sen.cockpit ? (sen.st === "idle" ? tk.dim : tk.ink) : (sen.st === "idle" ? tk.soft : tk.ink)
            Behavior on color { ColorAnimation { duration: tk.base } }
            // each new line arrives softly (not on every streamed character while speaking)
            property string settled: sen.st
            onSettledChanged: fade.restart()
            SequentialAnimation {
                id: fade
                NumberAnimation { target: t; property: "opacity"; to: 0.25; duration: tk.fast }
                NumberAnimation { target: t; property: "opacity"; to: 1; duration: tk.base }
            }
        }
    }
    PlasmaCore.ToolTipArea {
        anchors.fill: parent
        mainText: sen.ml ? sen.ml.name : "MARTIN"
        subText: "Click to talk"
        location: Plasmoid.location
    }
}
