/*
    MARTIN OS "Materialize": the window open/close animation.
    Open: rises 16 px, grows from 94 % and fades in, easing out hard (fast start, soft
    landing) so it feels instant yet smooth. Close: shrinks a little and fades, quicker.
    Only GPU transforms (scale, translate, opacity): cheap even on integrated graphics.
    Based on KWin's Scale effect (GPL-2.0-or-later, Vlad Zahorodnii).
*/
"use strict";

const blacklist = {
    "ksmserver ksmserver": [],
    "ksmserver-logout-greeter ksmserver-logout-greeter": [],
    "ksplashqml ksplashqml": [],
    "spectacle org.kde.spectacle": ["region-editor"],
};

class Materialize {
    constructor() {
        effect.configChanged.connect(this.loadConfig.bind(this));
        effect.animationEnded.connect(this.cleanupForcedRoles.bind(this));
        effects.windowAdded.connect(this.opened.bind(this));
        effects.windowClosed.connect(this.closed.bind(this));
        effects.windowDataChanged.connect(this.dataChanged.bind(this));
        this.loadConfig();
    }

    loadConfig() {
        this.openDuration = animationTime(effect.readConfig("OpenDuration", 220) || 220);
        this.closeDuration = animationTime(effect.readConfig("CloseDuration", 150) || 150);
    }

    static wants(window) {
        if (window.windowClass == "plasmashell plasmashell"
                || window.windowClass == "plasmashell org.kde.plasmashell") {
            return window.hasDecoration;
        }
        const tags = blacklist[window.windowClass];
        if (tags && (tags.length === 0 || tags.includes(window.tag))) {
            return false;
        }
        // MARTIN's own overlays animate themselves.
        if (window.windowClass.indexOf("martin") !== -1 || window.caption == "MARTIN") {
            return false;
        }
        if (window.hasDecoration) {
            return true;
        }
        if (window.popupWindow || window.lockScreen || window.outline || !window.managed) {
            return false;
        }
        return window.normalWindow || window.dialog;
    }

    setupForcedRoles(window) {
        window.setData(Effect.WindowForceBackgroundContrastRole, true);
        window.setData(Effect.WindowForceBlurRole, true);
    }

    cleanupForcedRoles(window) {
        window.setData(Effect.WindowForceBackgroundContrastRole, null);
        window.setData(Effect.WindowForceBlurRole, null);
    }

    opened(window) {
        if (effects.hasActiveFullScreenEffect || !Materialize.wants(window) || !window.visible) {
            return;
        }
        if (effect.isGrabbed(window, Effect.WindowAddedGrabRole)) {
            return;
        }
        this.setupForcedRoles(window);
        const dialog = window.dialog || window.modal;
        window.materializeIn = animate({
            window: window,
            curve: QEasingCurve.OutQuint,
            duration: dialog ? Math.round(this.openDuration * 0.8) : this.openDuration,
            animations: [
                { type: Effect.Scale, from: dialog ? 0.97 : 0.94 },
                { type: Effect.Translation, from: { value1: 0, value2: dialog ? 8 : 16 }, to: { value1: 0, value2: 0 } },
                { type: Effect.Opacity, from: 0 }
            ]
        });
    }

    closed(window) {
        if (effects.hasActiveFullScreenEffect || !Materialize.wants(window)) {
            return;
        }
        if (!window.visible || window.skipsCloseAnimation) {
            return;
        }
        if (effect.isGrabbed(window, Effect.WindowClosedGrabRole)) {
            return;
        }
        if (window.materializeIn) {
            cancel(window.materializeIn);
            delete window.materializeIn;
        }
        this.setupForcedRoles(window);
        window.materializeOut = animate({
            window: window,
            curve: QEasingCurve.InQuad,
            duration: this.closeDuration,
            animations: [
                { type: Effect.Scale, to: 0.96 },
                { type: Effect.Translation, to: { value1: 0, value2: 6 }, from: { value1: 0, value2: 0 } },
                { type: Effect.Opacity, to: 0 }
            ]
        });
    }

    dataChanged(window, role) {
        if (role == Effect.WindowAddedGrabRole) {
            if (window.materializeIn && effect.isGrabbed(window, role)) {
                cancel(window.materializeIn);
                delete window.materializeIn;
                this.cleanupForcedRoles(window);
            }
        } else if (role == Effect.WindowClosedGrabRole) {
            if (window.materializeOut && effect.isGrabbed(window, role)) {
                cancel(window.materializeOut);
                delete window.materializeOut;
                this.cleanupForcedRoles(window);
            }
        }
    }
}

new Materialize();
