// MARTIN orb. Drop in anywhere; set `state` and feed `level` (0..1).
//   state: "idle" | "listening" | "thinking" | "speaking" | "error" | "offline"
// Every visual quantity eases between states, so changes feel like the orb
// breathing into a new mood rather than switching.

import QtQuick

Item {
    id: orb

    property bool reducedMotion:false
    onReducedMotionChanged:if(reducedMotion){clock=0;spinAngle=0;smoothLevel=0}
    property string mode: "idle"
    property real level: 0            // raw audio level; smoothed below
    property bool showHud: true
    property bool showBars: false     // equalizer ring (off by request; sphere + glow still react to sound)
    property real sphereScale: 0.46   // sphere radius as a fraction of half the short side
    // Optional realm tokens. Empty keeps the original identity in older consumers.
    property var themeColors: ({})
    property string shaderSource: Qt.resolvedUrl("orb.frag.qsb")

    implicitWidth: 240
    implicitHeight: 240

    // ---- palettes ------------------------------------------------------------
    // A, B = body gradient, C = filaments/highlights, G = rim + halo.
    readonly property var palettes: ({
        idle:      { a: "#0b1030", b: "#1d3b8f", c: "#56d8ff", g: "#3aa0ff", energy: 0.35, hud: 0.55, bars: 0.35, glow: 0.8,  sweep: 0 },
        listening: { a: "#04253a", b: "#0e7490", c: "#a5f3fc", g: "#22d3ee", energy: 0.85, hud: 0.9,  bars: 1.0,  glow: 1.1,  sweep: 0 },
        thinking:  { a: "#1a0b3d", b: "#5b21b6", c: "#f0abfc", g: "#a855f7", energy: 1.6,  hud: 1.0,  bars: 0.25, glow: 1.0,  sweep: 1 },
        speaking:  { a: "#071a3a", b: "#1d4ed8", c: "#9fd8ff", g: "#60a5fa", energy: 0.95, hud: 0.8,  bars: 1.0,  glow: 1.15, sweep: 0 },
        error:     { a: "#2a0710", b: "#9f1239", c: "#fecdd3", g: "#fb7185", energy: 0.6,  hud: 0.6,  bars: 0.3,  glow: 0.9,  sweep: 0 },
        offline:   { a: "#101216", b: "#2a2f3a", c: "#6b7280", g: "#4b5563", energy: 0.15, hud: 0.25, bars: 0.0,  glow: 0.35, sweep: 0 }
    })
    readonly property var pal: {
        const base = palettes[mode] || palettes.idle
        if (!themeColors.accent || mode === "offline") return base
        const primary = themeColors.accent
        const secondary = themeColors.accent2 || primary
        const signal = mode === "error" ? (themeColors.neg || "#fb7185") : mode === "thinking" ? secondary : primary
        return Object.assign({}, base, {
            a: themeColors.view || themeColors.bg || base.a,
            b: Qt.darker(signal, mode === "speaking" ? 1.5 : 2.4),
            c: Qt.lighter(mode === "listening" ? primary : signal, 1.35),
            g: signal
        })
    }

    // ---- eased state -----------------------------------------------------------
    property color cA: pal.a
    property color cB: pal.b
    property color cC: pal.c
    property color cG: pal.g
    property real energy: pal.energy
    property real hudAmount: showHud ? pal.hud : 0
    property real hudFactor: 1        // extra multiplier (the morph fades the HUD in/out)
    property real barAmount: showBars ? pal.bars : 0
    property real glowAmount: pal.glow
    property real sweepAmount: pal.sweep
    Behavior on cA { ColorAnimation { duration: orb.reducedMotion ? 0 : 700; easing.type: Easing.InOutSine } }
    Behavior on cB { ColorAnimation { duration: orb.reducedMotion ? 0 : 700; easing.type: Easing.InOutSine } }
    Behavior on cC { ColorAnimation { duration: orb.reducedMotion ? 0 : 700; easing.type: Easing.InOutSine } }
    Behavior on cG { ColorAnimation { duration: orb.reducedMotion ? 0 : 700; easing.type: Easing.InOutSine } }
    Behavior on energy { NumberAnimation { duration: orb.reducedMotion ? 0 : 900; easing.type: Easing.InOutSine } }
    Behavior on hudAmount { NumberAnimation { duration: orb.reducedMotion ? 0 : 600; easing.type: Easing.InOutSine } }
    Behavior on barAmount { NumberAnimation { duration: orb.reducedMotion ? 0 : 500; easing.type: Easing.InOutSine } }
    Behavior on glowAmount { NumberAnimation { duration: orb.reducedMotion ? 0 : 700; easing.type: Easing.InOutSine } }
    Behavior on sweepAmount { NumberAnimation { duration: orb.reducedMotion ? 0 : 500; easing.type: Easing.InOutSine } }

    // Level: fast attack, slow release, like a VU meter. Idle gets a gentle
    // synthetic pulse so the orb never looks dead.
    property real smoothLevel: 0
    property real clock: 0
    property real spinAngle: 0

    FrameAnimation {
        running: orb.visible && !orb.reducedMotion
        onTriggered: {
            var dt = Math.min(frameTime, 0.05)
            // Wall-clock time (wrapping every 30 min to keep shader precision), so every
            // orb on screen, in any process, shows the same plasma at the same instant.
            // That makes the widget <-> fullscreen hand-off seamless.
            orb.clock = (Date.now() % 1800000) / 1000
            var target = Math.max(0, Math.min(1, orb.level))
            if (orb.mode === "idle") target = Math.max(target, 0.06 + 0.05 * Math.sin(orb.clock * 1.1))
            if (orb.mode === "thinking") target = Math.max(target, 0.18 + 0.08 * Math.sin(orb.clock * 3.0))
            var k = target > orb.smoothLevel ? 1 - Math.exp(-dt * 22) : 1 - Math.exp(-dt * 5)
            orb.smoothLevel += (target - orb.smoothLevel) * k
            orb.spinAngle = orb.clock * 0.12
        }
    }

    ShaderEffect {
        id: fx
        anchors.fill: parent
        blending: true
        fragmentShader: orb.shaderSource

        property real time: orb.clock
        property real level: orb.smoothLevel
        property real energy: orb.energy
        property real radius: orb.sphereScale
        property real aspect: width / Math.max(1, height)
        property real hud: orb.hudAmount * orb.hudFactor
        property real spin: orb.spinAngle
        property real sweep: orb.sweepAmount
        property real bars: orb.barAmount
        property real glow: orb.glowAmount
        property color colorA: orb.cA
        property color colorB: orb.cB
        property color colorC: orb.cC
        property color glowColor: orb.cG
    }
}
