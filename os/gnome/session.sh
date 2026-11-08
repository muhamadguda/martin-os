#!/usr/bin/env bash
set -euo pipefail
# Separate native GNOME session, not the Hyprland/Quickshell shell.
export XDG_CONFIG_HOME="$HOME/.config/martin-gnome"
export DCONF_PROFILE="$XDG_CONFIG_HOME/dconf-profile"
export XDG_CURRENT_DESKTOP=GNOME
export XDG_SESSION_DESKTOP=gnome
export XDG_SESSION_TYPE=wayland
export MARTIN_GNOME_SESSION=1
unset MARTIN_OS_SESSION HYPRLAND_INSTANCE_SIGNATURE QT_STYLE_OVERRIDE QT_QPA_PLATFORMTHEME GTK_THEME
export PATH="$HOME/.local/bin:$PATH"
# Configure the same database the real session uses, on every login.
# A prepared/nested session is not proof that this database is enabled.
python3 /home/guda/src/martin/os/gnome/install.py
systemctl --user unset-environment MARTIN_OS_SESSION HYPRLAND_INSTANCE_SIGNATURE QT_STYLE_OVERRIDE QT_QPA_PLATFORMTHEME GTK_THEME
dbus-update-activation-environment --systemd XDG_CONFIG_HOME DCONF_PROFILE XDG_CURRENT_DESKTOP XDG_SESSION_DESKTOP XDG_SESSION_TYPE MARTIN_GNOME_SESSION PATH
exec /usr/bin/gnome-session --session=gnome
