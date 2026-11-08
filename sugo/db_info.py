"""Az Adatbázis információ ablak adatai (GUI-független, tesztelhető)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .store import SCHEMA_VERSION, Store


def human_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{int(size)} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{n} B"


def local_time(iso: str | None) -> str:
    if not iso:
        return "—"
    try:
        return datetime.fromisoformat(iso).astimezone().strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        return iso


def collect_db_info(store: Store, log_path: Path | None = None, settings_path: Path | None = None) -> list[tuple[str, str]]:
    """(címke, érték) sorok: a program adatbázisa, a hozzákötött .db fájl, állapot, tartalom, napló."""
    stats = store.stats()
    sync = store.sync_info()
    file = sync["file"]
    if file:
        exists = Path(file).exists()
        file_text = file + ("" if exists else "   (a fájl már nem található)")
        state = ("Nem mentett változások vannak: a fájl régebbi állapotú, mint a program tartalma"
                 if sync["unsynced"] else "A program tartalma megegyezik a fájllal")
    else:
        file_text = "(nincs)"
        state = ("Nincs fájlhoz kötve, a tartalom még nincs .db fájlba mentve" if sync["unsynced"]
                 else "Nincs fájlhoz kötve (üres vagy kezdő tartalom)")
    rows = [
        ("A program adatbázisa", str(store.path)),
        ("Mérete", human_size(stats["file_bytes"])),
        ("Utoljára betöltött / mentett fájl", file_text),
        ("Állapot", state),
        ("Utolsó betöltés / mentés", local_time(sync["at"])),
        ("Adatbázis neve", store.name or "—"),
        ("Séma verzió", f"{store.get_meta('schema_version', '?')} (a program: {SCHEMA_VERSION})"),
        ("Létrehozva", local_time(store.get_meta("created_at"))),
        ("Tartalom", f"{stats['pages']} oldal, {stats['folders']} mappa, {stats['trash']} elem a Kukában"),
        ("Képek", f"{stats['assets']} db ({human_size(stats['assets_bytes'])})"),
        ("Előzmények", f"{stats['snapshots']} mentett állapot"),
    ]
    if log_path is not None:
        rows.append(("Naplófájl", str(log_path)))
    if settings_path is not None:
        rows.append(("Beállítások fájlja", str(settings_path)))
    return rows


def info_as_text(rows: list[tuple[str, str]]) -> str:
    width = max(len(label) for label, _ in rows)
    return "\n".join(f"{label.ljust(width)} : {value}" for label, value in rows)
