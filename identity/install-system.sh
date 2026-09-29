#!/bin/bash
# MARTIN OS: system-wide pieces that need root.
#   sudo ./install-system.sh           install + switch the login screen to MARTIN OS
#   sudo ./install-system.sh --revert  back to Omarchy's login screen
# Omarchy's own config (/etc/sddm.conf.d/*) is left alone; ours is a separate drop-in
# that sorts after it, so removing it restores everything.
set -e
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
ID="$(cd "$(dirname "$0")" && pwd)"
CONF=/etc/sddm.conf.d/zz-martin-os.conf

if [ "$1" = "--revert" ]; then
    rm -f "$CONF"
    echo "login screen: back to Omarchy (theme files kept in /usr/share/sddm/themes/martin)"
    exit 0
fi

echo "== login screen (SDDM)"
rm -rf /usr/share/sddm/themes/martin
cp -r "$ID/sddm/martin" /usr/share/sddm/themes/martin
chmod -R a+rX /usr/share/sddm/themes/martin
printf '[Theme]\nCurrent=martin\n' > "$CONF"
echo "installed; you'll see it the next time you log out"
