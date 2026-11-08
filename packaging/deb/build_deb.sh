#!/usr/bin/env bash
# Debian Súgó .deb készítése. A csatornát az ág dönti el (BUILD_BRANCH, ezt a
# ~/Projects-helyi/build-select.sh adja; kézi futtatásnál a git ág):
#   main -> stabil (debian-sugo), preview -> előzetes (debian-sugo-preview), egyéb -> dev.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BUILD_DIR="$ROOT_DIR/build"

BRANCH="${BUILD_BRANCH:-$(git -C "$ROOT_DIR" rev-parse --abbrev-ref HEAD 2>/dev/null || echo main)}"
COMMIT="${BUILD_COMMIT:-$(git -C "$ROOT_DIR" rev-parse --short HEAD 2>/dev/null || true)}"
case "$BRANCH" in
  main|master) CHANNEL=stable;  APP_NAME="debian-sugo";         TITLE="Debian Súgó" ;;
  preview)     CHANNEL=preview; APP_NAME="debian-sugo-preview"; TITLE="Debian Súgó (előzetes)" ;;
  *)           CHANNEL=dev;     APP_NAME="debian-sugo-dev";     TITLE="Debian Súgó (fejlesztői)" ;;
esac
ARCH="all"

VERSION="$(PYTHONPATH="$ROOT_DIR" python3 -c 'from version_info import APP_VERSION; print(APP_VERSION)')"
PKG_DIR="$BUILD_DIR/${APP_NAME}_${VERSION}_${ARCH}"
DEB_FILE="$BUILD_DIR/${APP_NAME}.deb"      # fix név, verziószám nélkül

echo "==> Root: $ROOT_DIR"
echo "==> Ág: $BRANCH  Csatorna: $CHANNEL  Verzió: $VERSION"

PACKAGE_CONTENT=(debian-sugo.py sugo themes version_info.py)
for item in "${PACKAGE_CONTENT[@]}"; do
  [ -e "$ROOT_DIR/$item" ] || { echo "HIBA: hiányzik: $ROOT_DIR/$item" >&2; exit 1; }
done

rm -rf "$PKG_DIR"
mkdir -p "$PKG_DIR/DEBIAN" "$PKG_DIR/usr/share/$APP_NAME" "$PKG_DIR/usr/bin" \
         "$PKG_DIR/usr/share/applications" "$PKG_DIR/usr/share/icons/hicolor/256x256/apps"

cat > "$PKG_DIR/DEBIAN/control" <<EOF_CTRL
Package: $APP_NAME
Version: $VERSION
Section: utils
Priority: optional
Architecture: $ARCH
Maintainer: Gergely Szabó <szabogergely26@gmail.com>
Depends: python3, libpyside6-py3-6.8, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets
Description: $TITLE
 Magyar nyelvű Debian / Linux súgó és jegyzetgyűjtemény: témafa, helyben
 szerkeszthető formázott oldalak, egyetlen SQLite adatbázisban tárolva.
EOF_CTRL

rsync -a --exclude "__pycache__" --exclude "*.pyc" --exclude "_build_stamp.py" \
  "${PACKAGE_CONTENT[@]/#/$ROOT_DIR/}" "$PKG_DIR/usr/share/$APP_NAME/"

# build-bélyeg (git nélküli telepített példányhoz)
cat > "$PKG_DIR/usr/share/$APP_NAME/sugo/_build_stamp.py" <<EOF_STAMP
BRANCH = "$BRANCH"
COMMIT = "$COMMIT"
DATE = "$(date +%F)"
CHANNEL = "$CHANNEL"
EOF_STAMP

cp "$ROOT_DIR/debian-help-logo.png" "$PKG_DIR/usr/share/icons/hicolor/256x256/apps/$APP_NAME.png"

cat > "$PKG_DIR/usr/share/applications/$APP_NAME.desktop" <<EOF_DESK
[Desktop Entry]
Type=Application
Name=$TITLE
GenericName=Debian / Linux súgó
Comment=Magyar nyelvű Debian és Linux súgó
Exec=$APP_NAME
Icon=$APP_NAME
Terminal=false
Categories=Utility;Documentation;
StartupNotify=true
EOF_DESK

cat > "$PKG_DIR/usr/bin/$APP_NAME" <<EOF_BIN
#!/usr/bin/env bash
cd /usr/share/$APP_NAME
exec python3 debian-sugo.py "\$@"
EOF_BIN

find "$PKG_DIR" -type d -exec chmod 755 {} \;
find "$PKG_DIR" -type f -exec chmod 644 {} \;
chmod 755 "$PKG_DIR/usr/bin/$APP_NAME"

dpkg-deb --root-owner-group -Zgzip --build "$PKG_DIR" "$DEB_FILE"
echo "==> Built: $DEB_FILE"
