import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as Scripting from 'resource:///org/gnome/shell/ui/scripting.js';

Gio._promisify(Shell.Screenshot.prototype, 'screenshot', 'screenshot_finish');
function check(value, message) { if (!value) throw new Error(message); }
async function capture(path) {
    const stream = Gio.File.new_for_path(path).replace(null, false, Gio.FileCreateFlags.REPLACE_DESTINATION, null);
    await new Shell.Screenshot().screenshot(false, stream);
    stream.close(null);
}
function descendants(actor) {
    return [actor, ...actor.get_children().flatMap(descendants)];
}
function panelEntries(extension) {
    return descendants(extension._dialog.dialogLayout).filter(a => a instanceof St.Entry);
}
function press(extension, label) {
    const button = descendants(extension._dialog.dialogLayout).find(a => a instanceof St.Button && a.label === label);
    check(button, `Missing action ${label}`);
    button.emit('clicked', 1);
}
export async function run() {
    for (let attempt = 0; attempt < 30; attempt++) {
        if (Main.extensionManager.lookup('martin-gnome@martin.local')?.stateObj?._button) break;
        await Scripting.sleep(500);
    }
    Main.overview.hide();
    await Scripting.sleep(800);
    const record = Main.extensionManager.lookup('martin-gnome@martin.local');
    check(record?.stateObj?._button, `Extension did not enable: ${record?.error}`);
    const extension = record.stateObj;
    check(extension._orb?.get_parent(), 'Martin orb is not on the desktop');
    extension._orb.emit('clicked', 1);
    check(extension._dialog, 'Orb did not open Martin');
    extension._dialog.close(); extension._dialog.destroy(); extension._dialog = null;
    const output = GLib.getenv('MARTIN_GNOME_PROOF_DIR');
    const realms = [];
    for (const id of ['forge', 'atlas', 'tide']) {
        extension.setRealm(id);
        await Scripting.sleep(900);
        check(extension.realmId === id, 'Realm state failed');
        check(extension._wallpaper.layers.length === Main.layoutManager.monitors.length, 'Live wallpaper monitor count');
        const actor = extension._wallpaper.layers[0].get_children()[0];
        await capture(`${output}/${id}-motion-before.png`);
        const initial = actor.opacity;
        await Scripting.sleep(1800);
        check(actor.opacity !== initial, `${id} wallpaper did not animate`);
        await capture(`${output}/${id}-desktop.png`);
        extension.openPanel();
        await Scripting.sleep(400);
        check(extension._dialog?.state !== undefined, 'Intent panel missing');
        await capture(`${output}/${id}-panel.png`);
        extension._dialog.close(); extension._dialog.destroy(); extension._dialog = null;
        realms.push({id, liveMotion: true, initialOpacity: initial, finalOpacity: actor.opacity, intentPanelOpened: true});
    }
    extension.openPanel(); await Scripting.sleep(300);
    panelEntries(extension)[0].set_text('Make a tune');
    panelEntries(extension)[1].set_text('Open Nota');
    press(extension, 'Save intent'); await Scripting.sleep(200);
    check(extension._settings.get_string('intent') === 'Make a tune', 'Save intent action failed');
    extension.openPanel(); await Scripting.sleep(200);
    check(panelEntries(extension)[0].get_text() === 'Make a tune', 'Panel did not reopen saved intent');
    press(extension, 'Park'); await Scripting.sleep(200);
    check(extension._settings.get_strv('parked').includes('Make a tune'), 'Park action failed');
    check(extension._settings.get_string('intent') === '', 'Park did not clear intent');
    await Scripting.createTestWindow({width: 640, height: 480, textInput: true});
    await Scripting.waitTestWindows(); await Scripting.sleep(1000);
    print('WINDOWS ' + JSON.stringify(global.get_window_actors().map(a => ({title:a.meta_window.get_title(), cls:a.meta_window.get_wm_class()}))));
    const window = global.get_window_actors().map(a => a.meta_window).find(w => !w.is_override_redirect());
    check(window, 'Native application window missing');
    Main.activateWindow(window); window.focus(global.get_current_time()); await Scripting.sleep(400);
    window.make_fullscreen(); await Scripting.sleep(1200);
    print(`FULLSCREEN window=${window.is_fullscreen()} focused=${global.display.focus_window?.get_title()} monitor=${global.display.get_monitor_in_fullscreen(0)} layers=${extension._wallpaper.layers.length}`);
    check(extension._wallpaper.layers.length === 0, 'Fullscreen did not pause motion');
    window.unmake_fullscreen(); await Scripting.sleep(400);
    check(extension._wallpaper.layers.length > 0, 'Fullscreen exit did not resume motion');
    await Scripting.destroyTestWindows(); await Scripting.sleep(300);
    Main.panel.statusArea.quickSettings.menu.open(); await Scripting.sleep(200);
    check(Main.panel.statusArea.quickSettings.menu.isOpen, 'Native quick settings did not open');
    await capture(`${output}/native-quick-settings.png`);
    Main.panel.statusArea.quickSettings.menu.close();
    Main.panel.statusArea.dateMenu.menu.open(); await Scripting.sleep(200);
    check(Main.panel.statusArea.dateMenu.menu.isOpen, 'Native calendar did not open');
    Main.panel.statusArea.dateMenu.menu.close();
    check(Main.panel.statusArea.quickSettings && Main.panel.statusArea.dateMenu, 'Native panel controls missing');
    Main.overview.show(); await Scripting.sleep(800);
    check(Main.overview.visible && extension._wallpaper.layers.length === 0, 'Overview or animation pause failed');
    await capture(`${output}/native-overview.png`);
    Main.overview.hide(); await Scripting.sleep(800);
    extension._interface.set_boolean('enable-animations', false); await Scripting.sleep(100);
    check(extension._wallpaper.layers.length === 0, 'Reduced motion not respected');
    extension._interface.set_boolean('enable-animations', true); await Scripting.sleep(100);
    check(extension._wallpaper.layers.length > 0, 'Motion did not resume');
    extension._a11y.set_string('reduced-motion', 'reduce'); await Scripting.sleep(100);
    check(extension._wallpaper.layers.length === 0, 'Accessibility reduced motion not respected');
    extension._a11y.set_string('reduced-motion', 'no-preference'); await Scripting.sleep(100);
    extension._a11y.set_boolean('high-contrast', true);
    extension.openPanel(); await Scripting.sleep(200);
    check(!extension._dialog.dialogLayout._dialog.has_style_class_name('martin-tide'), 'High contrast did not use native dialog colors');
    extension._a11y.set_boolean('high-contrast', false); await Scripting.sleep(100);
    check(extension._dialog.dialogLayout._dialog.has_style_class_name('martin-tide'), 'Realm colors did not return');
    extension._dialog.close(); extension._dialog.destroy(); extension._dialog = null;
    const owned = extension._owned.map(r => ({settings: r.settings, key: r.key, before: r.before}));
    extension._interface.set_string('accent-color', 'purple');
    Main.extensionManager.disableExtension(extension.uuid); await Scripting.sleep(500);
    for (const r of owned) {
        if (r.key === 'accent-color') { check(r.settings.get_string(r.key) === 'purple', 'Native user change overwritten'); continue; }
        const current = r.settings.get_user_value(r.key);
        check((!current && !r.before) || (current && r.before && current.equal(r.before)), `Appearance restoration failed: ${r.key}`);
    }
    const result = {passed: true, realms, nativeOverviewPreserved: true, nativeQuickSettingsAndDateMenuPresent: true,
        reducedMotionAndOverviewPause: true, fullscreenPauseAndResume: true, intentSaveReopenAndPark: true,
        nativeAppWindowAndQuickSettingsAndCalendarOpened: true, disableRestoresSettings: true, preservesSubsequentNativeChanges: true, nativeHighContrastColors: true, freshLoginVerified: false,
        physicalPointerAndScreenReaderVerified: false};
    GLib.file_set_contents(`${output}/result.json`, JSON.stringify(result, null, 2));
    print('PASS Martin GNOME realms runtime');
}
