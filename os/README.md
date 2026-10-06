# MARTIN OS

MARTIN OS is the default login choice; Omarchy is the fallback. Existing desktop
packages remain installed, while SDDM shows only these two sessions.

## Start with a click

1. **Explore** opens apps, files, internet settings, sound, brightness, and power controls.
2. **Arrange windows** lets you move, resize, hide, restore, and close an app without shortcuts.
3. **Missions** groups your apps around a goal. Create a mission with its name and switch by clicking.
4. **Change realm** chooses Halo, Monolith, Solace, Vanguard, Atlas, Tide, or Observatory. Controls, the orb, entry splash, and lock screen follow it.
5. **Getting started** reopens the welcome guide. **Lock screen** protects your session with your computer password.

The desktop controls and apps remain usable when Martin is reconnecting.

## Validation, 6 October 2026

Saved GUI captures cover all seven realms at 1536×864, including intent,
missions, Now, realm picker, Explore, windows, guide, system controls, entry
splash, and lock compositions. Earlier checks also covered the original four
realms at 1280×720. These captures are under
`~/diagnostics/martin-navigation-v2/full`.

The resumed session verified live MARTIN, overlay, Telegram, graphical session,
and MARTIN OS session services are active, with zero failed user units. SDDM's
installed configuration selects a dedicated directory containing exactly
MARTIN OS and Omarchy, with MARTIN OS selected by default. A fresh login remains
unverified because it would end the current desktop session.

A new isolated 1536×864 desktop passed real app preview dragging between
missions, one-click return, minimize filtering, and restore to the original
mission. A new keyboard regression check covers cycle/reverse actions, arrows,
Enter, and Escape with three real app windows. The switcher releases its
exclusive keyboard overlay before returning focus to the selected app.
Injected Alt+Tab did not fire compositor bindings in this harness, so physical
Alt+Tab and Alt-release acceptance remain a manual check. Do not treat the
switcher test as proof of the compositor shortcut.

All seven themes pass the contrast audit. Mission and realm unit checks pass.
Password unlock and the complete seven-realm interactive audit require their
own runtime evidence; saved compositions alone do not prove authentication or
hardware controls.

Reproducible checks:

```sh
node tests/os_realms.mjs
python3 -m unittest discover -s tests -p test_realm.py
cd identity && python3 -m forge check all
```

`tests/os_nested.py` starts a temporary desktop with its own HOME and runtime;
`tests/os_preview_check.py <printed-runtime>` checks only that desktop. It ends
with the test desktop locked. Use its `--stop` option to close the test compositor.

Session installation is handled by `os/bin/martin-install-sessions`, with backups
under `/var/lib/martin/session-backups`. It never restarts SDDM. The original
Omarchy Hyprland session file is retained because the fallback launches it.

Atlas, Tide, and Observatory now have implementations under `os/shell/realms`.
For the latest resumed checks and remaining validation gaps, see
`~/diagnostics/martin-resumed-checks/validation.md`.
