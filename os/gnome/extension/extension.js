import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import * as ModalDialog from 'resource:///org/gnome/shell/ui/modalDialog.js';
import {REALMS} from './realms.js';
import {LiveWallpaper} from './liveWallpaper.js';

export default class MartinRealms extends Extension {
    enable() {
        this._settings = this.getSettings();
        this._interface = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        this._a11y = new Gio.Settings({schema_id: 'org.gnome.desktop.a11y.interface'});
        this._background = new Gio.Settings({schema_id: 'org.gnome.desktop.background'});
        this._owned = [];
        this._signals = [];
        this._button = new PanelMenu.Button(0.0, 'Martin realms');
        const row = new St.BoxLayout({style_class: 'martin-indicator'});
        this._label = new St.Label({text: 'Martin', y_align: Clutter.ActorAlign.CENTER});
        this._icon = new St.Icon({icon_size: 16, style_class: 'system-status-icon'});
        row.add_child(this._icon);
        row.add_child(this._label);
        this._button.add_child(row);
        this._button.menu.addAction('Open Martin', () => this.openPanel());
        this._button.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        for (const [id, realm] of Object.entries(REALMS))
            this._button.menu.addAction(`${realm.glyph}  ${realm.name}`, () => this.setRealm(id));
        this._liveItem = new PopupMenu.PopupSwitchMenuItem('Live wallpaper', this._settings.get_boolean('live-wallpaper'));
        this._liveItem.connect('toggled', (_item, value) => this._settings.set_boolean('live-wallpaper', value));
        this._button.menu.addMenuItem(this._liveItem);
        this._button.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._button.menu.addAction('GNOME Settings', () => this._launch(['gnome-control-center']));
        this._button.menu.addAction('Restore GNOME appearance', () => this.restoreAppearance());
        Main.panel.addToStatusArea(this.uuid, this._button, 1, 'right');
        this._signals.push([this._a11y, this._a11y.connect('changed::high-contrast', () => {
            if (!this._dialog) return;
            for (const id of Object.keys(REALMS)) this._dialog.dialogLayout._dialog.remove_style_class_name(`martin-${id}`);
            if (!this._a11y.get_boolean('high-contrast')) this._dialog.dialogLayout._dialog.add_style_class_name(`martin-${this.realmId}`);
        })]);
        this._signals.push([this._settings, this._settings.connect('changed::realm', () => this.applyRealm())]);
        this._signals.push([this._settings, this._settings.connect('changed::intent', () => this.updateLabel())]);
        this._signals.push([this._settings, this._settings.connect('changed::live-wallpaper', () => {
            this._liveItem.setToggleState(this._settings.get_boolean('live-wallpaper'));
            this._wallpaper?.refresh();
        })]);
        this._wallpaper = new LiveWallpaper(this);
        this._orb = new St.Button({style_class: 'martin-orb', label: '◉',
            accessible_name: 'Ask Martin', can_focus: true, reactive: true});
        this._orb.connect('clicked', () => this.openPanel());
        Main.layoutManager.addChrome(this._orb, {trackFullscreen: true});
        const placeOrb = () => {
            const monitor = Main.layoutManager.primaryMonitor;
            if (monitor) this._orb.set_position(monitor.x + monitor.width - 92,
                monitor.y + monitor.height - 100);
        };
        this._signals.push([Main.layoutManager,
            Main.layoutManager.connect('monitors-changed', placeOrb)]);
        placeOrb();
        this.applyRealm();
    }

    get realmId() { const id = this._settings.get_string('realm'); return REALMS[id] ? id : 'forge'; }
    get liveEnabled() { return this._settings.get_boolean('live-wallpaper'); }
    get interfaceSettings() { return this._interface; }
    setRealm(id) { if (REALMS[id]) this._settings.set_string('realm', id); }

    _write(settings, key, value) {
        let record = this._owned.find(r => r.settings === settings && r.key === key);
        if (!record) {
            record = {settings, key, before: settings.get_user_value(key)};
            this._owned.push(record);
        }
        settings.set_string(key, value);
        record.applied = settings.get_value(key);
    }

    applyRealm() {
        const realm = REALMS[this.realmId];
        this._write(this._interface, 'color-scheme', realm.scheme);
        this._write(this._interface, 'accent-color', realm.accent);
        const uri = Gio.File.new_for_path(`${this.path}/wallpapers/${this.realmId}.svg`).get_uri();
        this._write(this._background, 'picture-uri', uri);
        this._write(this._background, 'picture-uri-dark', uri);
        this._write(this._background, 'picture-options', 'zoom');
        this.updateLabel();
        this._wallpaper?.refresh();
        if (this._dialog) { this._dialog.close(); this._dialog.destroy(); this._dialog = null; }
    }

    updateLabel() {
        const realm = REALMS[this.realmId];
        const intent = this._settings.get_string('intent');
        this._label.text = intent ? intent.slice(0, 28) : realm.name;
        this._icon.icon_name = {forge: 'applications-engineering-symbolic', atlas: 'mark-location-symbolic', tide: 'weather-clear-night-symbolic'}[this.realmId];
        this._button.accessible_name = `Martin, ${realm.name}${intent ? `, ${intent}` : ''}`;
    }

