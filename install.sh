#!/bin/bash
# Install/refresh MARTIN for this user: launchers, services, desktop entries, widget.
# Idempotent. Runtime data (models, voices, venv) lives in ~/.local/share/martin and
# MARTIN's home (persona, memory, logs, artifacts) in ~/Martin; neither is touched here.
set -e
cd "$(dirname "$0")"
REPO=$PWD
mkdir -p ~/.local/bin ~/.config/systemd/user ~/.local/share/applications
for f in bin/*; do ln -sfn "$REPO/$f" ~/.local/bin/"$(basename "$f")"; done
cp units/*.service ~/.config/systemd/user/
cp units/*.desktop ~/.local/share/applications/ 2>/dev/null || true
./build.sh
kpackagetool6 -t Plasma/Applet -u plasmoid >/dev/null 2>&1 || kpackagetool6 -t Plasma/Applet -i plasmoid
systemctl --user daemon-reload
systemctl --user enable --now martin.service martin-overlay.service martin-island.service
systemctl --user enable martin-boot.service
echo "MARTIN installed. Restart the shell to reload the widget: systemctl --user restart plasma-plasmashell"
