"""Az eredeti, kézzel írt HTML oldalak visszaállítása egy súgó-adatbázisba.

Használat (a projekt gyökeréből):
    .venv/bin/python tools/restore_original_html.py <adatbázis.db> [--dry-run] [--only "Cím" ...]

Az oldalak az archive_html/ mappából (alap) kerülnek vissza a menüpont-címük szerinti oldalra, új
mentésként: a jelenlegi tartalom az oldal "Korábbi állapotok" listájában megmarad, onnan visszavehető.
--dry-run : csak kiírja, mit csinálna.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sugo.config import ROOT_DIR, SOURCES_DIR  # noqa: E402
from sugo.content import CONTENT_TREE  # noqa: E402
from sugo.restore import restore_original_pages  # noqa: E402
from sugo.store import Store, StoreError  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("db", type=Path, help="a súgó-adatbázis (.db)")
    ap.add_argument("--originals", type=Path, default=ROOT_DIR / "archive_html",
                    help="az eredeti HTML-ek mappája (alap: archive_html)")
    ap.add_argument("--dry-run", action="store_true", help="nem ír, csak jelent")
    ap.add_argument("--only", nargs="+", metavar="CÍM", help="csak ezek a menüpont-címek")
    args = ap.parse_args()
    try:
        store = Store.open(args.db)
    except StoreError as e:
        print("Hiba:", e, file=sys.stderr)
        return 1
    with store:
        res = restore_original_pages(store, CONTENT_TREE, args.originals, SOURCES_DIR,
                                     dry_run=args.dry_run, only=set(args.only) if args.only else None)
    prefix = "(próbafutás) " if args.dry_run else ""
    print(f"{prefix}Visszaállítva: {len(res.restored)}   már azonos: {len(res.unchanged)}   "
          f"kép az adatbázisba: {res.assets}")
    for label, items in (("Visszaállított oldalak", res.restored), ("Már az eredeti volt", res.unchanged),
                         ("Nincs hozzá eredeti fájl", res.no_original),
                         ("Az adatbázisban nem található oldal", res.no_page)):
        if items:
            print(f"  {label}:")
            for item in items:
                print("   -", item)
    return 0


if __name__ == "__main__":
    sys.exit(main())