    restoreAppearance(stopLive = true) {
        for (const r of this._owned) {
            // Preserve changes the user made in native GNOME Settings afterward.
            if (r.applied && r.settings.get_value(r.key).equal(r.applied)) {
                if (r.before) r.settings.set_value(r.key, r.before);
                else r.settings.reset(r.key);
            }
        }
        this._owned = [];
        if (stopLive) this._settings.set_boolean('live-wallpaper', false);
    }

    openPanel() {
        if (this._dialog) { this._dialog.open(); return; }
        const realm = REALMS[this.realmId];
        const dialog = new ModalDialog.ModalDialog({styleClass: `martin-dialog${this._a11y.get_boolean('high-contrast') ? '' : ` martin-${this.realmId}`}`});
        this._dialog = dialog;
        const body = dialog.contentLayout;
        const actions = new St.BoxLayout({style_class: 'martin-actions'});
        for (const [label, command] of [['Talk to Martin', 'listen'], ['Stop Martin', 'cancel']]) {
            const action = new St.Button({label, can_focus: true, style_class: 'martin-parked'});
            action.connect('clicked', () => this._launch(['martin', command], status));
            actions.add_child(action);
        }
        body.add_child(new St.Label({text: realm.name, style_class: 'martin-title'}));
        body.add_child(new St.Label({text: realm.description, style_class: 'martin-subtitle'}));
        body.add_child(new St.Label({text: 'What are you working on?', style_class: 'martin-field-label'}));
        const intent = new St.Entry({text: this._settings.get_string('intent'), hint_text: 'Give this moment a direction', style_class: 'martin-entry', can_focus: true});
        intent.accessible_name = 'Current intent';
        body.add_child(intent);
        let next;
        if (this.realmId !== 'forge') {
            body.add_child(new St.Label({text: 'One next step', style_class: 'martin-field-label'}));
            next = new St.Entry({text: this._settings.get_string('next-step'), hint_text: 'Something you can start now', style_class: 'martin-entry', can_focus: true});
            next.accessible_name = 'Next step';
            body.add_child(next);
        }
        const parked = this._settings.get_strv('parked');
        if (this.realmId !== 'forge' && parked.length) {
            body.add_child(new St.Label({text: this.realmId === 'atlas' ? 'Other directions' : 'Return when you are ready', style_class: 'martin-field-label'}));
            for (const text of parked.slice(0, 3)) {
                const button = new St.Button({label: text, style_class: 'martin-parked', can_focus: true});
                button.connect('clicked', () => { intent.set_text(text); intent.grab_key_focus(); });
                body.add_child(button);
            }
        }
        const status = new St.Label({text: 'Enter saves your intent. Ask Martin sends it to your assistant.', style_class: 'martin-status'});
        status.clutter_text.set_line_wrap(true);
        body.add_child(status);
        body.add_child(actions);
        const save = () => {
            this._settings.set_string('intent', intent.get_text().trim().slice(0, 300));
            if (next) this._settings.set_string('next-step', next.get_text().trim().slice(0, 300));
        };
        const close = () => { dialog.close(); dialog.destroy(); this._dialog = null; };
        intent.clutter_text.connect('activate', () => { save(); close(); });
        dialog.setInitialKeyFocus(intent);
        dialog.setButtons([
            {label: 'Close', key: Clutter.KEY_Escape, action: close},
            {label: 'Park', action: () => {
                const text = intent.get_text().trim();
                if (text) this._settings.set_strv('parked', [text, ...parked.filter(p => p !== text)].slice(0, 12));
                this._settings.set_string('intent', ''); this._settings.set_string('next-step', ''); close();
            }},
            {label: 'Ask Martin', action: () => {
                save(); const text = intent.get_text().trim();
                if (!text) { status.text = 'Write an intent first.'; return; }
                const executable = GLib.find_program_in_path('martin');
                if (!executable) { status.text = 'Martin is not installed on this session’s PATH.'; return; }
                this._launch([executable, 'ask', '--quiet', text], status);
            }},
            {label: 'Save intent', default: true, action: () => { save(); close(); }},
        ]);
        dialog.open();
    }

    _launch(argv, status = null) {
        try {
            const process = Gio.Subprocess.new(argv, Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE);
            if (status) status.text = 'Sending to Martin…';
            process.communicate_utf8_async(null, null, (source, result) => {
                try {
                    source.communicate_utf8_finish(result);
                    if (status && this._dialog) status.text = source.get_successful() ? 'Sent to Martin. His response appears in your notifications.' : 'Martin could not accept this request. Check that his service is running.';
                } catch (error) { console.error(error); }
            });
        } catch (error) { if (status) status.text = error.message; else Main.notify('Martin', error.message); }
    }

    disable() {
        this._orb?.destroy(); this._orb = null;
        this._wallpaper?.destroy(); this._wallpaper = null;
        if (this._dialog) { this._dialog.close(); this._dialog.destroy(); this._dialog = null; }
        for (const [object, signal] of this._signals ?? []) object.disconnect(signal);
        this._signals = [];
        this.restoreAppearance(false);
        this._button?.destroy(); this._button = null;
        this._settings = null;
    }
}
