#!/usr/bin/env bash
# usage: setup_remotion.sh <project_dir>
# Copies the Remotion renderer into <project_dir>/remotion, downloads OFL fonts, installs packages.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
DEST="${1:-.}/remotion"
if [ ! -f "$DEST/package.json" ]; then
  mkdir -p "$DEST"
  cp -R "$HERE/../templates/remotion/." "$DEST/"
fi
mkdir -p "$DEST/public/fonts"
GF=https://raw.githubusercontent.com/google/fonts/main/ofl
fetch() { [ -s "$DEST/public/fonts/$2" ] || curl -sfL -m 600 -o "$DEST/public/fonts/$2" "$GF/$1"; }
fetch "bebasneue/BebasNeue-Regular.ttf" Bebas.ttf
fetch "oswald/Oswald%5Bwght%5D.ttf" Oswald.ttf
fetch "quicksand/Quicksand%5Bwght%5D.ttf" Quicksand.ttf
fetch "notosanssc/NotoSansSC%5Bwght%5D.ttf" NotoSansSC.ttf
cd "$DEST" && npm install --no-audit --no-fund --loglevel=error
echo "Remotion renderer ready in $DEST"
