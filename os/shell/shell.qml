//@ pragma UseQApplication
/*
    MARTIN OS: the experience layer of the MARTIN OS session (Hyprland is only the engine).

    There is no taskbar, tray, start menu or desktop here. There is:
      intent     one line (Super+Space, or the orb): ask MARTIN, open, go, begin, command
      missions   goals as places (Super+Tab); each holds its windows and its story
      now        the present (Super+N): time, what's next, today, the few controls you need
      stream     what your agents did and what they need from you, as cards; decisions wait
      the light  the wallpaper is alive with MARTIN: it rises when he listens and speaks

    Four experiences (Super+T picks, live): Halo (conversation), Monolith (the day as a
    spine), Solace (calm), Vanguard (operator deck). Theme.qml reads the active one.
*/
import QtQuick
import QtMultimedia
import Quickshell
import Quickshell.Io
import "common"
import "services"
import "halo"
import "monolith"
import "solace"
import "vanguard"

ShellRoot {
    id: sh

    // ---- sound: the experience's own set ---------------------------------------------------
    property var bank: ({})
    property var last: ({})
    readonly property var gaps: ({ hover: 45, type: 30, select: 35, focus: 120, "window-open": 250, "window-close": 250 })
    Instantiator {
        model: Theme.dir ? ["hover", "select", "type", "press", "toggle", "open", "close", "launch", "ask", "window-open", "window-close", "focus"] : []
        delegate: SoundEffect { required property string modelData; source: "file://" + Theme.dir + "/sounds/ui/" + modelData + ".wav" }
        onObjectAdded: (i, o) => { sh.bank[o.modelData] = o }
    }
    function sound(name) {
        const e = bank[name]; if (!e) return
        const t = Date.now(); if (t - (last[name] || 0) < (gaps[name] || 0)) return
        last[name] = t; if (e.playing) e.stop(); e.play()
    }

    // ---- verbs every experience shares ------------------------------------------------------
    signal intentRequested()
    signal intentDismissed()
    function openIntent() { missions.open = false; now.open = false; picker.open = false; intentRequested() }
    // one view at a time
    function openMissions() { intentDismissed(); now.open = false; picker.open = false; missions.toggle() }
    function openNow() { intentDismissed(); missions.open = false; picker.open = false; now.toggle() }
    function openPicker() { intentDismissed(); missions.open = false; now.open = false; picker.toggle() }
    function lock() { Quickshell.execDetached(["loginctl", "lock-session"]) }

    Variants {
        model: Quickshell.screens
        delegate: Component {
            Scope {
                id: perScreen
                required property var modelData
                Wallpaper { modelData: perScreen.modelData }
                LazyLoader {
                    active: Theme.id === "halo"
                    Scope {
                        Halo {
                            id: halo
                            modelData: perScreen.modelData
                            shell: sh
                            Connections { target: sh; function onIntentRequested() { halo.intent ? halo.closeIntent() : halo.openIntent() } function onIntentDismissed() { halo.closeIntent() } }
                        }
                        Corners { screen: perScreen.modelData; shell: sh }
                    }
                }
                LazyLoader {
                    active: Theme.id === "monolith"
                    Scope {
                        Spine { id: spine; modelData: perScreen.modelData; shell: sh
                                Connections { target: sh; function onIntentRequested() { spine.openIntent() } function onIntentDismissed() { spine.closeIntent() } } }
                        Subtitle { modelData: perScreen.modelData }
                        Corners { screen: perScreen.modelData; shell: sh; missionChip: false; nowChip: false }
                    }
                }
                LazyLoader {
                    active: Theme.id === "solace"
                    Calm { id: calm; screen: perScreen.modelData; shell: sh
                           Connections { target: sh; function onIntentRequested() { calm.openIntent() } function onIntentDismissed() { calm.closeIntent() } } }
                }
                LazyLoader {
                    active: Theme.id === "vanguard"
                    Deck { id: deck; screen: perScreen.modelData; shell: sh
                           Connections { target: sh; function onIntentRequested() { deck.openIntent() } function onIntentDismissed() { deck.closeIntent() } } }
                }
            }
        }
    }

    MissionsView { id: missions; shell: sh }
    NowSheet { id: now; shell: sh }
    Picker { id: picker; shell: sh }

    IpcHandler {      // qs -p ~/src/martin/os/shell ipc call shell <fn>
        target: "shell"
        function intent(): void { sh.openIntent() }
        function missions(): void { sh.openMissions() }
        function now(): void { sh.openNow() }
        function picker(): void { sh.openPicker() }
        function lock(): void { sh.lock() }
    }
}
