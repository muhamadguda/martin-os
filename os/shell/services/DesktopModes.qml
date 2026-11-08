pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
Singleton {
    id:modes
    property bool loaded:false
    property var state:({schema:1,mode:"everyday",before:null})
    property string receipt:""
    readonly property string name:state.mode==="focus" ? "Focus" : state.mode==="calm" ? "Calm" : "Everyday"
    readonly property bool canReturn:!!state.before
    function valid(value){return value && value.schema===1 && ["everyday","focus","calm"].includes(value.mode) && (value.mode==="everyday" ? value.before===null : value.before && typeof value.before.quiet==="boolean" && typeof value.before.motion==="boolean")}
    function choose(id){
        if(!loaded || !Notifs.loaded || !UiPreferences.loaded){receipt="Preferences are still loading. Try again.";return}
        if(!["everyday","focus","calm"].includes(id))return
        const before=state.before || {quiet:Notifs.quiet,motion:UiPreferences.reducedMotion}
        if(id==="everyday"){
            if(state.before){Notifs.setQuiet(before.quiet);UiPreferences.setMotion(before.motion)}
            state={schema:1,mode:"everyday",before:null};receipt="Previous banner and motion choices restored."
        }else{
            Notifs.setQuiet(true);UiPreferences.setMotion(id==="calm" ? true : before.motion)
            state={schema:1,mode:id,before:before};receipt=(id==="focus" ? "Focus" : "Calm")+" mode active. Notifications still arrive in history."
        }
        saved.setText(JSON.stringify(state))
    }
    FileView {id:saved;path:Quickshell.env("HOME")+"/.config/martin/os/desktop-mode.json";watchChanges:true;atomicWrites:true;blockLoading:false;printErrors:false
        onLoaded:{try{const value=JSON.parse(text());if(!modes.valid(value))throw new Error("invalid");modes.state=value;modes.loaded=true}catch(e){modes.loaded=true;modes.receipt="Saved mode is invalid. Current preferences remain available."}}
        onLoadFailed:error=>{modes.loaded=true;if(error!==FileViewError.FileNotFound)modes.receipt="Saved mode is unavailable. Current preferences remain available."}
        onFileChanged:reload()
        onSaveFailed:modes.receipt="Mode is active, but its return choices could not be saved. Return before restarting the shell."
    }
}
