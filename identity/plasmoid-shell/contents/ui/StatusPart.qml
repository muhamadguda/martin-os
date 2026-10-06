// System and agent status.
//   agent     MARTIN's background work at a glance (activity, not a log nobody opens):
//             jobs running, jobs waiting on you (the one thing that earns colour), and his
//             attention mode (auto / engaged / quiet), one click to cycle (the autonomy dial)
//   gauges    PWR / NET / VOL / CPU as segmented bars (Monolith, Vanguard). Halo and Solace
//             leave those to the tray's own popups: calmer.
import QtQuick
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.private.battery
import org.kde.plasma.networkmanagement as PlasmaNM
import org.kde.ksysguard.sensors as Sensors
import org.kde.plasma.plasma5support as P5Support

Item {
    id: st
    readonly property string th: tk.themeId
    readonly property bool gauges: th === "monolith" || th === "vanguard"
    implicitWidth: root.vertical ? parent.width : body.implicitWidth + 12
    implicitHeight: root.vertical ? body.implicitHeight + 12 : parent.height

    // ---- agent state ----
    readonly property var jobs: root.link ? (root.link.jobs || []) : []
    readonly property int running: jobs.filter(j => j.status === "running" || j.status === "queued").length
    readonly property int waiting: jobs.filter(j => (j.pending || []).length > 0).length
    readonly property string mode: root.link && root.link.attention ? (root.link.attention.mode || "auto") : "auto"
    function cycleMode() {
        if (!root.link) return
        root.sound("toggle")
        root.link.send({ cmd: "attention", mode: mode === "auto" ? "engaged" : mode === "engaged" ? "quiet" : "auto" })
    }

    // ---- system readouts ----
    BatteryControlModel { id: battery }
    PlasmaNM.NetworkStatus { id: net }
    Sensors.Sensor { id: cpu; sensorId: "cpu/all/usage"; updateRateLimit: 2000; enabled: st.gauges }
    property int volume: -1
    property bool muted: false
    P5Support.DataSource {
        id: sh
        engine: "executable"
        connectedSources: []
        onNewData: (source, data) => {
            if (source.indexOf("get-volume") >= 0) {
                const m = /([0-9.]+)/.exec(data.stdout || "")
                if (m) st.volume = Math.round(parseFloat(m[1]) * 100)
                st.muted = (data.stdout || "").indexOf("MUTED") >= 0
            }
            disconnectSource(source)
        }
        function run(cmd) { connectSource(cmd) }
    }
    Timer { interval: 2500; running: st.gauges; repeat: true; triggeredOnStart: true; onTriggered: sh.run("wpctl get-volume @DEFAULT_AUDIO_SINK@") }
    function nudgeVolume(up) {
        sh.run("wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ " + (up ? "5%+" : "5%-"))
        sh.run("wpctl get-volume @DEFAULT_AUDIO_SINK@ #" + Date.now())
    }

    component Gauge: MouseArea {
        id: g
        property string label
        property string readout
        property real value: 0
        property color tint: tk.accent
        property int segs: 5
        signal wheeled(bool up)
        width: root.vertical ? st.width - 12 : col.implicitWidth
        height: col.implicitHeight
        hoverEnabled: true
        onContainsMouseChanged: if (containsMouse) root.sound("hover")
        onPressed: root.sound("press")
        onWheel: w => { root.sound("select"); g.wheeled(w.angleDelta.y > 0) }
        Column {
            id: col
            spacing: 3
            anchors.horizontalCenter: root.vertical ? parent.horizontalCenter : undefined
            Text {
                anchors.horizontalCenter: root.vertical ? parent.horizontalCenter : undefined
                text: root.vertical ? g.label : g.label + "  " + g.readout
                font.family: tk.mono; font.pixelSize: 8; font.letterSpacing: 1.4
                color: g.containsMouse ? tk.ink : tk.dim
            }
            Row {
                anchors.horizontalCenter: root.vertical ? parent.horizontalCenter : undefined
                spacing: st.th === "monolith" ? 2 : 2
                Repeater {
                    model: g.segs
                    Rectangle {
                        width: st.th === "monolith" ? 6 : 5
                        height: st.th === "monolith" ? 6 : 8
                        radius: st.th === "monolith" ? 3 : 0       // Monolith: dots, like its type
                        color: index < Math.round(g.value * g.segs) ? g.tint : tk.a(tk.ink, 0.12)
                        Behavior on color { ColorAnimation { duration: tk.base } }
                    }
                }
            }
        }
    }

    Grid {
        id: body
        anchors.centerIn: parent
        columns: root.vertical ? 1 : -1
        rows: root.vertical ? -1 : 1
        spacing: root.vertical ? 10 : (st.gauges ? 14 : 8)
        horizontalItemAlignment: Grid.AlignHCenter
        verticalItemAlignment: Grid.AlignVCenter

        // ---- MARTIN's work + mode ----
        MouseArea {
            id: agent
            visible: st.gauges || st.running > 0 || st.waiting > 0 || st.mode !== "auto"
            width: agentRow.implicitWidth + 16
            height: root.vertical ? agentRow.implicitHeight + 8 : Math.min(st.height - 8, 30)
            hoverEnabled: true
            onClicked: st.cycleMode()
            Rectangle {
                anchors.fill: parent
                visible: st.th === "halo" || st.th === "solace"
                radius: height / 2
                color: st.waiting > 0 ? tk.a(tk.neu, 0.16) : agent.containsMouse ? tk.a(tk.ink, 0.08) : "transparent"
                border.width: st.waiting > 0 ? 1 : 0
                border.color: tk.a(tk.neu, 0.5)
                Behavior on color { ColorAnimation { duration: tk.base } }
            }
            Grid {
                id: agentRow
                anchors.centerIn: parent
                columns: root.vertical ? 1 : -1
                spacing: 6
                horizontalItemAlignment: Grid.AlignHCenter
                verticalItemAlignment: Grid.AlignVCenter
                Rectangle {    // the agent dot: breathes while he works, amber when he needs you
                    width: 7; height: 7; radius: st.th === "vanguard" ? 0 : 3.5
                    rotation: st.th === "vanguard" ? 45 : 0
                    color: st.waiting > 0 ? tk.neu : st.running > 0 ? tk.accent : st.mode === "quiet" ? tk.faint : tk.a(tk.ink, 0.5)
                    SequentialAnimation on opacity {
                        running: st.running > 0 && st.waiting === 0
                        loops: Animation.Infinite
                        NumberAnimation { to: 0.25; duration: 800; easing.type: Easing.InOutSine }
                        NumberAnimation { to: 1; duration: 800; easing.type: Easing.InOutSine }
                    }
                }
                Text {
                    text: {
                        const up = tk.upper
                        let s = st.waiting > 0 ? (st.waiting + (up ? " WAITING" : " needs you"))
                              : st.running > 0 ? (st.running + (up ? (st.running > 1 ? " JOBS" : " JOB") : (st.running > 1 ? " jobs" : " job")))
                              : st.mode === "quiet" ? (up ? "QUIET" : "Quiet") : st.mode === "engaged" ? (up ? "ENGAGED" : "Listening") : ""
                        return s
                    }
                    visible: text.length > 0
                    font.family: tk.upper ? tk.mono : tk.ui
                    font.pixelSize: tk.upper ? 8 : 11
                    font.letterSpacing: tk.upper ? 1.4 : 0
                    color: st.waiting > 0 ? tk.neu : tk.soft
                }
            }
            PlasmaCore.ToolTipArea {
                anchors.fill: parent
                mainText: (root.link ? root.link.name : "MARTIN") + (st.running ? " is working" : "")
                subText: (st.running ? st.running + " background job" + (st.running > 1 ? "s" : "") + (st.waiting ? ", " + st.waiting + " waiting on you" : "") + ".  " : "")
                         + "Mode: " + st.mode + " (click to change: auto → engaged → quiet)"
                location: Plasmoid.location
            }
        }

        Gauge {
            visible: st.gauges && battery.hasInternalBatteries
            label: "PWR"; readout: battery.percent + (battery.pluggedIn ? "+" : "%")
            value: battery.percent / 100
            tint: battery.percent <= 15 && !battery.pluggedIn ? tk.neg : (st.th === "monolith" ? tk.ink : tk.pos)
            onClicked: sh.run("kcmshell6 kcm_powerdevilprofilesconfig")
        }
        Gauge {
            visible: st.gauges
            label: "NET"; readout: net.connectivity === 4 ? "ON" : net.connectivity >= 2 ? "LTD" : "OFF"
            value: net.connectivity === 4 ? 1 : net.connectivity >= 2 ? 0.5 : 0
            segs: 3
            tint: net.connectivity === 4 ? (st.th === "monolith" ? tk.ink : tk.accent) : tk.neu
            onClicked: sh.run("kcmshell6 kcm_networkmanagement")
        }
        Gauge {
            visible: st.gauges
            label: "VOL"; readout: st.muted ? "M" : (st.volume >= 0 ? st.volume : "-")
            value: st.muted ? 0 : Math.max(0, st.volume) / 100
            tint: st.th === "monolith" ? tk.ink : tk.accent
            onWheeled: up => st.nudgeVolume(up)
            onClicked: { sh.run("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"); sh.run("wpctl get-volume @DEFAULT_AUDIO_SINK@ #m" + Date.now()) }
        }
        Gauge {
            visible: st.gauges
            label: "CPU"; readout: Math.round(cpu.value || 0)
            value: (cpu.value || 0) / 100
            tint: (cpu.value || 0) > 85 ? tk.neg : (st.th === "monolith" ? tk.ink : tk.accent2)
            onClicked: sh.run("plasma-systemmonitor")
        }
    }
}
