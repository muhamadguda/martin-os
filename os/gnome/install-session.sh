#!/usr/bin/env bash
set -euo pipefail
[[ $EUID == 0 ]] || { echo 'Root is required to add the login session.' >&2; exit 1; }
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
desktop="$ROOT/martin-gnome.desktop"
# SDDM currently uses Martin's dedicated session directory.
install -d -m 755 /usr/local/share/martin/wayland-sessions
install -m 644 "$desktop" /usr/local/share/martin/wayland-sessions/martin-gnome.desktop
install -m 644 "$desktop" /usr/share/wayland-sessions/martin-gnome.desktop
echo 'Added Martin OS (GNOME). Existing session entries and login default are unchanged.'
