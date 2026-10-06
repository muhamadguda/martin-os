// The theme's time readout.
//   Halo      Geist semibold, the date in a quieter weight below
//   Monolith  dot-matrix hours over minutes (Doto), a mono date: a departure board
//   Solace    Fraunces serif, the weekday in italic: time as a sentence, not a number
//   Vanguard  Share Tech Mono with amber seconds and a mission-day counter
import QtQuick
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore

MouseArea {
    id: clock
    readonly property date now: root.now
    readonly property string hh: root.pad(now.getHours())
    readonly property string mm: root.pad(now.getMinutes())
    readonly property string th: tk.themeId
    implicitWidth: root.vertical ? parent.width : face.implicitWidth + (th === "vanguard" ? 28 : 20)
    implicitHeight: root.vertical ? face.implicitHeight + 18 : parent.height
    hoverEnabled: true
    onClicked: { root.sound("press"); calendarCmd.run() }
    QtObject {
        id: calendarCmd
        function run() { Qt.openUrlExternally("calendar:/") }
    }

    Loader {
        id: face
        anchors.centerIn: parent
        sourceComponent: th === "monolith" ? board : th === "solace" ? serif : th === "vanguard" ? mission : glass
    }

    Component {
        id: glass
        Column {
            spacing: 0
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: clock.hh + ":" + clock.mm
                font.family: tk.display; font.pixelSize: 17; font.weight: Font.DemiBold
                font.features: { "tnum": 1 }
                color: tk.ink
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Qt.formatDate(clock.now, "ddd d MMM")
                font.family: tk.ui; font.pixelSize: 10
                color: tk.dim
            }
        }
    }
    Component {
        id: board
        Column {
            spacing: -4
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: clock.hh
                font.family: tk.display; font.pixelSize: 30; font.weight: Font.Black
                color: tk.ink
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: clock.mm
                font.family: tk.display; font.pixelSize: 30; font.weight: Font.Black
                color: tk.ink
            }
            Item { width: 1; height: 8 }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Qt.formatDate(clock.now, "ddd").toUpperCase()
                font.family: tk.mono; font.pixelSize: 9; font.letterSpacing: 1.5
                color: tk.dim
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Qt.formatDate(clock.now, "dd.MM")
                font.family: tk.mono; font.pixelSize: 9; font.letterSpacing: 1
                color: tk.dim
            }
        }
    }
    Component {
        id: serif
        Row {
            spacing: 8
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: clock.now.getHours() + ":" + clock.mm
                font.family: tk.display; font.pixelSize: 22; font.weight: Font.Normal
                font.features: { "lnum": 1 }
                color: tk.ink
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                anchors.verticalCenterOffset: 1
                text: Qt.formatDate(clock.now, "dddd")
                font.family: tk.display; font.italic: true; font.pixelSize: 13
                color: tk.dim
            }
        }
    }
    Component {
        id: mission
        Column {
            spacing: 1
            Row {
                anchors.right: parent.right
                spacing: 3
                Text {
                    text: clock.hh + ":" + clock.mm
                    font.family: tk.display; font.pixelSize: 22
                    color: tk.ink
                }
                Text {
                    anchors.baseline: parent.children[0].baseline
                    text: root.pad(clock.now.getSeconds())
                    font.family: tk.display; font.pixelSize: 11
                    color: tk.accent
                }
            }
            Text {
                anchors.right: parent.right
                text: {
                    const d = clock.now, start = new Date(d.getFullYear(), 0, 0)
                    const doy = Math.floor((d - start) / 86400000)
                    return Qt.formatDate(d, "ddd").toUpperCase() + "  ·  DAY " + (doy < 100 ? "0" : "") + doy
                }
                font.family: tk.mono; font.pixelSize: 8; font.letterSpacing: 1.8
                color: tk.dim
            }
        }
    }
    PlasmaCore.ToolTipArea {
        anchors.fill: parent
        mainText: Qt.formatDate(clock.now, "dddd d MMMM yyyy")
        subText: Qt.formatTime(clock.now, "hh:mm:ss")
        location: Plasmoid.location
    }
}
