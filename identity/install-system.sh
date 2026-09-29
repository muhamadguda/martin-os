#!/bin/bash
# MARTIN OS: system-wide pieces that need root.
#   sudo ./install-system.sh           login screen (SDDM) + boot/disk-unlock screen (Plymouth)
#   sudo ./install-system.sh --login   login screen only
#   sudo ./install-system.sh --revert  back to Omarchy's login and boot screens
# Omarchy's own files are left alone: the login screen is a separate SDDM drop-in
# that sorts after Omarchy's, and the boot theme is a separate Plymouth theme.
set -e
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
ID="$(cd "$(dirname "$0")" && pwd)"
CONF=/etc/sddm.conf.d/zz-martin-os.conf

rebuild_initramfs() {
    echo "rebuilding the boot image (takes a minute)…"
    if command -v limine-mkinitcpio >/dev/null; then limine-mkinitcpio; else mkinitcpio -P; fi
}

if [ "$1" = "--revert" ]; then
    rm -f "$CONF"
    plymouth-set-default-theme omarchy
    rebuild_initramfs
    echo "reverted: Omarchy login and boot screens (MARTIN theme files kept)"
    exit 0
fi

echo "== login screen (SDDM)"
[ -f "$ID/sddm/martin/Main.qml" ] && [ -f "$ID/sddm/martin/Orb.qml" ] || { echo "run ./build.sh first"; exit 1; }
rm -rf /usr/share/sddm/themes/martin
cp -r "$ID/sddm/martin" /usr/share/sddm/themes/martin
chmod -R a+rX /usr/share/sddm/themes/martin
printf '[Theme]\nCurrent=martin\n' > "$CONF"
echo "login screen installed (defaults to the Plasma session)"

[ "$1" = "--login" ] && exit 0

echo "== boot / disk unlock screen (Plymouth)"
[ -f "$ID/plymouth/martin/martin.script" ] && [ -f "$ID/plymouth/martin/logo.png" ] || { echo "run ./build.sh first"; exit 1; }
rm -rf /usr/share/plymouth/themes/martin
cp -r "$ID/plymouth/martin" /usr/share/plymouth/themes/martin
chown -R root:root /usr/share/plymouth/themes/martin
chmod -R a+rX,go-w /usr/share/plymouth/themes/martin
plymouth-set-default-theme martin
rebuild_initramfs
echo "boot screen installed; you'll see it on the next boot"
echo "note: 'omarchy theme set' may switch the boot screen back to Omarchy's"
