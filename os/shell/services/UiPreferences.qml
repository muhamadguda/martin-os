pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
Singleton {
    id:prefs
    property bool loaded:false
    property bool reducedMotion:false
    property real textScale:1
    property string receipt:""
    signal showRequested()
    function show(){showRequested()}
    function apply(value){
        if(!value || typeof value!=="object" || Array.isArray(value) || (value.reducedMotion!==undefined && typeof value.reducedMotion!=="boolean") || (value.textScale!==undefined && ![1,1.1,1.25].includes(value.textScale)))throw new Error("Invalid reading preferences")
        reducedMotion=!!value.reducedMotion;textScale=value.textScale || 1
    }
    function save(){const payload=JSON.stringify({reducedMotion:reducedMotion,textScale:textScale});if(saved.text()===payload){receipt="Preferences saved.";return}receipt="Saving your preferences…";saved.setText(payload)}
    function setMotion(value){reducedMotion=!!value;save()}
    function setScale(value){if(![1,1.1,1.25].includes(value))return;textScale=value;save()}
    FileView {
        id:saved;path:Quickshell.env("HOME")+"/.config/martin/os/ui-preferences.json"
        watchChanges:true;atomicWrites:true;blockWrites:false;blockLoading:false;printErrors:false
        onLoadFailed:error=>{prefs.loaded=true;if(error!==FileViewError.FileNotFound)prefs.receipt="Could not read saved preferences. Keeping your current view."}
        onFileChanged:reload()
        onLoaded:{prefs.loaded=true;try{prefs.apply(JSON.parse(text()));if(prefs.receipt.startsWith("Settings file is invalid"))prefs.receipt="Preferences loaded."}catch(e){prefs.receipt="Settings file is invalid. Keeping your current preferences."}}
        onSaved:prefs.receipt="Preferences saved."
        onSaveFailed:prefs.receipt="Could not save preferences. Your current view still uses this choice."
    }
}
