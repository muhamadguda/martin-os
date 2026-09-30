#!/bin/bash
# MARTIN OS identity: build every generated asset (shaders, SVG theme art, backdrops,
# wallpaper, sounds) and bundle the orb into each screen that shows it.
# Rendering needs a running, unlocked Wayland session (QML renders on the GPU).
#   ./build.sh            everything
#   ./build.sh --no-render  skip the PNG renders (e.g. over SSH / while locked)
set -e
cd "$(dirname "$0")"
ID=$PWD
QSB=/usr/lib/qt6/bin/qsb
QML=/usr/lib/qt6/bin/qml
RENDER=1
[ "$1" = "--no-render" ] && RENDER=0

# Screen size for the renders (the primary output), falling back to 1920x1080.
read -r W H < <(kscreen-doctor -o 2>/dev/null | sed 's/\x1b\[[0-9;]*m//g' \
    | grep -oE '[0-9]+x[0-9]+@[0-9.]+\*' | head -1 | sed -E 's/x/ /; s/@.*//') || true
W=${W:-1920}; H=${H:-1080}

echo "== shaders"
$QSB --glsl "100 es,120,150" --hlsl 50 --msl 12 -o qml/space.frag.qsb shaders/space.frag
( cd .. && ./build.sh >/dev/null )                 # MARTIN's own orb shader
cp ../qml/Orb.qml ../qml/orb.frag.qsb qml/
cp qml/Brackets.qml "$SHELL_PKG/lockscreen/" 2>/dev/null || true

LNF=lookandfeel/org.martin.os.desktop/contents
SHELL_PKG=shell/org.martin.os/contents
# Shared components go into every package that shows them.
for d in "$LNF/splash" "$LNF/logout" "$SHELL_PKG/lockscreen" plasmoid-horizon/contents/ui \
         plasmoid-launcher/contents/ui sddm/martin; do
    cp qml/Orb.qml qml/orb.frag.qsb qml/Brackets.qml "$d/"
done
for d in plasmoid-horizon/contents/ui plasmoid-launcher/contents/ui plasmoid-dock/contents/ui "$SHELL_PKG/lockscreen"; do
    cp ../qml/MartinLink.qml qml/Brackets.qml "$d/"
done
cp plasmoid-launcher/contents/ui/Launcher.qml plasmoid-horizon/contents/ui/Launcher.qml
[ -f "$HOME/.local/share/fonts/inter/InterVariable.ttf" ] && cp "$HOME/.local/share/fonts/inter/InterVariable.ttf" sddm/martin/
mkdir -p "$LNF/splash/images"

echo "== generated theme art"
python3 tools/make_colors.py
python3 tools/make_plasma_svgs.py
python3 tools/make_konsole.py
python3 tools/make_aurorae.py
python3 tools/make_kvantum.py
python3 tools/make_cursors.py
python3 tools/make_icons.py
[ -x "$HOME/.local/share/martin/venv/bin/python" ] && "$HOME/.local/share/martin/venv/bin/python" tools/make_sounds.py
# Interaction sounds ride along with the deck and command center.
for d in plasmoid-horizon/contents/ui plasmoid-launcher/contents/ui; do
    mkdir -p "$d/sfx"; cp sounds/ui/*.wav "$d/sfx/"; cp qml/Sfx.qml "$d/"
done

if [ $RENDER = 1 ]; then
    echo "== renders at ${W}x${H}"
    WP=wallpaper/MartinOS/contents/images
    mkdir -p "$WP"
    r() { timeout 30 $QML qml/render-wallpaper.qml -- "$@"; }
    r "$ID/$WP/${W}x${H}.png" "$W" "$H" desktop
    [ "${W}x${H}" != "3840x2160" ] && r "$ID/$WP/3840x2160.png" 3840 2160 desktop
    r "$ID/wallpaper/MartinOS/contents/screenshot.png" 400 225 desktop
    r "$ID/$SHELL_PKG/lockscreen/backdrop.png" "$W" "$H" lock
    for d in "$LNF/splash/images" plasmoid-horizon/contents/ui plasmoid-launcher/contents/ui sddm/martin; do
        cp "$ID/$SHELL_PKG/lockscreen/backdrop.png" "$ID/$d/backdrop.png"
    done
    mkdir -p plymouth/martin
    timeout 30 $QML qml/render-plymouth.qml -- "$ID/plymouth/martin"
    cp "$ID/$SHELL_PKG/lockscreen/backdrop.png" "$ID/plymouth/martin/background.png"
    mkdir -p "$LNF/previews"
    r "$ID/$LNF/previews/preview.png" 600 338 desktop
    r "$ID/$LNF/previews/fullscreenpreview.jpg" "$W" "$H" desktop
fi
echo "build ok"
