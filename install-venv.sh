#!/usr/bin/env bash
# Debian Súgó - telepítő: venv létrehozása, csomagok telepítése, .desktop fájl generálása.
# Használat: ./install-venv.sh [--no-menu] [--pause]
#   --no-menu : ne másolja a .desktop fájlt a ~/.local/share/applications mappába
#   --pause   : a végén (siker vagy hiba esetén is) vár egy billentyűre (terminálablakhoz)
set -euo pipefail

NO_MENU=0
PAUSE=0
for arg in "$@"; do
    case "$arg" in
        --no-menu) NO_MENU=1 ;;
        --pause)   PAUSE=1 ;;
        *) echo "Ismeretlen kapcsoló: $arg" >&2; exit 2 ;;
    esac
done

finish() {
    local rc=$?
    if [ "$PAUSE" -eq 1 ]; then
        echo
        if [ "$rc" -eq 0 ]; then
            echo "✔ Minden rendben, a telepítés sikeresen befejeződött."
        else
            echo "✘ HIBA történt a telepítés közben (kilépési kód: $rc)."
            echo "  Nézd át a fenti üzeneteket."
        fi
        read -n 1 -s -r -p "A bezáráshoz nyomj meg egy billentyűt..."
        echo
    fi
}
trap finish EXIT

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$APP_DIR/.venv"
DESKTOP_FILE="$APP_DIR/debian-sugo.desktop"
MENU_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"

if ! command -v python3 >/dev/null; then
    echo "Hiba: a python3 nincs telepítve (sudo apt install python3)." >&2
    exit 1
fi

if ! python3 -c "import venv, ensurepip" 2>/dev/null; then
    echo "Hiba: hiányzik a venv modul (sudo apt install python3-venv)." >&2
    exit 1
fi

echo "==> Virtuális környezet: $VENV_DIR"
[ -d "$VENV_DIR" ] || python3 -m venv "$VENV_DIR"

echo "==> Csomagok telepítése a requirements.txt alapján"
"$VENV_DIR/bin/pip" install --upgrade pip -q
"$VENV_DIR/bin/pip" install -r "$APP_DIR/requirements.txt"

echo "==> .desktop fájl generálása"
cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Debian Súgó
GenericName=Debian / Linux súgó
Comment=Magyar nyelvű Debian és Linux súgó
Exec=$VENV_DIR/bin/python $APP_DIR/debian-sugo.py
Path=$APP_DIR
Icon=$APP_DIR/debian-help-logo.png
Terminal=false
Categories=Utility;Documentation;
StartupNotify=true
EOF
chmod +x "$DESKTOP_FILE"

if [ "$NO_MENU" -eq 0 ]; then
    mkdir -p "$MENU_DIR"
    cp "$DESKTOP_FILE" "$MENU_DIR/debian-sugo.desktop"
    command -v update-desktop-database >/dev/null && update-desktop-database "$MENU_DIR" 2>/dev/null || true
    echo "==> Menübe telepítve: $MENU_DIR/debian-sugo.desktop"
fi

echo "Kész. Indítás: $VENV_DIR/bin/python $APP_DIR/debian-sugo.py"
