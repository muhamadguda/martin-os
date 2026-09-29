// Shared between every screen's logout view: a key or click on any screen stops all
// the auto-trigger countdowns.
.pragma library

var callbacks = [];

function addCancelAutoTriggerCallback(callback) {
    callbacks.push(callback);
}

function cancelAutoTrigger() {
    callbacks.forEach(function (c) { if (c) c(); });
}
