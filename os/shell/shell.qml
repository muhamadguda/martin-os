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
import Quickshell.Hyprland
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
    property var intentTestModel:null
    property var orbOrigin:null
    property var orbTestGeometry:({})
    property var wallpaperTestGeometry:({})
        // a realm may draw missions, windows and controls in its own language (Observatory: the sky)
    property var realmSheets:[]
    property var intentModels:[]
    function registerIntentModel(model){intentModels=intentModels.filter(item=>item!==model).concat([model])}
    function unregisterIntentModel(model){intentModels=intentModels.filter(item=>item!==model)}
    property var activeScreen:null
    readonly property var focusedScreen:Quickshell.screens.find(screen=>Hyprland.focusedMonitor && screen.name===Hyprland.focusedMonitor.name) || Quickshell.screens[0] || null
    readonly property var surfaceScreen:activeScreen && Quickshell.screens.includes(activeScreen) ? activeScreen : focusedScreen
    readonly property var realmSheet:realmSheets.find(sheet=>sheet.screenModel===surfaceScreen) || null
    property var wallpaperScreens:({})
    function registerRealmSheet(sheet){realmSheets=realmSheets.filter(item=>item!==sheet).concat([sheet])}
    function unregisterRealmSheet(sheet){realmSheets=realmSheets.filter(item=>item!==sheet)}
    function useScreen(name){activeScreen=Quickshell.screens.find(screen=>name && screen.name===name) || focusedScreen}

    readonly property bool routinesOpen:routineLibrary.open
    readonly property bool bundlesOpen:bundleSheet.open
    readonly property bool pocketsOpen:pocketSheet.open
    readonly property bool peekOpen:peekSheet.open
    function openPeek(uri){useScreen();if(!uri)dismiss();peekSheet.show(uri || "")}
    readonly property bool desktopToolsOpen:desktopTools.open
    function openDesktopTools(mode){useScreen();dismiss();desktopTools.show(mode)}
    function openFileUndo(id){useScreen();dismiss();fileReview.showUndo(id)}
    readonly property bool phoneCompanionOpen:phoneCompanion.open
    function openPhoneCompanion(){useScreen();dismiss();phoneCompanion.show()}
    readonly property bool captureAccessOpen:captureAccessPanel.open
    function openCaptureAccess(){useScreen();dismiss();captureAccessPanel.show()}
    readonly property bool networkProfilesOpen:networkProfiles.open
    function openNetworkProfiles(){useScreen();dismiss();networkProfiles.show()}
    readonly property bool deviceDockOpen:deviceDock.open
    function openDeviceDock(){useScreen();dismiss();deviceDock.show()}
    readonly property bool patchbayOpen:patchbay.open
    function openAudioPatchbay(){useScreen();dismiss();patchbay.show()}
    readonly property bool captureOpen:captureStudio.open
    function openCaptureStudio(){useScreen();dismiss();captureStudio.show()}
    readonly property bool portalOpen:missionPortal.open
    function openMissionFolder(w){useScreen();dismiss();missionPortal.show(w)}
    readonly property bool fileReviewOpen:fileReview.open
    function openFileReview(paths){useScreen();dismiss();fileReview.show(paths || [])}
    readonly property bool shelfOpen:shelfSheet.open
    function openShelf(){useScreen();dismiss();shelfSheet.show()}
    readonly property bool mapOpen:mapSheet.open
    function openMap(){useScreen();dismiss();mapSheet.show()}
    readonly property bool displaysOpen:displaySheet.open
    function openDisplays(){useScreen();dismiss();displaySheet.show()}
    readonly property bool desktopSheetOpen:realmSheetOpen || desktopToolsOpen || phoneCompanionOpen || deviceDockOpen || networkProfilesOpen || captureAccessOpen || patchbayOpen || captureOpen || portalOpen || fileReviewOpen || peekOpen || shelfOpen || mapOpen || displaysOpen || pocketsOpen || bundlesOpen || routinesOpen || memoryOpen || resultsOpen || parametersOpen || resourceOpen || readingOpen || notificationsOpen || agentWorkOpen || windows.open || missions.open || picker.open || controls.open || explore.open || guide.open || now.open || deskTools.open || voicePanel.open
    function openPockets(){useScreen();dismiss();pocketSheet.show()}
    readonly property bool screenLocked:locker.locked
    onScreenLockedChanged:if(screenLocked)Presentation.stop()
    function clearDesk(window){dismiss();if(ClearDesk.active)ClearDesk.request({action:"return"});else ClearDesk.start(window)}
    function openBundles(){useScreen();dismiss();bundleSheet.show()}
    readonly property bool memoryOpen:memoryLibrary.open
    readonly property bool resultsOpen:resultsShelf.open
    readonly property bool parametersOpen:commandParameters.open
    readonly property bool resourceOpen:resourcePreview.open
    readonly property bool readingOpen:reading.open
    readonly property bool notificationsOpen:noticeCenter.open
    readonly property bool agentWorkOpen: agentWork.open
    readonly property bool realmSheetOpen:realmSheets.some(sheet=>sheet.mode!=="")
    function realmRoute(mode, opts) { const was=realmSheet.mode===mode; dismiss(); if (!was || (opts && opts.create)) realmSheet.show(mode, opts) }
    function openIntent(origin) { useScreen(origin && origin.screenName);orbOrigin=origin || null; realmSheets.forEach(sheet=>sheet.hide()); missions.open = false; now.open = false; agentWork.open=false; noticeCenter.open=false; voicePanel.open=false;reading.open=false;resourcePreview.open=false;commandParameters.open=false;resultsShelf.open=false;memoryLibrary.open=false;routineLibrary.open=false;bundleSheet.open=false;pocketSheet.open=false;peekSheet.open=false;shelfSheet.open=false;fileReview.open=false;missionPortal.open=false;captureStudio.open=false;patchbay.open=false;deviceDock.open=false;networkProfiles.open=false;captureAccessPanel.open=false;phoneCompanion.open=false;desktopTools.open=false;mapSheet.open=false;displaySheet.open=false; picker.open = false; explore.open=false; windows.open=false; guide.open=false; controls.open=false; deskTools.open=false; intentDismissed();intentRequested() }
    // one view at a time
    function openMissions() { useScreen(); if (realmSheet) return realmRoute("missions"); const was=missions.open; dismiss(); if (!was) missions.toggle() }
    function createMission() { useScreen(); if (realmSheet) return realmRoute("missions", { create: true }); dismiss(); missions.create() }
    Connections {target:Brain;function onFileDropped(url){sh.useScreen();sh.dismiss();resourcePreview.showDrop(url)}}
    function inspectResource(item){useScreen();dismiss();resourcePreview.show(item)}
    function openRoutines(id){useScreen();dismiss();routineLibrary.show(id || "")}
    function openMemory(){useScreen();dismiss();memoryLibrary.show()}
    function openResults(){useScreen();dismiss();resultsShelf.show()}
    function openReading(){useScreen();dismiss();reading.open=true}
    function openVoice() { useScreen(); dismiss();voicePanel.show() }
    function openNotifications(){ useScreen();dismiss();noticeCenter.show()}
    function openWork(id) { useScreen(); dismiss(); agentWork.show(id || "") }
    function openNow() { useScreen(); const was=now.open; dismiss(); if (!was) now.toggle() }
    function openPicker() { useScreen(); const was=picker.open; dismiss(); if (!was) picker.toggle() }
    function dismiss() { realmSheets.forEach(sheet=>sheet.hide()); intentDismissed(); agentWork.open=false; noticeCenter.open=false; voicePanel.open=false;reading.open=false;resourcePreview.open=false;commandParameters.open=false;resultsShelf.open=false;memoryLibrary.open=false;routineLibrary.open=false;bundleSheet.open=false;pocketSheet.open=false;peekSheet.open=false;shelfSheet.open=false;fileReview.open=false;missionPortal.open=false;captureStudio.open=false;patchbay.open=false;deviceDock.open=false;networkProfiles.open=false;captureAccessPanel.open=false;phoneCompanion.open=false;desktopTools.open=false;mapSheet.open=false;displaySheet.open=false; missions.open=false; now.open=false; picker.open=false; explore.open=false; windows.open=false; guide.open=false; controls.open=false; deskTools.open=false }
    function openExplore() { useScreen(); if (realmSheet) return realmRoute("controls"); const was=explore.open; dismiss(); if (!was) explore.toggle() }
    function confirmPower(action) { useScreen(); dismiss(); if (realmSheet) { realmSheet.show("controls"); realmSheet.confirm=action } else { explore.open=true;explore.page="home";explore.confirm=action } }
    function executeCatalog(id) { if(Quickshell.env("MARTIN_OS_TEST")!=="1")Quickshell.execDetached(["env","PYTHONPATH="+Commands.root,"python3","-m","martin.command_catalog","run",id]) }
    function openParameters(row,values){useScreen();dismiss();commandParameters.show(row,values)}
    function runCatalog(row) {
        if(row.parameters)return openParameters(row,row.values)
        const power=({"system.logout":"logout","system.reboot":"reboot","system.shutdown":"poweroff","system.suspend":"sleep"})[row.id]
        if(power)return confirmPower(power)
        if(row.id==="system.lock")return lock()
        if(row.id==="trigger.capture.screenshot")return openDeskTools("capture")
        if(row.confirmation) { dismiss();explore.open=true;explore.page="home";explore.catalogRow=row;explore.confirm="catalog" }
        else return Commands.executing ? false : Commands.execute(row)
    }
    function openApps() { useScreen(); if(realmSheet && realmSheet.showApps!==undefined)return realmRoute("apps"); dismiss(); explore.toggle(); explore.page="apps" }
    function openControls() { useScreen(); if (realmSheet) return realmRoute("controls"); const was=controls.open; dismiss(); if(!was)controls.toggle() }
    function openWindows(filter) { useScreen(); if (realmSheet) return realmRoute("windows",{filter:filter || "all"}); dismiss(); windows.toggle();windows.filter=filter || "all" }
    function openDeskTools(page) { useScreen(); dismiss(); deskTools.show(page || "clipboard") }
    function openGuide() { useScreen(); dismiss(); guide.open=true }
    function previewSplash() { dismiss(); entry.preview=true; entry.begin() }
    function lock() { dismiss(); locker.request() }
    property bool suspendPending: false
    function sleep() { suspendPending=true; lock(); if (locker.secure) finishSuspend() }
    function finishSuspend() { if (suspendPending && locker.secure) { suspendPending=false; Quickshell.execDetached(["systemctl","suspend"]) } }
    Lock { id: locker; onSecureChanged: sh.finishSuspend() }
    Splash { id: entry }
    Guide { screenModel:sh.surfaceScreen; id: guide }
    Explore { screenModel:sh.surfaceScreen; id: explore; shell: sh }
    WindowSheet { screenModel:sh.surfaceScreen; id: windows }
    WindowFrames { shell:sh;enabled:!locker.locked && !sh.realmSheetOpen && !deskTools.open && !windows.open && !missions.open && !picker.open && !controls.open && !explore.open && !guide.open && !now.open && !agentWork.open && !noticeCenter.open && !voicePanel.open && !reading.open && !resourcePreview.open && !commandParameters.open && !resultsShelf.open && !memoryLibrary.open && !routineLibrary.open && !bundleSheet.open && !pocketSheet.open && !peekSheet.open && !shelfSheet.open && !fileReview.open && !missionPortal.open && !captureStudio.open && !patchbay.open && !deviceDock.open && !networkProfiles.open && !captureAccessPanel.open && !phoneCompanion.open && !desktopTools.open && !mapSheet.open && !displaySheet.open }
    SystemControls { screenModel:sh.surfaceScreen; id:controls; shell:sh }
    NotificationCenter { screenModel:sh.surfaceScreen;id:noticeCenter;shell:sh}
    AgentWork { screenModel:sh.surfaceScreen; id:agentWork; shell:sh }
    CommandParameters {id:commandParameters;shell:sh;screenModel:sh.surfaceScreen}
    RoutineLibrary {id:routineLibrary;shell:sh;screenModel:sh.surfaceScreen}
    MemoryLibrary {id:memoryLibrary;shell:sh;screenModel:sh.surfaceScreen}
    ResultsShelf {id:resultsShelf;shell:sh;screenModel:sh.surfaceScreen}
    ResourcePreview {id:resourcePreview;shell:sh;screenModel:sh.surfaceScreen}
    ReadingSettings {id:reading;shell:sh;screenModel:sh.surfaceScreen}
    BundleSheet {id:bundleSheet;shell:sh;screenModel:sh.surfaceScreen}
    ClearDeskBar {shell:sh}
    PocketSheet {id:pocketSheet;shell:sh;screenModel:sh.surfaceScreen}
    PocketRail {shell:sh}
    FilePeek {id:peekSheet;shell:sh;screenModel:sh.surfaceScreen}
    DesktopTools {id:desktopTools;shell:sh;screenModel:sh.surfaceScreen}
    PresentationSeat {shell:sh}
    PhoneCompanion {id:phoneCompanion;shell:sh;screenModel:sh.surfaceScreen}
    CaptureAccessPanel {id:captureAccessPanel;shell:sh;screenModel:sh.surfaceScreen}
    NetworkProfiles {id:networkProfiles;shell:sh;screenModel:sh.surfaceScreen}
    DeviceDock {id:deviceDock;shell:sh;screenModel:sh.surfaceScreen}
    AudioPatchbay {id:patchbay;shell:sh;screenModel:sh.surfaceScreen}
    CaptureStudio {id:captureStudio;shell:sh;screenModel:sh.surfaceScreen}
    MissionFolderPortal {id:missionPortal;shell:sh;screenModel:sh.surfaceScreen}
    FileOperationReview {id:fileReview;shell:sh;screenModel:sh.surfaceScreen}
    StagingShelfSheet {id:shelfSheet;shell:sh;screenModel:sh.surfaceScreen}
    DesktopMap {id:mapSheet;shell:sh;screenModel:sh.surfaceScreen}
    DisplaySetupSheet {id:displaySheet;shell:sh;screenModel:sh.surfaceScreen}
    DisplayTrialBar {id:displayTrial; shell:sh}
    Connections {target:UiPreferences;function onShowRequested(){sh.openReading()}}
    VoiceReview { screenModel:sh.surfaceScreen; id:voicePanel; shell:sh }
    Connections {target:Brain;function onVoiceUnavailable(){sh.openVoice()}}
    DeskTools { screenModel:sh.surfaceScreen; id:deskTools; shell:sh; locked:locker.locked }

    Variants {
        model: Quickshell.screens
        delegate: Component {
            Scope {
                id: perScreen
                required property var modelData
                Wallpaper { id:wallpaper; modelData: perScreen.modelData }
                Timer { interval:100;repeat:true;running:Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{sh.wallpaperTestGeometry=wallpaper.geometry;const next=Object.assign({},sh.wallpaperScreens);next[perScreen.modelData.name]=wallpaper.geometry;sh.wallpaperScreens=next} }
                WindowNavigation { screenModel:perScreen.modelData;shell:sh;enabled:!locker.locked && !sh.realmSheetOpen && !deskTools.open && !windows.open && !missions.open && !picker.open && !controls.open && !explore.open && !guide.open && !now.open && !agentWork.open && !noticeCenter.open && !voicePanel.open && !reading.open && !resourcePreview.open && !commandParameters.open && !resultsShelf.open && !memoryLibrary.open && !routineLibrary.open && !bundleSheet.open && !pocketSheet.open && !peekSheet.open && !shelfSheet.open && !fileReview.open && !missionPortal.open && !captureStudio.open && !patchbay.open && !deviceDock.open && !networkProfiles.open && !captureAccessPanel.open && !phoneCompanion.open && !desktopTools.open && !mapSheet.open && !displaySheet.open }
                LazyLoader {
                    active: Theme.id === "halo"
                    Scope {
                        Halo {
                            id: halo
                            modelData: perScreen.modelData
                            shell: sh
                            Connections { target: sh; function onIntentRequested() { if(sh.surfaceScreen===perScreen.modelData){ halo.intent ? halo.closeIntent() : halo.openIntent() } } function onIntentDismissed() { halo.closeIntent() } }
                        }
                        Corners { screen: perScreen.modelData; shell: sh }
                    }
                }
                LazyLoader {
                    active: Theme.id === "monolith"
                    Scope {
                        Spine { id: spine; modelData: perScreen.modelData; shell: sh
                                Connections { target: sh; function onIntentRequested() { if(sh.surfaceScreen===perScreen.modelData){ spine.openIntent() } } function onIntentDismissed() { spine.closeIntent() } } }
                        Subtitle { modelData: perScreen.modelData }
                        Corners { screen: perScreen.modelData; shell: sh; missionChip: false; nowChip: false }
                    }
                }
                LazyLoader {
                    active: Theme.id === "solace"
                    Calm { id: calm; screen: perScreen.modelData; shell: sh
                           Connections { target: sh; function onIntentRequested() { if(sh.surfaceScreen===perScreen.modelData){ calm.openIntent() } } function onIntentDismissed() { calm.closeIntent() } } }
                }
                LazyLoader {
                    active: Theme.id === "vanguard"
                    Deck { id: deck; screen: perScreen.modelData; shell: sh
                           Connections { target: sh; function onIntentRequested() { if(sh.surfaceScreen===perScreen.modelData){ deck.openIntent() } } function onIntentDismissed() { deck.closeIntent() } } }
                }
                LazyLoader {
                    active:Theme.id==="atlas"
                    Atlas { id:atlas; screenModel:perScreen.modelData; shell:sh
                        Connections { target:sh; function onIntentRequested() { if(sh.surfaceScreen===perScreen.modelData){ atlas.openIntent() } } function onIntentDismissed() { atlas.closeIntent() } } }
                }
                LazyLoader {
                    active:Theme.id==="tide"
                    Tide { id:tide; screenModel:perScreen.modelData; shell:sh
                        Connections { target:sh; function onIntentRequested() { if(sh.surfaceScreen===perScreen.modelData){ tide.openIntent() } } function onIntentDismissed() { tide.closeIntent() } } }
                }
                LazyLoader {
                    active:Theme.id==="observatory"
                    Observatory { id:sky; screenModel:perScreen.modelData; shell:sh
                        Connections { target:sh; function onIntentRequested() { if(sh.surfaceScreen===perScreen.modelData){ sky.openIntent() } } function onIntentDismissed() { sky.closeIntent() } } }
                }
            }
        }
    }

    MissionsView { screenModel:sh.surfaceScreen; id: missions; shell: sh }
    NowSheet { screenModel:sh.surfaceScreen; id: now; shell: sh }
    Picker { screenModel:sh.surfaceScreen; id: picker; shell: sh }

    IpcHandler {      // qs -p ~/src/martin/os/shell ipc call shell <fn>
        target: "shell"
        function intent(): void { sh.openIntent() }
        function intentForm():string { return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(sh.intentTestModel ? sh.intentTestModel.snapshot() : {open:false}) : "{}" }
        function previewReloadCommands():void { if(Quickshell.env("MARTIN_OS_TEST")==="1")Commands.refresh() }
        function missions(): void { sh.openMissions() }
        function create():void { sh.createMission() }
        function navigationForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" && sh.realmSheet ? JSON.stringify(sh.realmSheet.navigationGeometry || {}) : "{}"}
        function previewMissions(count:int):void {if(Quickshell.env("MARTIN_OS_TEST")!=="1")return;let meta={};for(let i=0;i<count;i++)meta["Page mission "+String(i+1).padStart(2,"0")]={goal:"Pagination QA",created:i+1};Missions.meta=meta;Missions.save()}
        function previewReloadMissions():void {if(Quickshell.env("MARTIN_OS_TEST")==="1")Missions.refresh()}
        function missionForm():string { return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(sh.realmSheet ? sh.realmSheet.testGeometry : missions.testGeometry) : "{}" }
        function now(): void { sh.openNow() }
        function routines():void {sh.openRoutines("")}
        function routineForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(routineLibrary.testGeometry) : "{}"}
        function memory():void {sh.openMemory()}
        function memoryForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(memoryLibrary.testGeometry) : "{}"}
        function results():void {sh.openResults()}
        function notifications():void {sh.openNotifications()}
        function reading():void {sh.openReading()}
        function delegationForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(agentWork.delegationGeometry) : "{}"}
        function planForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(agentWork.planGeometry) : "{}"}
        function parameterForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(Object.assign({},commandParameters.testGeometry,{open:commandParameters.open})) : "{}"}
        function resultsForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(resultsShelf.testGeometry) : "{}"}
        function resourceForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(Object.assign({},resourcePreview.testGeometry,{open:resourcePreview.open})) : "{}"}
        function readingForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(Object.assign({},reading.testGeometry,{open:reading.open})) : "{}"}
        function notificationForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(Object.assign({},noticeCenter.testGeometry,{open:noticeCenter.open,loaded:Notifs.loaded})) : "{}"}
        function notificationReload():void {if(Quickshell.env("MARTIN_OS_TEST")==="1" && Quickshell.env("MARTIN_OS_NOTIFICATION_TEST")==="1")Quickshell.reload(false)}
        function notificationReset():void {if(Quickshell.env("MARTIN_OS_TEST")!=="1" || Quickshell.env("MARTIN_OS_NOTIFICATION_TEST")!=="1")return;Object.keys(Notifs.live).forEach(key=>Notifs.dismiss(key));Notifs.records=[];Notifs.cleared=[];Notifs.quiet=false;Notifs.changed()}
        function notificationBus():string {return Quickshell.env("MARTIN_OS_TEST")==="1" && Quickshell.env("MARTIN_OS_NOTIFICATION_TEST")==="1" ? Quickshell.env("DBUS_SESSION_BUS_ADDRESS") : ""}
        function work(): void { sh.openWork() }
        function workForm(): string { return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(agentWork.geometry()) : "" }
        function previewAgentEndpoint(url: string): void {
            if (Quickshell.env("MARTIN_OS_TEST")==="1" && url.startsWith("ws://127.0.0.1:")) { Brain.link.demo=false; Brain.link.serverUrl=url }
        }
        function picker(): void { sh.openPicker() }
        function pickerForm(): string { return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(picker.previewState()) : "" }
        function lock(): void { sh.lock() }
        function explore(): void { sh.openExplore() }
        function apps():void { sh.openApps() }
        function dismiss():void { sh.dismiss() }
        function windows(): void { sh.openWindows() }
        function bundles():void {sh.openBundles()}
        function pockets():void {sh.openPockets()}
        function filePeek(uri:string):void {sh.openPeek(uri)}
        function peekForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(Object.assign({},peekSheet.testGeometry,{open:peekSheet.open,busy:peekSheet.busy,data:peekSheet.data,message:peekSheet.message,shelfOpen:shelfSheet.open})) : "{}"}
        function desktopToolsShow(mode:string):void {sh.openDesktopTools(mode)}
        function desktopToolsForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(desktopTools.testGeometry) : "{}"}
        function presentationExpire():void {if(Quickshell.env("MARTIN_OS_TEST")==="1" && Presentation.active)Presentation.expires=Date.now()/1000-1}
        function presentationForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify({active:Presentation.active,seconds:Presentation.seconds,decisions:Brain.decisions.length}) : "{}"}
        function phoneCompanionShow():void {sh.openPhoneCompanion()}
        function phoneCompanionForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(phoneCompanion.testGeometry) : "{}"}
        function captureAccessShow():void {sh.openCaptureAccess()}
        function captureAccessForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(Object.assign({},captureAccessPanel.testGeometry,{control:CaptureAccess.controlGeometry})) : "{}"}
        function networkProfilesShow():void {sh.openNetworkProfiles()}
        function networkProfilesForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(networkProfiles.testGeometry) : "{}"}
        function deviceDockShow():void {sh.openDeviceDock()}
        function deviceDockForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(deviceDock.testGeometry) : "{}"}
        function audioPatchbay():void {sh.openAudioPatchbay()}
        function audioPatchbayForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(patchbay.testGeometry) : "{}"}
        function captureStudioShow():void {sh.openCaptureStudio()}
        function captureForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(captureStudio.testGeometry) : "{}"}
        function missionFolder():void {sh.openMissionFolder(null)}
        function missionFolderForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(missionPortal.testGeometry) : "{}"}
        function fileOperations():void {sh.openFileReview([])}
        function fileOperationsForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(fileReview.testGeometry) : "{}"}
        function stagingShelf():void {sh.openShelf()}
        function shelfRequest(value:string):void {if(Quickshell.env("MARTIN_OS_TEST")==="1")StagingShelf.request(JSON.parse(value))}
        function shelfForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(Object.assign({},shelfSheet.testGeometry,{control:StagingShelf.controlGeometry,open:shelfSheet.open,items:StagingShelf.items,groups:StagingShelf.groups,selected:shelfSheet.selected,group:shelfSheet.group,busy:StagingShelf.busy,loading:StagingShelf.loading,version:StagingShelf.version,message:StagingShelf.message})) : "{}"}
        function desktopMap():void {sh.openMap()}
        function desktopMapForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(Object.assign({},mapSheet.testGeometry,{open:mapSheet.open,message:mapSheet.message,screens:mapSheet.screens.map(m=>({name:m.name,x:m.x,y:m.y,scale:m.scale,transform:m.transform}))})) : "{}"}
        function displays():void {sh.openDisplays()}
        function displayRequest(value:string):void {if(Quickshell.env("MARTIN_OS_TEST")==="1")DisplaySetups.request(JSON.parse(value))}
        function displayForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(Object.assign({},displaySheet.testGeometry,{open:displaySheet.open,busy:DisplaySetups.busy,loading:DisplaySetups.loading,items:DisplaySetups.items,monitors:DisplaySetups.monitors,pending:DisplaySetups.pending,version:DisplaySetups.version,message:DisplaySetups.message,automatic:DisplaySetups.automatic,trialGeometry:displayTrial.testGeometry})) : "{}"}
        function pocketRequest(value:string):void {if(Quickshell.env("MARTIN_OS_TEST")==="1")Pockets.request(JSON.parse(value))}
        function pocketForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(Object.assign({},pocketSheet.testGeometry,{open:pocketSheet.open,busy:Pockets.busy,loading:Pockets.loading,rail:Pockets.testPoints,items:Pockets.items,clients:Pockets.clients,version:Pockets.version,message:Pockets.message})) : "{}"}
        function clearDesk():void {sh.clearDesk()}
        function clearDeskForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(Object.assign({},ClearDesk.testPoints,{active:ClearDesk.active,busy:ClearDesk.busy,members:ClearDesk.members,current:ClearDesk.current,message:ClearDesk.message})) : "{}"}
        function clearDeskRequest(value:string):void {if(Quickshell.env("MARTIN_OS_TEST")==="1")ClearDesk.request(JSON.parse(value))}
        function bundleForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(Object.assign({},bundleSheet.testGeometry,{open:bundleSheet.open,busy:WindowBundles.busy,loading:WindowBundles.loading,items:WindowBundles.items,clients:WindowBundles.clients,version:WindowBundles.version,message:WindowBundles.message})) : "{}"}
        function bundleRequest(value:string):void {if(Quickshell.env("MARTIN_OS_TEST")==="1")WindowBundles.request(JSON.parse(value))}
        function cycle():void { sh.useScreen(); if(sh.realmSheet && sh.realmSheet.cycle!==undefined) {if(sh.realmSheet.mode!=="windows")dismiss();sh.realmSheet.cycle(false)} else {if(!windows.open)dismiss();windows.cycle(false)} }
        function previous():void { sh.useScreen(); if(sh.realmSheet && sh.realmSheet.cycle!==undefined) {if(sh.realmSheet.mode!=="windows")dismiss();sh.realmSheet.cycle(true)} else {if(!windows.open)dismiss();windows.cycle(true)} }
        function arrangementForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify({geometry:WindowMode.arrangementTestGeometry,undo:WindowMode.canUndoArrangement,style:WindowMode.style,message:WindowMode.arrangementMessage,goal:Missions.goalOf(Missions.current),missionError:Missions.loadError}) : "{}"}
        function recover():void { WindowMode.recoverAll() }
        function freeWindows():void { if(Quickshell.env("MARTIN_OS_TEST")==="1")WindowMode.choose("free") }
        function tileWindows():void { if(Quickshell.env("MARTIN_OS_TEST")==="1")WindowMode.choose("tiles") }
        function windowForm():string { return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(Object.assign({},sh.realmSheet && sh.realmSheet.windowState && sh.realmSheet.mode==="windows" ? sh.realmSheet.windowState.testGeometry : windows.testGeometry,{open:windows.open || sh.realmSheet && sh.realmSheet.mode==="windows"})) : "{}" }
        function orbForm():string { return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(sh.orbTestGeometry) : "{}" }
        function guide(): void { sh.openGuide() }
        function clipboard(): void { sh.openDeskTools("clipboard") }
        function capture(): void { sh.openDeskTools("capture") }
        function toolsForm():string { return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(Object.assign({},deskTools.testGeometry,{open:deskTools.open,entries:deskTools.entries,page:deskTools.page,path:deskTools.screenshot,message:deskTools.message,busy:deskTools.busy})) : "{}" }
        function controls(): void { sh.openControls() }
        function splash(): void { sh.previewSplash() }
        function locked(): bool { return locker.locked }
        function status(): string { return JSON.stringify({ locked: locker.locked, secure: locker.secure, realm: Theme.id, pickerOpen: picker.open, brainOnline: Brain.online }) }
        function surfaceForm():string {return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify({screen:sh.surfaceScreen ? sh.surfaceScreen.name : "",intents:sh.intentModels.filter(model=>model.presenting).length,sheets:sh.realmSheets.map(sheet=>({screen:sheet.screenModel.name,mode:sheet.mode})),screens:Quickshell.screens.map(screen=>({name:screen.name,x:screen.x,y:screen.y,width:screen.width,height:screen.height})),wallpapers:sh.wallpaperScreens}) : "{}"}
        function wallpaperForm():string { return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(sh.wallpaperTestGeometry) : "{}" }
        function confirmationForm():string { return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify({confirm:sh.realmSheet ? sh.realmSheet.confirm : explore.confirm}) : "{}" }
        function commandForm():string { return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(Commands.search("logout")) : "[]" }
        function voiceReview():void { sh.openVoice() }
        function voiceReviewForm():string { return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify(voicePanel.snapshot()) : "{}" }
        function voiceForm():string { return Quickshell.env("MARTIN_OS_TEST")==="1" ? JSON.stringify({orb:Brain.testOrb,requests:Brain.voiceRequests,stops:Brain.stopRequests,gesture:Brain.testGesture}) : "{}" }
        function previewWorking():void { if(Quickshell.env("MARTIN_OS_TEST")==="1") { Brain.link.demo=true;Brain.link.state="idle";Brain.link.jobs=[{id:"qa-agent",title:"Preparing your project",status:"running",pending:[]}] } }
        function previewWaiting():void { if(Quickshell.env("MARTIN_OS_TEST")==="1") { Brain.link.demo=true;Brain.link.state="idle";Brain.link.jobs=[{id:"qa-agent",title:"Your project",status:"running",pending:[{text:"Ready for your review"}]}] } }
        function previewIdle():void { if(Quickshell.env("MARTIN_OS_TEST")==="1") { Brain.link.demo=true;Brain.link.state="idle";Brain.link.jobs=[] } }
    }
}
