#!/bin/bash
# MARTIN OS identity: install (as links, so rebuilding updates in place) and switch on.
# Everything is per-user; nothing needs sudo. A backup of the current look goes to
# ~/.config/martin-os-backup/<timestamp>/ and ./revert.sh restores the latest one.
#
#   ./apply.sh            install + apply
#   ./apply.sh --install  install only (theme shows up in System Settings)
set -e
cd "$(dirname "$0")"
ID=$PWD
D=${XDG_DATA_HOME:-$HOME/.local/share}
C=${XDG_CONFIG_HOME:-$HOME/.config}

link() { mkdir -p "$(dirname "$2")"; ln -sfn "$1" "$2"; }

echo "== install"
link "$ID/colors/MartinOS.colors"                 "$D/color-schemes/MartinOS.colors"
link "$ID/desktoptheme/MartinOS"                  "$D/plasma/desktoptheme/MartinOS"
link "$ID/aurorae/MartinOS"                       "$D/aurorae/themes/MartinOS"
link "$ID/lookandfeel/org.martin.os.desktop"      "$D/plasma/look-and-feel/org.martin.os.desktop"
link "$ID/shell/org.martin.os"                    "$D/plasma/shells/org.martin.os"
link "$ID/wallpaper/MartinOS"                     "$D/wallpapers/MartinOS"
link "$ID/cursors/MartinOS"                       "$D/icons/MartinOS"
link "$ID/icons/MartinOS-Icons"                   "$D/icons/MartinOS-Icons"
link "$ID/sounds/MartinOS"                        "$D/sounds/MartinOS"
link "$ID/konsole/MartinOS.colorscheme"           "$D/konsole/MartinOS.colorscheme"
cp -f "$ID/konsole/MartinOS.profile"              "$D/konsole/MartinOS.profile"   # Konsole rewrites profiles
link "$ID/kwin/effects/martin_materialize"        "$D/kwin-wayland/effects/martin_materialize"
link "$ID/kwin/effects/martin_materialize"        "$D/kwin/effects/martin_materialize"
link "$ID/plasmoid-horizon"                       "$D/plasma/plasmoids/org.martin.horizon"
link "$ID/plasmoid-launcher"                      "$D/plasma/plasmoids/org.martin.launcher"
[ "$1" = "--install" ] && { echo "installed (not applied)"; exit 0; }

echo "== backup"
B="$C/martin-os-backup/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$B"
for f in kdeglobals plasmarc kwinrc kcminputrc ksplashrc konsolerc breezerc kscreenlockerrc plasmashellrc \
         plasma_workspace.notifyrc ksmserver.notifyrc spectacle.notifyrc plasmaparc \
         plasma-org.kde.plasma.desktop-appletsrc; do
    [ -f "$C/$f" ] && cp -a "$C/$f" "$B/"
done
echo "$B"

echo "== appearance"
# A custom accent colour (Omarchy's KDE bridge sets one) overrides every scheme's
# highlight; drop it so MARTIN's cyan wins. Re-applying via another scheme forces a
# full rewrite of the colour groups.
kwriteconfig6 --file kdeglobals --group General --key AccentColor --delete
kwriteconfig6 --file kdeglobals --group General --key LastUsedCustomAccentColor --delete
plasma-apply-colorscheme BreezeDark >/dev/null 2>&1 || true
plasma-apply-colorscheme MartinOS >/dev/null 2>&1 || true
plasma-apply-desktoptheme MartinOS >/dev/null 2>&1 || true
plasma-apply-cursortheme MartinOS >/dev/null 2>&1 || true
plasma-apply-wallpaperimage "$D/wallpapers/MartinOS" >/dev/null 2>&1 || true
kwriteconfig6 --file kdeglobals --group KDE --key LookAndFeelPackage org.martin.os.desktop
# Widgets: the MARTIN Kvantum style (tools/make_kvantum.py) when Kvantum is installed.
if [ -e /usr/lib/qt6/plugins/styles/libkvantum.so ] || pacman -Q kvantum >/dev/null 2>&1; then
    mkdir -p "$C/Kvantum"; ln -sfn "$ID/kvantum/MartinOS" "$C/Kvantum/MartinOS"
    kwriteconfig6 --file "$C/Kvantum/kvantum.kvconfig" --group General --key theme MartinOS
    kwriteconfig6 --file kdeglobals --group KDE --key widgetStyle kvantum
