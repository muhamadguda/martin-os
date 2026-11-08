# Martin OS — GNOME realms

A separate GNOME 50 Wayland login session alongside Martin's existing Hyprland session. Native overview, app grid, workspaces, window management, calendar, Quick Settings, notifications, and Settings remain GNOME components.

## Three live realms

- **Forge:** warm basalt, ember seam, one current intent.
- **Atlas:** light paper, moving contour lines, intent plus next step and parked directions.
- **Tide:** moonlit water with fading moving reflections, intent plus next step and a return list.

Click the realm indicator in the top panel to switch realms or open Martin. Enter or **Save intent** keeps your intent visible in the panel. **Park** stores a direction for later. **Ask Martin** sends your typed intent through the installed Martin CLI. This last action requires the existing Martin service; automated tests do not send requests to the real assistant.

The motion is an additive, noninteractive actor behind application windows. Cairo draws the geometry; the compositor animates position and opacity. Motion stops for overview, fullscreen windows, disabled animations, or the accessibility reduced-motion preference. The menu can switch live wallpaper off. Native high-contrast mode uses the native dialog colors.

## Login

GDM is configured for the **next boot only**, with **Martin OS (GNOME)** and the existing **MARTIN OS** Hyprland session available. No desktop is stopped or rebooted by these installers. GDM is necessary for GNOME's built-in screen lock.

Save open projects before rebooting. On the login screen, select your user, use the session gear to select **Martin OS (GNOME)**, then log in. A full GDM login and lock/unlock cycle must be verified after reboot; nested tests cannot establish that.

## Isolation and restore

GNOME uses `~/.config/martin-gnome` and a separate `martingnome` dconf database. Ordinary app configurations are shared through symlinks; desktop, GTK, autostart, portal, and environment settings are isolated. Hyprland configuration and appearance are untouched.

Disabling Martin Realms restores appearance settings it still owns, without overwriting subsequent changes made through GNOME Settings. The menu also offers **Restore GNOME appearance**.

## Install / verify

```sh
python3 os/gnome/install.py
pkexec /usr/bin/bash /home/guda/src/martin/os/gnome/prepare-gdm.sh
python3 os/gnome/run-proof.py
```

The test runs real GNOME in a private D-Bus session and temporary settings. Captures, the runtime log, and `result.json` are written under `~/diagnostics/martin-gnome/`. The result is removed before each run so a failed run cannot leave a stale passing artifact.

To return the next boot to the previous display manager, without ending the active desktop:

```sh
pkexec /usr/bin/systemctl disable gdm.service
pkexec /usr/bin/systemctl enable sddm.service
```

The design includes an actual Claude brief review and screenshot critique in `design/`.
