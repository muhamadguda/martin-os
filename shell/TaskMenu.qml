// Right-click menu for a dock app (placeholder until the themed menu lands).
import QtQuick
import Quickshell
Item {
    property var shell
    function open(item, model, idx, launcher, windows, url) {
        const pinned = shell.launchers.indexOf(String(url)) >= 0
        if (launcher) { model.requestRemoveLauncher(url); return }
        if (pinned) model.requestRemoveLauncher(url); else model.requestAddLauncher(url)
    }
}
