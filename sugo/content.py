"""A súgó tartalomfája: menüpont neve -> HTML oldal (vagy alkategória).

Az oldalak Qt-s HTML fájlok (a program szerkeszti őket). A hiányzó fájlokat a program az első megnyitáskor létre tudja hozni.
"""
from .config import SOURCES_DIR as S

CONTENT_TREE = {
    "Üdvözöllek!": S / "welcome.html",
    "Rendszerbeállítások": {
        "Debian telepítése": S / "installation.html",
        "Asztali felületek": S / "desktop" / "desktops.html",
        "Audio beállítások": S / "audio" / "audio.html",
        "Kijelzők beállításai": S / "display" / "displays.html",
        "Samba beállítások": S / "samba" / "samba.html",
        "Tudásbázis - Xorg vs. Wayland": S / "display" / "xorg-vs-wayland.html",
    },
    "Alkalmazások": {
        "Firefox beállítások": S / "firefox" / "firefox.html",
        "Conky használata": S / "conky" / "conky.html",
        "Játékok": {
            "Crysis": S / "games" / "crysis.html",
            "Grand Theft Auto": {
                "GTA San Andreas": S / "games" / "gta_san_andreas.html",
                "GTA Vice City": S / "games" / "gta_vice_city.html",
            },
            "Harry Potter": {
                "Harry Potter és a Bölcsek köve": S / "games" / "harry_potter_bolcsek_kove.html",
                "Harry Potter és a Titkok Kamrája": S / "games" / "harry_potter_titkok_kamraja.html",
            },
        },
        "Szoftverforrások": S / "software" / "sources.html",
    },
    "Programozás & Scriptelés": {
        "Python": {
            "Első lépések": S / "python" / "python-begin.html",
            "Alap parancsok": S / "python" / "python_basic_commands.html",
        },
        "HTML forráskód": {
            "Alap parancsok": S / "html" / "html_uses.html",
            "Bővebb alapok": S / "html" / "html_uses_extended.html",
            "Űrlapok": S / "html" / "html_forms.html",
            "CSS": S / "html" / "html_css.html",
        },
        "Bash-script parancsok": S / "bash" / "bash.html",
        "Telepítő-script leírás": S / "installer_script" / "installer_script.html",
    },
    "Egyéb": {
        "Hasznos terminál parancsok": S / "useful_commands" / "useful_commands.html",
        "KDE Menü": S / "Kmenu" / "kmenu.html",
    },
}
