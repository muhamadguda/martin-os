#!/bin/bash
# Undo ./apply.sh: restore the look from before MARTIN OS (the oldest full backup; later
# applies and the partial panel/dock backups beside it would bring MARTIN back) and remove
# the lock/logout switch. The installed packages stay available in System Settings.
#   ./revert.sh [backup-dir]
set -e
C=${XDG_CONFIG_HOME:-$HOME/.config}
B=${1:-$(ls -d "$C"/martin-os-backup/[0-9]*/ 2>/dev/null | sort | head -1)}
[ -d "$B" ] || { echo "no backup found in $C/martin-os-backup"; exit 1; }
echo "restoring $B"

for svc in plasma-kwin_wayland plasma-ksmserver; do
    rm -f "$C/systemd/user/$svc.service.d/martin-os.conf"
    rmdir "$C/systemd/user/$svc.service.d" 2>/dev/null || true
done
systemctl --user daemon-reload

systemctl --user stop plasma-plasmashell
for f in "$B"/*; do cp -a "$f" "$C/"; done
# Files that didn't exist before apply: drop the keys we added.
[ -f "$B/breezerc" ] || rm -f "$C/breezerc"
[ -f "$B/ksplashrc" ] || rm -f "$C/ksplashrc"
for f in plasma_workspace.notifyrc ksmserver.notifyrc spectacle.notifyrc; do [ -f "$B/$f" ] || rm -f "$C/$f"; done

scheme=$(kreadconfig6 --file kdeglobals --group General --key ColorScheme)
[ -n "$scheme" ] && plasma-apply-colorscheme "$scheme" >/dev/null 2>&1 || true
cursor=$(kreadconfig6 --file kcminputrc --group Mouse --key cursorTheme)
[ -n "$cursor" ] && plasma-apply-cursortheme "$cursor" >/dev/null 2>&1 || true
qdbus6 org.kde.KWin /KWin reconfigure >/dev/null 2>&1 || true
# The browser theme: drop it from Chromium's extension list.
sed -i -E "s#,?[^,=]*/identity/chromium/MartinOS##; /^--load-extension=$/d" "$C/chromium-flags.conf" 2>/dev/null || true
qdbus6 org.kde.KWin /Effects org.kde.kwin.Effects.unloadEffect martin_materialize >/dev/null 2>&1 || true
qdbus6 org.kde.KWin /Effects org.kde.kwin.Effects.loadEffect scale >/dev/null 2>&1 || true
systemctl --user start plasma-plasmashell
echo "reverted. Log out and back in to reset the lock/logout screens and splash."
