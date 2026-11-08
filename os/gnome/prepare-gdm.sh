#!/usr/bin/env bash
set -euo pipefail
[[ $EUID == 0 ]] || exit 1
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
"$ROOT/install-session.sh"
# GDM uses the standard directory rather than SDDM's private directory.
install -m 644 /usr/local/share/martin/wayland-sessions/martin-os.desktop /usr/share/wayland-sessions/martin-os.desktop
# Change only the next boot's display manager. Never stop the current one.
systemctl disable sddm.service
systemctl enable gdm.service
echo 'GDM selected for next boot; current SDDM and desktop remain running.'