else
    kwriteconfig6 --file kdeglobals --group KDE --key widgetStyle Breeze
fi
kwriteconfig6 --file kdeglobals --group Icons --key Theme MartinOS-Icons   # folders, places, deck apps; rest is breeze-dark
[ -x /usr/lib/plasma-changeicons ] && /usr/lib/plasma-changeicons MartinOS-Icons >/dev/null 2>&1 || true
kwriteconfig6 --file ksplashrc --group KSplash --key Theme org.martin.os.desktop
kwriteconfig6 --file ksplashrc --group KSplash --key Engine KSplashQML
kwriteconfig6 --file kdeglobals --group Sounds --key Theme MartinOS
kwriteconfig6 --file kdeglobals --group Sounds --key Enable true
# Plasma ships these events silent; MARTIN gives the session a voice: ignition on login,
# a falling chord on logout and lock, rising on unlock, a shutter on screenshots.
kwriteconfig6 --file plasma_workspace.notifyrc --group Event/startkde --key Action Sound
kwriteconfig6 --file plasma_workspace.notifyrc --group Event/exitkde --key Action Sound
kwriteconfig6 --file ksmserver.notifyrc --group Event/locked --key Action Sound
kwriteconfig6 --file ksmserver.notifyrc --group Event/locked --key Sound service-logout
kwriteconfig6 --file ksmserver.notifyrc --group Event/unlocked --key Action Sound
kwriteconfig6 --file ksmserver.notifyrc --group Event/unlocked --key Sound service-login
kwriteconfig6 --file spectacle.notifyrc --group Event/newScreenshotSaved --key Action "Popup|Sound"
kwriteconfig6 --file spectacle.notifyrc --group Event/newScreenshotSaved --key Sound screen-capture
kwriteconfig6 --file plasmaparc --group General --key AudioFeedback true

echo "== type"
kwriteconfig6 --file kdeglobals --group General --key font "Inter Variable,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"
kwriteconfig6 --file kdeglobals --group General --key menuFont "Inter Variable,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"
kwriteconfig6 --file kdeglobals --group General --key toolBarFont "Inter Variable,9,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"
kwriteconfig6 --file kdeglobals --group General --key smallestReadableFont "Inter Variable,8,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"
kwriteconfig6 --file kdeglobals --group General --key fixed "JetBrainsMono Nerd Font,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"
kwriteconfig6 --file kdeglobals --group WM --key activeFont "Inter Variable,10,-1,5,500,0,0,0,0,0,0,0,0,0,0,1"

echo "== chromium (MARTIN browser theme, next launch)"
F="$C/chromium-flags.conf"
if [ -f "$F" ] && ! grep -q "identity/chromium/MartinOS" "$F"; then
    if grep -q '^--load-extension=' "$F"; then
        sed -i "s#^--load-extension=\(.*\)#--load-extension=\1,$ID/chromium/MartinOS#" "$F"
    else
        echo "--load-extension=$ID/chromium/MartinOS" >> "$F"
    fi
fi

echo "== glass (semi-transparent surfaces)"
# Qt menus in every app: translucent + blurred.
kwriteconfig6 --file breezerc --group Style --key MenuOpacity 78
# Window decoration: native Breeze (C++, fast), restyled: centred title, no separators,
# a wide, soft, deep-blue shadow, a bit larger buttons.
kwriteconfig6 --file breezerc --group Common --key OutlineIntensity OutlineOff
kwriteconfig6 --file breezerc --group Common --key ShadowSize ShadowLarge
kwriteconfig6 --file breezerc --group Common --key ShadowStrength 190
kwriteconfig6 --file breezerc --group Common --key ShadowColor 3,6,20
kwriteconfig6 --file breezerc --group Windeco --key TitleAlignment AlignCenterFullWidth
kwriteconfig6 --file breezerc --group Windeco --key DrawTitleBarSeparator false
kwriteconfig6 --file breezerc --group Windeco --key DrawBorderOnMaximizedWindows false
kwriteconfig6 --file breezerc --group Windeco --key ButtonSize ButtonDefault
kwriteconfig6 --file breezerc --group Windeco --key BorderSize BorderNone
# The MARTIN decoration (Aurorae, tools/make_aurorae.py): chamfered title bar with the
# deck's accents. Breeze stays configured above as the fallback (MARTIN_DECO=breeze).
if [ "${MARTIN_DECO:-martin}" = "breeze" ]; then
    kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key library org.kde.breeze
    kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key theme Breeze
