#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
VERSION=$(sed -n 's/^Version: //p' "$ROOT/packaging/debian/control")
STAGE=$(mktemp -d)
trap 'rm -rf -- "$STAGE"' EXIT HUP INT TERM

install -Dm644 "$ROOT/packaging/debian/control" "$STAGE/DEBIAN/control"
install -Dm755 "$ROOT/packaging/viertelzeit" "$STAGE/usr/bin/viertelzeit"
install -Dm644 "$ROOT/packaging/debian/de.productidy.viertelzeit.desktop" \
  "$STAGE/usr/share/applications/de.productidy.viertelzeit.desktop"
install -Dm644 "$ROOT/packaging/viertelzeit.svg" \
  "$STAGE/usr/share/icons/hicolor/scalable/apps/viertelzeit.svg"
install -Dm644 "$ROOT/packaging/viertelzeit.svg" \
  "$STAGE/usr/share/pixmaps/viertelzeit.svg"
install -d "$STAGE/usr/lib/python3/dist-packages/viertelzeit"
install -m644 "$ROOT/src/viertelzeit/__init__.py" \
  "$ROOT/src/viertelzeit/core.py" "$ROOT/src/viertelzeit/app.py" \
  "$STAGE/usr/lib/python3/dist-packages/viertelzeit/"

chmod 755 "$STAGE"
mkdir -p "$ROOT/dist"
dpkg-deb --root-owner-group --build "$STAGE" \
  "$ROOT/dist/viertelzeit_${VERSION}_all.deb"
