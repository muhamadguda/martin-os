//@ pragma UseQApplication
/*
    MARTIN Shell: the raw desktop shell of MARTIN OS (Quickshell, layer-shell, KWin).

    One process draws every themed surface: the bar of the active theme on each screen
    (Halo dock, Monolith rail, Solace pill, Vanguard cockpit), the command center, the
    control center and the theme picker. The theme comes from ~/.config/martin/theme.json
    (Theme.qml) and restyles everything live.

    Run:  quickshell -p ~/src/martin/shell      (martin-shell.service does this)
*/
import QtQuick
import QtMultimedia
import Quickshell
import Quickshell.Io
import "martin"
import "halo"

ShellRoot {
    id: sh

    // ---- MARTIN ---------------------------------------------------------------------------
    MartinLink { id: martinLink }
    readonly property alias link: martinLink

    // ---- pinned apps (survive theme switches) ---------------------------------------------
    property var launchers: []
    property bool launchersLoaded: false
    FileView {
        id: dockFile
        path: Quickshell.env("HOME") + "/.config/martin/dock.json"
        onLoaded: { try { sh.launchers = JSON.parse(text()).launchers || [] } catch (e) { } sh.launchersLoaded = true }
        onLoadFailed: { sh.launchersLoaded = true; sh.launchers = ["applications:systemsettings.desktop", "preferred://filemanager", "preferred://browser",
                                         "applications:org.kde.konsole.desktop", "applications:com.visualstudio.code.desktop"] }
    }
    function saveLaunchers(list) {
        if (!launchersLoaded) return          // never overwrite the saved pins with the empty startup list
        const l = Array.from(list)
        if (JSON.stringify(l) === JSON.stringify(launchers)) return
        launchers = l
        dockFile.setText(JSON.stringify({ launchers: l }, null, 1))
    }

    // ---- sound: the theme's own set (identity/themes/<id>/sounds/ui) ------------------------
    property var bank: ({})
    property var last: ({})
    readonly property var gaps: ({ hover: 45, type: 30, select: 35, focus: 120, "window-open": 250, "window-close": 250 })
    Instantiator {
        model: Theme.dir ? ["hover", "select", "type", "press", "toggle", "open", "close", "launch", "ask", "window-open", "window-close", "focus"] : []
        delegate: SoundEffect {
            required property string modelData
            source: "file://" + Theme.dir + "/sounds/ui/" + modelData + ".wav"
            volume: 1.0
        }
        onObjectAdded: (i, o) => { sh.bank[o.modelData] = o }
    }
    function sound(name) {
        const e = bank[name]
        if (!e) return
        const t = Date.now()
        if (t - (last[name] || 0) < (gaps[name] || 0)) return
        last[name] = t
        if (e.playing) e.stop()
        e.play()
    }

    // ---- surfaces ---------------------------------------------------------------------------
    function toggleCommandCenter(screen) { commandCenter.toggle(screen) }
    function toggleControlCenter(screen) { controlCenter.toggle(screen) }
    function openTaskMenu(item, model, idx, launcher, windows, url) { taskMenu.open(item, model, idx, launcher, windows, url) }

    Variants {
        model: Quickshell.screens
        delegate: Component {
            Loader {
                id: bar
                required property var modelData
                active: Theme.layout === "dock"
                sourceComponent: Dock { modelData: bar.modelData; shell: sh }
            }
        }
    }

    TaskMenu { id: taskMenu; shell: sh }
    CommandCenter { id: commandCenter; shell: sh }
    ControlCenter { id: controlCenter; shell: sh }

    IpcHandler {      // qs ipc call shell <fn>   (hotkeys, the CLI, the picker)
        target: "shell"
        function commandCenter(): void { commandCenter.toggle(null) }
        function controlCenter(): void { controlCenter.toggle(null) }
    }
}
