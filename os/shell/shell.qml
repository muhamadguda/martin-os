//@ pragma UseQApplication
pragma ComponentBehavior: Bound
/*
    MARTIN OS: the experience layer of the MARTIN OS session (Hyprland is only the engine).

    There is no taskbar, tray, start menu or desktop here. There is:
      intent     one line (Super+Space, or the orb): ask MARTIN, open, go, begin, command
      missions   goals as places (Super+Tab); each holds its windows and its story
      now        the present (Super+N): time, what's next, today, the few controls you need
      stream     what your agents did and what they need from you, as cards; decisions wait
      the light  the wallpaper is alive with MARTIN: it rises when he listens and speaks

    Seven experiences (Super+T picks, live): Halo (conversation), Monolith (the day as a
    spine), Solace (calm), Vanguard (operator deck), Atlas, Tide and Observatory. Theme.qml
    reads the active one. A realm can claim missions/windows/controls via realmSheet.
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
import "realms"

ShellRoot {
    id: sh

    // ---- sound: the experience's own set ---------------------------------------------------
    property var bank: ({})
    property var last: ({})
    readonly property var gaps: ({ hover: 45, type: 30, select: 35, focus: 120, "window-open": 250, "window-close": 250 })
    Instantiator {
        model: Theme.dir && Quickshell.env("MARTIN_OS_TEST") !== "1" ? ["hover", "select", "type", "press", "toggle", "open", "close", "launch", "ask", "window-open", "window-close", "focus"] : []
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
    property var orbOrigin:null
    property var orbTestGeometry:({})
    // a realm may draw missions, windows and controls in its own language (Observatory: the sky)
    property var realmSheet: null
    readonly property bool realmSheetOpen: !!realmSheet && realmSheet.mode !== ""
    function realmRoute(mode, opts) { const was=realmSheet.mode===mode; dismiss(); if (!was || (opts && opts.create)) realmSheet.show(mode, opts) }
    function openIntent(origin) { orbOrigin=origin || null; if (realmSheet) realmSheet.hide(); missions.open = false; now.open = false; picker.open = false; explore.open=false; windows.open=false; guide.open=false; controls.open=false; intentRequested() }
    // one view at a time
    function openMissions() { if (realmSheet) return realmRoute("missions"); const was=missions.open; dismiss(); if (!was) missions.toggle() }
    function createMission() { if (realmSheet) return realmRoute("missions", { create: true }); dismiss(); missions.create() }
    function openNow() { const was=now.open; dismiss(); if (!was) now.toggle() }
    function openPicker() { const was=picker.open; dismiss(); if (!was) picker.toggle() }
    function dismiss() { if (realmSheet) realmSheet.hide(); intentDismissed(); missions.open=false; now.open=false; picker.open=false; explore.open=false; windows.open=false; guide.open=false; controls.open=false }
    function openExplore() { if (realmSheet) return realmRoute("controls"); const was=explore.open; dismiss(); if (!was) explore.toggle() }
    function openApps() { dismiss(); explore.toggle(); explore.page="apps" }
    function openControls() { if (realmSheet) return realmRoute("controls"); const was=controls.open; dismiss(); if(!was)controls.toggle() }
    function openWindows(filter) { if (realmSheet) return realmRoute("windows"); dismiss(); windows.toggle();windows.filter=filter || "all" }
    function openGuide() { dismiss(); guide.open=true }
    function previewSplash() { dismiss(); entry.preview=true; entry.begin() }
    function lock() { dismiss(); locker.request() }
    property bool suspendPending: false
    function sleep() { suspendPending=true; lock(); if (locker.secure) finishSuspend() }
    function finishSuspend() { if (suspendPending && locker.secure) { suspendPending=false; Quickshell.execDetached(["systemctl","suspend"]) } }
    Lock { id: locker; onSecureChanged: sh.finishSuspend() }
    Splash { id: entry }
    Guide { id: guide }
    Explore { id: explore; shell: sh }
    WindowSheet { id: windows }
    WindowFrames { shell:sh;enabled:!locker.locked && !sh.realmSheetOpen && !windows.open && !missions.open && !picker.open && !controls.open && !explore.open && !guide.open && !now.open }
    SystemControls { id:controls; shell:sh }

    Variants {
        model: Quickshell.screens
        delegate: Component {
            Scope {
                id: perScreen
                required property var modelData
                Wallpaper { modelData: perScreen.modelData }
                WindowNavigation { screenModel:perScreen.modelData;shell:sh;enabled:!locker.locked && !sh.realmSheetOpen && !windows.open && !missions.open && !picker.open && !controls.open && !explore.open && !guide.open && !now.open }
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
                LazyLoader {
                    active:Theme.id==="atlas"
                    Atlas { id:atlas; screenModel:perScreen.modelData; shell:sh
                        Connections { target:sh; function onIntentRequested() { atlas.openIntent() } function onIntentDismissed() { atlas.closeIntent() } } }
                }
                LazyLoader {
                    active:Theme.id==="tide"
                    Tide { id:tide; screenModel:perScreen.modelData; shell:sh
                        Connections { target:sh; function onIntentRequested() { tide.openIntent() } function onIntentDismissed() { tide.closeIntent() } } }
                }
                LazyLoader {
                    active:Theme.id==="observatory"
                    Observatory { id:sky; screenModel:perScreen.modelData; shell:sh
                        Connections { target:sh; function onIntentRequested() { sky.openIntent() } function onIntentDismissed() { sky.closeIntent() } } }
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
        function create():void { sh.createMission() }
        function missionForm():string { return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(sh.realmSheet ? sh.realmSheet.testGeometry : missions.testGeometry) : "{}" }
        function now(): void { sh.openNow() }
        function picker(): void { sh.openPicker() }
        function lock(): void { sh.lock() }
        function explore(): void { sh.openExplore() }
        function windows(): void { sh.openWindows() }
        function cycle():void { if(!windows.open)dismiss();windows.cycle(false) }
        function previous():void { if(!windows.open)dismiss();windows.cycle(true) }
        function recover():void { WindowMode.recoverAll() }
        function freeWindows():void { if(Quickshell.env("MARTIN_OS_TEST")==="1")WindowMode.choose("free") }
        function windowForm():string { return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(Object.assign({},windows.testGeometry,{open:windows.open})) : "{}" }
        function orbForm():string { return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(sh.orbTestGeometry) : "{}" }
        function guide(): void { sh.openGuide() }
        function controls(): void { sh.openControls() }
        function splash(): void { sh.previewSplash() }
        function locked(): bool { return locker.locked }
        function status(): string { return JSON.stringify({ locked: locker.locked, secure: locker.secure, realm: Theme.id, brainOnline: Brain.online }) }
    }
}
