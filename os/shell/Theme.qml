pragma Singleton
// The active MARTIN OS theme, live. identity/theme.sh (or the picker) writes
// ~/.config/martin/theme.json; every surface rebinds the moment it changes.
import QtQuick
import Quickshell
import Quickshell.Io
import "services"

Singleton {
    id: th
    property var t: ({})
    readonly property string home: Quickshell.env("HOME")
    readonly property string root: Quickshell.env("MARTIN_ROOT") || home + "/src/martin"
    FileView {
        id: file
        path: th.home + "/.config/martin/os/theme.json"
        watchChanges: true
        onFileChanged: reload()
        onLoaded: { try { th.t = JSON.parse(text()) } catch (e) { console.warn("theme.json:", e) } }
    }
    readonly property var c: t.c || ({})
    function col(k, d) { return c[k] || d }

    readonly property string id: t.id || "halo"
    readonly property string name: t.name || "Halo"
    readonly property string tagline: t.tagline || ""
    readonly property string layout: t.layout || "dock"
    readonly property bool dark: t.dark !== false
    readonly property int thickness: t.thickness || 64
    readonly property int iconSize: t.icon || 40
    readonly property string dir: t.home || ""
    readonly property url frost: dir ? "file://" + dir + "/wallpaper/frost.png" : ""

    readonly property color bg: col("bg", "#10121d")
    readonly property color surface: col("surface", "#161a29")
    readonly property color surface2: col("surface2", "#1e2335")
    readonly property color view: col("view", "#0c0e17")
    readonly property color ink: col("ink", "#eef0fb")
    readonly property color soft: col("soft", "#c4c9de")
    readonly property color dim: col("dim", "#8e95b0")
    readonly property color faint: col("faint", "#5b617a")
    readonly property color accent: col("accent", "#9aaaff")
    readonly property color accent2: col("accent2", "#d3a8ff")
    readonly property color accentInk: col("onAccent", "#0b0e20")
    readonly property color select: col("select", "#4c5de3")
    readonly property color pos: col("pos", "#5fe0a6")
    readonly property color neu: col("neu", "#ffc56b")
    readonly property color neg: col("neg", "#ff7d8c")
    readonly property color line: col("line", "#c8d2ff")
    readonly property color shadow: col("shadow", "#03040c")

    readonly property string ui: t.type ? t.type.ui : "Geist"
    readonly property string display: t.type ? t.type.display : "Geist"
    readonly property string mono: t.type ? t.type.mono : "Geist Mono"
    readonly property bool upper: t.type ? t.type.labelCase === "upper" : false
    readonly property string glyphs: "JetBrainsMono Nerd Font"

    readonly property bool reducedMotion:UiPreferences.reducedMotion
    readonly property real textScale:UiPreferences.textScale
    function font(size){return Math.round(size*textScale)}
    function motion(milliseconds){return reducedMotion ? 0 : milliseconds}
    function timing(key,fallback){const value=t.motion ? t.motion[key] : undefined;return motion(typeof value==="number" && value>=0 ? value : fallback)}
    readonly property int fast:timing("fast",140)
    readonly property int base:timing("base",220)
    readonly property int slow:timing("slow",380)

    // Geometry is independent of typography: uppercase realms can still be rounded.
    function corner(kind, fallback) {
        const value = t.shape ? t.shape[kind] : undefined
        return typeof value === "number" && value >= 0 ? value : fallback
    }

    function a(color, alpha) { return Qt.rgba(color.r, color.g, color.b, alpha) }
    function label(s) { return upper ? String(s).toUpperCase() : s }
}
