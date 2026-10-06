#!/bin/bash
# MARTIN OS theme switcher. Every surface, one command:
#   ./theme.sh list
#   ./theme.sh halo|monolith|solace|vanguard   build if needed, install (links), apply
#   ./theme.sh horizon                          back to the original Command Deck (apply.sh)
#   ./theme.sh current
# Kept as they are in every theme: the orb, artifacts, boot splash, login and lock screens.
# A backup of the look goes to ~/.config/martin-os-backup/<timestamp>-theme/ first.
set -e
cd "$(dirname "$0")"
ID=$PWD
D=${XDG_DATA_HOME:-$HOME/.local/share}
C=${XDG_CONFIG_HOME:-$HOME/.config}
STATE="$C/martin/theme"
T=${1:-list}

link() { mkdir -p "$(dirname "$2")"; ln -sfn "$1" "$2"; }

case "$T" in
  list) python3 -m forge list; echo "horizon    Horizon    The original Command Deck (cyan HUD)"; exit 0 ;;
  current) cat "$STATE" 2>/dev/null || echo horizon; exit 0 ;;
  horizon)
    # remove the shell panel, then let apply.sh rebuild the deck on a fresh bottom panel
    qdbus6 org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript '
      panels().forEach(function (p) { var m = false; p.widgets().forEach(function (w) { if (w.type === "org.martin.shell") m = true; }); if (m) p.remove(); });
      if (!panels().some(function (p) { return p.location === "bottom"; })) { var p = new Panel("org.kde.panel"); p.location = "bottom"; }' >/dev/null || true
    ./apply.sh
    mkdir -p "$(dirname "$STATE")"; echo horizon > "$STATE"
    exit 0 ;;
esac

eval "$(python3 - "$T" <<'EOF'
import sys, shlex
sys.path.insert(0, ".")
from forge.themes import get
t = get(sys.argv[1])
v = dict(KNAME=t["kname"], NAME=t["name"], LAYOUT=t["shell"]["layout"], THICK=t["shell"]["thickness"],
         UI=t["type"]["ui"], MONO=t["type"]["mono"], SIZE=t["type"]["size"], DARK=int(t["dark"]),
         FACTOR=t["motion"]["factor"], WOBBLY=str(t["motion"]["wobbly"]).lower(),
         LAMP=str(t["motion"]["magiclamp"]).lower(), MATERIALIZE=str(t["motion"]["materialize"]).lower(),
         BLUR=t["material"]["blur"], NOISE=t["material"]["noise"], MENUOP=t["material"]["menuOpacity"],
         TERM=t["type"]["termSize"])
for k, x in v.items():
    print(f"{k}={shlex.quote(str(x))}")
EOF
)"
TD="$ID/themes/$T"

echo "== build $NAME"
python3 -m forge build "$T" >/dev/null
[ -d "$TD/sounds/ui" ] || ~/.local/share/martin/venv/bin/python -m forge sounds "$T" >/dev/null
[ -f "$TD/wallpaper/$KNAME/contents/images/1920x1080.png" ] || python3 -m forge wallpaper "$T" >/dev/null

echo "== install"
link "$TD/colors/$KNAME.colors"            "$D/color-schemes/$KNAME.colors"
link "$TD/desktoptheme/$KNAME"             "$D/plasma/desktoptheme/$KNAME"
link "$TD/aurorae/$KNAME"                  "$D/aurorae/themes/$KNAME"
link "$TD/wallpaper/$KNAME"                "$D/wallpapers/$KNAME"
link "$TD/konsole/$KNAME.colorscheme"      "$D/konsole/$KNAME.colorscheme"
cp -f "$TD/konsole/$KNAME.profile"         "$D/konsole/$KNAME.profile"
mkdir -p "$C/Kvantum"; link "$TD/kvantum/$KNAME" "$C/Kvantum/$KNAME"
link "$ID/plasmoid-shell"                  "$D/plasma/plasmoids/org.martin.shell"
ln -sfn "../../../themes/$T/shell/Tokens.qml" "$ID/plasmoid-shell/contents/ui/Tokens.qml"
ln -sfn "../../../themes/$T/sounds/ui"        "$ID/plasmoid-shell/contents/ui/sfx"

