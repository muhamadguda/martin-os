// MARTIN OS interaction sounds. Loaded through a Loader by the deck, so if QtMultimedia
// is unavailable the shell simply stays silent. Sounds live next to this file in sfx/.
// Each SoundEffect keeps its WAV decoded in memory: playback starts with no decode delay.
import QtQuick
import QtMultimedia

Item {
    id: sfx
    property real volume: 1.0
    property var last: ({})
    // minimum gap per sound (ms), so sweeping the pointer across a row isn't a buzz
    readonly property var gap: ({ hover: 45, type: 30, select: 35, focus: 120, "window-open": 250, "window-close": 250 })

    function play(name) {
        const e = bank[name]
        if (!e) return
        const now = Date.now()
        if (now - (last[name] || 0) < (gap[name] || 0)) return
        last[name] = now
        if (e.playing) e.stop()
        e.play()
    }

    property var bank: ({})
    Instantiator {
        model: ["hover", "select", "type", "press", "toggle", "open", "close", "launch", "ask",
                "window-open", "window-close", "focus"]
        delegate: SoundEffect {
            required property string modelData
            source: Qt.resolvedUrl("sfx/" + modelData + ".wav")
            volume: sfx.volume
        }
        onObjectAdded: (i, o) => { sfx.bank[o.modelData] = o }
    }
}