else
    kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key library org.kde.kwin.aurorae
    kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key theme __aurorae__svg__MartinOS
fi
kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key BorderSize None
kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key BorderSizeAuto false
# Panel: always translucent (0 adaptive, 1 opaque, 2 translucent).
for p in $(grep -oE '^\[PlasmaViews\]\[Panel [0-9]+\]$' "$C/plasmashellrc" | grep -oE '[0-9]+'); do
    kwriteconfig6 --file plasmashellrc --group PlasmaViews --group "Panel $p" --key panelOpacity 2
done
# Konsole: MARTIN profile by default.
kwriteconfig6 --file konsolerc --group "Desktop Entry" --key DefaultProfile MartinOS.profile

echo "== motion (snappy, GPU-cheap)"
kwriteconfig6 --file kdeglobals --group KDE --key AnimationDurationFactor 0.7
kwriteconfig6 --file kwinrc --group Plugins --key scaleEnabled false
kwriteconfig6 --file kwinrc --group Plugins --key martin_materializeEnabled true
kwriteconfig6 --file kwinrc --group Plugins --key blurEnabled true
kwriteconfig6 --file kwinrc --group Plugins --key contrastEnabled true
kwriteconfig6 --file kwinrc --group Effect-blur --key BlurStrength 7
kwriteconfig6 --file kwinrc --group Effect-blur --key NoiseStrength 2
kwriteconfig6 --file kwinrc --group Plugins --key slidingpopupsEnabled true
# Motion: jelly windows (soft wobble while dragging/resizing, not on open/close, which
# Materialize owns), Magic Lamp into the deck icon, the maximize morph, and a 3D cover
# switcher on Alt+Tab.
kwriteconfig6 --file kwinrc --group Plugins --key wobblywindowsEnabled true
kwriteconfig6 --file kwinrc --group Effect-wobblywindows --key Stiffness 8
kwriteconfig6 --file kwinrc --group Effect-wobblywindows --key Drag 85
kwriteconfig6 --file kwinrc --group Effect-wobblywindows --key MoveFactor 10
kwriteconfig6 --file kwinrc --group Effect-wobblywindows --key MoveWobble true
kwriteconfig6 --file kwinrc --group Effect-wobblywindows --key ResizeWobble true
kwriteconfig6 --file kwinrc --group Effect-wobblywindows --key OpenEffect false
kwriteconfig6 --file kwinrc --group Effect-wobblywindows --key CloseEffect false
kwriteconfig6 --file kwinrc --group Plugins --key magiclampEnabled true
kwriteconfig6 --file kwinrc --group Plugins --key squashEnabled false
kwriteconfig6 --file kwinrc --group Effect-magiclamp --key AnimationDuration 320
kwriteconfig6 --file kwinrc --group Plugins --key maximizeEnabled true
kwriteconfig6 --file kwinrc --group TabBox --key LayoutName coverswitch
kwriteconfig6 --file kwinrc --group TabBox --key HighlightWindows true
qdbus6 org.kde.KWin /KWin reconfigure >/dev/null 2>&1 || true
qdbus6 org.kde.KWin /Effects org.kde.kwin.Effects.unloadEffect scale >/dev/null 2>&1 || true
qdbus6 org.kde.KWin /Effects org.kde.kwin.Effects.loadEffect martin_materialize >/dev/null 2>&1 || true

echo "== lock screen (takes effect at next login)"
# The logout screen comes with the global theme. The lock screen lives in a shell
# package: kscreenlocker_greet is started by KWin and picks its shell from
# PLASMA_DEFAULT_SHELL, so setting it for KWin's service only swaps in MARTIN's lock
# screen without touching plasmashell or your panel layout.
mkdir -p "$C/systemd/user/plasma-kwin_wayland.service.d"
printf '[Service]\nEnvironment=PLASMA_DEFAULT_SHELL=org.martin.os\n' > "$C/systemd/user/plasma-kwin_wayland.service.d/martin-os.conf"
systemctl --user daemon-reload

echo "== refresh"
rm -rf "$HOME/.cache/plasma_theme_"* "$HOME/.cache/plasma-svgelements"*
systemctl --user restart plasma-plasmashell
sleep 6

echo "== the Command Deck"
qdbus6 org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript "$(cat "$ID/panel-layout.js")"
echo "MARTIN OS applied. Log out and back in for the splash, lock and logout screens."
echo "Undo: $ID/revert.sh"
