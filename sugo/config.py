"""Alapbeállítások és útvonalak."""
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SOURCES_DIR = ROOT_DIR / "sources"
THEME_DIR = ROOT_DIR / "themes"

APP_NAME = "Debian Súgó"
APP_VERSION = "0.1"

# Témák: azonosító -> megjelenített név
THEMES = {
    "auto": "Automatikus (rendszer szerint)",
    "light": "Világos",
    "dark": "Sötét",
}
