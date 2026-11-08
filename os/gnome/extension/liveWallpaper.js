import Clutter from 'gi://Clutter';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {REALMS} from './realms.js';

// Additive background actors: native GNOME wallpaper and overview remain intact.
export class LiveWallpaper {
    constructor(extension) {
        this.extension = extension;
        this.layers = [];
        this.generation = 0;
        this.signals = [
            [global.display, global.display.connect('in-fullscreen-changed', () => this.refresh())],
            [extension._a11y, extension._a11y.connect('changed::reduced-motion', () => this.refresh())],
            [Main.layoutManager, Main.layoutManager.connect('monitors-changed', () => this.refresh())],
            [Main.overview, Main.overview.connect('showing', () => this.refresh())],
            [Main.overview, Main.overview.connect('hidden', () => this.refresh())],
            [global.display, global.display.connect('notify::focus-window', () => { this.watchFocusedWindow(); this.refresh(); })],
            [extension.interfaceSettings, extension.interfaceSettings.connect('changed::enable-animations', () => this.refresh())],
        ];
        this.watchFocusedWindow();
    }

    watchFocusedWindow() {
        if (this.focusedWindow && this.fullscreenSignal)
            this.focusedWindow.disconnect(this.fullscreenSignal);
        this.focusedWindow = global.display.focus_window;
        this.fullscreenSignal = this.focusedWindow?.connect('notify::fullscreen', () => this.refresh()) ?? 0;
    }

    refresh() {
        this.generation++;
        for (const layer of this.layers) layer.destroy();
        this.layers = [];
        const group = Main.layoutManager._backgroundGroup;
        const focused = global.display.focus_window;
        if (!group || !this.extension.liveEnabled || Main.overview.visible ||
            (focused?.is_fullscreen() || Main.layoutManager.monitors.some((_m, index) => global.display.get_monitor_in_fullscreen(index))) || this.extension._a11y.get_string('reduced-motion') === 'reduce' || !this.extension.interfaceSettings.get_boolean('enable-animations')) return;
        const id = this.extension.realmId;
        const color = REALMS[id].motion;
        const generation = this.generation;
        for (const monitor of Main.layoutManager.monitors) {
            const layer = new St.Widget({x: monitor.x, y: monitor.y, width: monitor.width, height: monitor.height, reactive: false, clip_to_allocation: true});
            const area = new St.DrawingArea({width: monitor.width, height: monitor.height, reactive: false, opacity: 90});
            area.connect('repaint', () => {
                const cr = area.get_context();
                const w = monitor.width, h = monitor.height;
                const red = parseInt(color.slice(1, 3), 16) / 255;
                const green = parseInt(color.slice(3, 5), 16) / 255;
                const blue = parseInt(color.slice(5, 7), 16) / 255;
                cr.setSourceRGBA(red, green, blue, 0.65);
                cr.setLineWidth(1.5);
                if (id === 'forge') {
                    cr.moveTo(0, h * 0.77); cr.lineTo(w * 0.3, h * 0.74);
                    cr.lineTo(w * 0.66, h * 0.78); cr.lineTo(w, h * 0.73); cr.stroke();
                } else if (id === 'atlas') {
                    for (let i = 0; i < 6; i++) {
                        cr.save(); cr.translate(w * 0.77, h * 0.48); cr.scale(1.4, 0.7);
                        cr.arc(0, 0, w * (0.075 + i * 0.024), 0, Math.PI * 2); cr.stroke(); cr.restore();
                    }
                } else {
                    for (let i = 0; i < 7; i++) {
                        cr.setSourceRGBA(red, green, blue, 0.8 - i * 0.095);
                        cr.moveTo(w * (0.68 - i * 0.028), h * (0.64 + i * 0.038));
                        cr.curveTo(w * 0.66, h * (0.69 + i * 0.04), w * 0.78, h * (0.72 + i * 0.04), w * (0.76 + i * 0.029), h * (0.64 + i * 0.038)); cr.stroke();
                    }
                }
                cr.$dispose();
            });
            layer.add_child(area);
            group.add_child(layer);
            this.layers.push(layer);
            const animate = forward => {
                if (generation !== this.generation) return;
                area.ease({opacity: forward ? 165 : 55, translation_y: forward ? 8 : -8,
                    duration: id === 'forge' ? 8500 : 14000,
                    mode: Clutter.AnimationMode.EASE_IN_OUT_SINE,
                    onComplete: () => animate(!forward)});
            };
            animate(true);
        }
    }

    destroy() {
        if (this.focusedWindow && this.fullscreenSignal)
            this.focusedWindow.disconnect(this.fullscreenSignal);
        this.focusedWindow = null;
        this.fullscreenSignal = 0;
        this.generation++;
        for (const [object, signal] of this.signals) object.disconnect(signal);
        this.signals = [];
        for (const layer of this.layers) layer.destroy();
        this.layers = [];
    }
}
