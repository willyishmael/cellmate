#!/bin/bash
# Builds the macOS disk image: dist/installer/Cellmate-<version>.dmg
# It holds Cellmate.app and an Applications shortcut to drag it onto.
#
# Run from any folder, in the project's virtual environment, on macOS:
#   ./installer/build_macos.sh

set -euo pipefail
cd "$(dirname "$0")/.."

version=$(python -c "from model.version import get_version; print(get_version())")
echo "Building Cellmate $version"

pyinstaller \
  --noconfirm \
  --windowed \
  --name Cellmate \
  --icon=data/icon.icns \
  --add-data "data/templates.json:data" \
  --add-data "data/arrow_light.svg:data" \
  --add-data "data/arrow_dark.svg:data" \
  --hidden-import=PySide6.QtCore \
  --hidden-import=PySide6.QtGui \
  --hidden-import=PySide6.QtWidgets \
  --hidden-import=openpyxl \
  --exclude-module=matplotlib \
  --exclude-module=PIL \
  --exclude-module=numpy \
  --exclude-module=pandas \
  --exclude-module=scipy \
  --exclude-module=tkinter \
  main.py

stage=build/dmg
rm -rf "$stage"
mkdir -p "$stage" dist/installer
ditto dist/Cellmate.app "$stage/Cellmate.app"
ln -s /Applications "$stage/Applications"

dmg="dist/installer/Cellmate-$version.dmg"
hdiutil create -volname "Cellmate $version" -srcfolder "$stage" -ov -format UDZO "$dmg"
echo "Done: $dmg"
