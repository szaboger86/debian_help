"""A mostani sources/ mappa importálása egy új súgó-adatbázisba (a content.py menüfája szerint).

Használat (a projekt gyökeréből):
    .venv/bin/python tools/import_sources.py <cél.db> [--sample]

--sample : a példa-súgó oldalait is betölti (alapból csak a te tartalmad kerül be).
A cél fájl nem létezhet (meglévő adatbázist nem ír felül).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sugo.config import SOURCES_DIR  # noqa: E402
from sugo.content import CONTENT_TREE  # noqa: E402
from sugo.importer import import_content_tree  # noqa: E402
from sugo.sample_help import populate_sample  # noqa: E402
from sugo.store import Store, StoreError  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target", type=Path, help="az új .db fájl útvonala")
    ap.add_argument("--sample", action="store_true", help="a példa-súgót is betölti")
    args = ap.parse_args()
    try:
        store = Store.create(args.target)
    except StoreError as e:
        print("Hiba:", e, file=sys.stderr)
        return 1
    with store:
        if args.sample:
            populate_sample(store)
        res = import_content_tree(store, CONTENT_TREE, SOURCES_DIR)
        print(f"Kész: {args.target}")
        print(f"  mappa: {res.folders}, oldal: {res.pages}, kép: {res.assets}")
        if res.placeholders:
            print("  Üres helyfoglaló oldal (nincs hozzá fájl / üres a fájl):")
            for t in res.placeholders:
                print("   -", t)
        if res.unplaced:
            print("  A menüfában nem szereplő fájlok (a 'Besorolatlan' mappába kerültek):")
            for t in res.unplaced:
                print("   -", t)
        for label, items in (("Hiányzó képek", res.missing_assets), ("Kihagyva", res.skipped)):
            if items:
                print(f"  {label}:")
                for t in items:
                    print("   -", t)
    return 0


if __name__ == "__main__":
    sys.exit(main())