echo "== backup"
B="$C/martin-os-backup/$(date +%Y%m%d-%H%M%S)-theme"
mkdir -p "$B"
for f in kdeglobals plasmarc kwinrc breezerc konsolerc plasmashellrc plasma-org.kde.plasma.desktop-appletsrc Kvantum/kvantum.kvconfig; do
    [ -f "$C/$f" ] && cp -a "$C/$f" "$B/" || true
done
echo "$B"

echo "== appearance"
kwriteconfig6 --file kdeglobals --group General --key AccentColor --delete
kwriteconfig6 --file kdeglobals --group General --key LastUsedCustomAccentColor --delete
if [ "$DARK" = 1 ]; then plasma-apply-colorscheme BreezeDark >/dev/null 2>&1 || true
else plasma-apply-colorscheme BreezeLight >/dev/null 2>&1 || true; fi
plasma-apply-colorscheme "$KNAME" >/dev/null 2>&1 || true
plasma-apply-desktoptheme "$KNAME" >/dev/null 2>&1 || true
kwriteconfig6 --file "$C/Kvantum/kvantum.kvconfig" --group General --key theme "$KNAME"
kwriteconfig6 --file kdeglobals --group KDE --key widgetStyle kvantum
ICONS="$KNAME-Icons"
link "$TD/icons/$ICONS" "$D/icons/$ICONS"
kwriteconfig6 --file kdeglobals --group Icons --key Theme "$ICONS"
[ -x /usr/lib/plasma-changeicons ] && /usr/lib/plasma-changeicons "$ICONS" >/dev/null 2>&1 || true

echo "== type"
f() { echo "$1,$2,-1,5,$3,0,0,0,0,0,0,0,0,0,0,1"; }
kwriteconfig6 --file kdeglobals --group General --key font "$(f "$UI" "$SIZE" 400)"
kwriteconfig6 --file kdeglobals --group General --key menuFont "$(f "$UI" "$SIZE" 400)"
kwriteconfig6 --file kdeglobals --group General --key toolBarFont "$(f "$UI" $((SIZE - 1)) 400)"
kwriteconfig6 --file kdeglobals --group General --key smallestReadableFont "$(f "$UI" 8 400)"
kwriteconfig6 --file kdeglobals --group General --key fixed "$(f "$MONO" "$SIZE" 400)"
kwriteconfig6 --file kdeglobals --group WM --key activeFont "$(f "$UI" "$SIZE" 500)"

echo "== windows"
kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key library org.kde.kwin.aurorae
kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key theme "__aurorae__svg__$KNAME"
kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key BorderSize None
kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key BorderSizeAuto false
kwriteconfig6 --file breezerc --group Style --key MenuOpacity "$MENUOP"
kwriteconfig6 --file konsolerc --group "Desktop Entry" --key DefaultProfile "$KNAME.profile"

echo "== motion"
kwriteconfig6 --file kdeglobals --group KDE --key AnimationDurationFactor "$FACTOR"
kwriteconfig6 --file kwinrc --group Plugins --key wobblywindowsEnabled "$WOBBLY"
kwriteconfig6 --file kwinrc --group Plugins --key magiclampEnabled "$LAMP"
kwriteconfig6 --file kwinrc --group Plugins --key squashEnabled "$([ "$LAMP" = true ] && echo false || echo true)"
kwriteconfig6 --file kwinrc --group Plugins --key martin_materializeEnabled "$MATERIALIZE"
kwriteconfig6 --file kwinrc --group Plugins --key scaleEnabled "$([ "$MATERIALIZE" = true ] && echo false || echo true)"
if [ "$BLUR" -gt 0 ]; then
    kwriteconfig6 --file kwinrc --group Plugins --key blurEnabled true
    kwriteconfig6 --file kwinrc --group Effect-blur --key BlurStrength "$BLUR"
    kwriteconfig6 --file kwinrc --group Effect-blur --key NoiseStrength "$NOISE"
else
    kwriteconfig6 --file kwinrc --group Plugins --key blurEnabled false
