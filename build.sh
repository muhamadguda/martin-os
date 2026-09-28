#!/bin/bash
# Compile shaders and assemble the QML bundle used by the overlay and the widget.
set -e
cd "$(dirname "$0")"
QSB=/usr/lib/qt6/bin/qsb
for f in shaders/*.frag; do
  $QSB --glsl "100 es,120,150" --hlsl 50 --msl 12 -o "qml/$(basename "$f").qsb" "$f"
done
echo "shaders ok"
# Plasma widget gets its own copy of the shared QML + shaders.
cp qml/Orb.qml qml/MartinLink.qml qml/orb.frag.qsb plasmoid/contents/ui/
echo "plasmoid bundle ok"
