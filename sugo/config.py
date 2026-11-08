"""Alapbeállítások és útvonalak."""
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SOURCES_DIR = ROOT_DIR / "sources"
THEME_DIR = ROOT_DIR / "themes"

APP_NAME = "Debian Súgó"

# A verzió és a kiadási csatorna egyetlen forrása a gyökérbeli version_info.py (azt kell szerkeszteni);
# itt csak továbbadjuk, hogy a program többi része innen importálhasson.
from version_info import APP_VERSION, BUILD_CHANNEL  # noqa: E402,F401

# Témák: azonosító -> megjelenített név
THEMES = {
    "auto": "Automatikus (rendszer szerint)",
    "light": "Világos",
    "dark": "Sötét",
}