fi
if [ "$T" = halo ] || [ "$T" = solace ]; then          # soft, liquid wobble (springier on Halo)
    kwriteconfig6 --file kwinrc --group Effect-wobblywindows --key Stiffness "$([ "$T" = halo ] && echo 8 || echo 6)"
    kwriteconfig6 --file kwinrc --group Effect-wobblywindows --key Drag 85
fi
kwriteconfig6 --file kwinrc --group TabBox --key LayoutName "$([ "$T" = monolith ] && echo thumbnail_grid || echo coverswitch)"
qdbus6 org.kde.KWin /KWin reconfigure >/dev/null 2>&1 || true
if [ "$MATERIALIZE" = true ]; then
    qdbus6 org.kde.KWin /Effects org.kde.kwin.Effects.unloadEffect scale >/dev/null 2>&1 || true
    qdbus6 org.kde.KWin /Effects org.kde.kwin.Effects.loadEffect martin_materialize >/dev/null 2>&1 || true
else
    qdbus6 org.kde.KWin /Effects org.kde.kwin.Effects.unloadEffect martin_materialize >/dev/null 2>&1 || true
    qdbus6 org.kde.KWin /Effects org.kde.kwin.Effects.loadEffect scale >/dev/null 2>&1 || true
fi

echo "== wallpaper"
plasma-apply-wallpaperimage "$D/wallpapers/$KNAME" >/dev/null 2>&1 || true

echo "== shell"
for p in $(grep -oE '^\[PlasmaViews\]\[Panel [0-9]+\]$' "$C/plasmashellrc" 2>/dev/null | grep -oE '[0-9]+'); do
    kwriteconfig6 --file plasmashellrc --group PlasmaViews --group "Panel $p" --key panelOpacity "$([ "$T" = monolith ] && echo 1 || echo 2)"
done
rm -rf "$HOME/.cache/plasma_theme_"* "$HOME/.cache/plasma-svgelements"*
systemctl --user reset-failed plasma-plasmashell 2>/dev/null || true
systemctl --user restart plasma-plasmashell
sleep 6
if [ "$T" = monolith ] || [ "$T" = vanguard ]; then
    HIDE='["org.kde.plasma.clipboard","org.kde.plasma.vault","org.kde.plasma.cameraindicator","org.kde.plasma.devicenotifier","org.kde.plasma.manage-inputmethod","org.kde.plasma.keyboardindicator","org.kde.plasma.weather","org.kde.kscreen","org.kde.plasma.keyboardlayout","org.kde.plasma.printmanager","org.kde.plasma.brightness","org.kde.plasma.battery","org.kde.plasma.mediacontroller","org.kde.plasma.networkmanagement","org.kde.plasma.volume","Fcitx5 Tray Window","KRDP Server_krdpserver","plasmashell_microphone"]'
else
    HIDE='["org.kde.plasma.clipboard","org.kde.plasma.vault","org.kde.plasma.cameraindicator","org.kde.plasma.devicenotifier","org.kde.plasma.manage-inputmethod","org.kde.plasma.keyboardindicator","org.kde.plasma.weather","org.kde.kscreen","org.kde.plasma.keyboardlayout","org.kde.plasma.printmanager","org.kde.plasma.brightness","Fcitx5 Tray Window","KRDP Server_krdpserver","plasmashell_microphone"]'
fi
JS=$(sed -e "s/__LAYOUT__/$LAYOUT/" -e "s/__THICK__/$THICK/" -e "s|__HIDE__|$HIDE|" "$ID/panel-shell.js")
qdbus6 org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript "$JS"
for p in $(grep -oE '^\[PlasmaViews\]\[Panel [0-9]+\]$' "$C/plasmashellrc" 2>/dev/null | grep -oE '[0-9]+'); do
    kwriteconfig6 --file plasmashellrc --group PlasmaViews --group "Panel $p" --key panelOpacity "$([ "$T" = monolith ] && echo 1 || echo 2)"
done
mkdir -p "$(dirname "$STATE")"; echo "$T" > "$STATE"
echo "MARTIN OS · $NAME applied. Back: ./theme.sh horizon  (or any other theme)"
