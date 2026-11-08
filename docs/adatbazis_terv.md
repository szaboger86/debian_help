# Adatbázisos tárolás – terv (2026-11-08)

**Cél:** a súgó teljes tartalma (oldalak szövege, menüfa, képek) egyetlen SQLite
fájlban él. A program telepítés után üres adatbázissal indul; bármelyik mentett
`.db` fájl megnyitható, és ott van minden.

## Döntések
| Kérdés | Döntés |
|---|---|
| Előzmények | utolsó **10 mentés** oldalanként (pillanatkép) |
| Törlés | **Kuka**, visszaállítható (mint a Szoftver-Tervezőben) |
| Nyitott adatbázis | **egy aktív**, a Fájl menüből váltható, legutóbbiak megjegyezve |
| Induló tartalom | üres adatbázis + **kis példa-súgó** (Üdvözöllek, használati tippek), amit lehet törölni |
| Tárolt formátum | Qt-s HTML (Napló-megoldás), képek blobként |
| Technológia | Python `sqlite3`, nincs új függőség; journal_mode=DELETE (egy fájl, nincs -wal/-shm) |

## Séma (v1)
- `meta(key, value)` – schema_version, name, created_at
- `nodes(id, parent_id, kind['folder'|'page'], title, sort_order, html, created_at, updated_at, deleted_at)`
  – `deleted_at` ≠ NULL → Kukában (a részfa azonos időbélyeget kap, így együtt állítható vissza)
- `snapshots(id, node_id, html, saved_at)` – oldalanként max. 10, régebbiek törlődnek
- `assets(id, name, mime, data BLOB, sha256 UNIQUE)` – képek; HTML-ben `sugo-asset://<id>`
- `nodes_fts` – FTS5 index (cím + sima szöveg, `unicode61 remove_diacritics 2`: ékezetfüggetlen, szókezdet-egyezés); a sima szöveget a `html_to_text()` adja, külön oszlop a `nodes`-ban nincs

## Lépések (mindegyik külön tesztelhető)
1. ✅ KÉSZ – `sugo/store.py` – létrehozás/megnyitás, migráció, mappa/oldal CRUD, snapshot, Kuka, assets, FTS. GUI nélküli tesztek: `.venv/bin/python -m unittest -v` (49 teszt, `tests/test_store.py`).
2. ✅ KÉSZ – `sugo/importer.py` (menüfa szerinti és tetszőleges mappa-import, képek → assets, atomikus), `sugo/sample_help.py` (5 oldalas példa-súgó), `tools/import_sources.py <cél.db> [--sample]`. A mostani tartalom importálva: `debian-sugo-import.db` (10 mappa, 27 oldal, 1 kép; a fájl a `.gitignore`-ban van). Tesztek: 64 összesen (`tests/`).
3. Témafa az adatbázisból + helyi menü (új oldal/mappa, átnevezés, törlés→Kuka, húzásos áthelyezés), Kuka nézet.
4. `DocumentView` oldalazonosítóra váltása; `loadResource` a `sugo-asset://` képekhez; „Kép beszúrása"; „Korábbi állapot visszaállítása".
5. Fájl menü: Új adatbázis (példával / üresen), Megnyitás, Mentés másként (SQLite backup API), Legutóbbiak, Importálás mappából, Exportálás HTML-mappába. Első indításkor: `~/.local/share/debian-sugo/sugo.db`.
6. FTS keresés a keresősávba kötve (a mostani fájlolvasós szűrő helyett).

## Megjegyzések
- A `content.py` a lépések végén csak importálási minta marad.
- Mentés előtti `.bak` fájlok helyett az adatbázis-snapshotok veszik át a szerepet.
- Biztonsági mentés: a felhasználó adata a `.db` fájl – a program „Mentés másként"-nel másolatot ad.

## Függő teendők
- A példa-súgó szövege (`sugo/sample_help.py`) a *tervezett* Fájl-menüt és a Kukát írja le: az 5. lépés után egyeztetni a valósággal.
- Importkor a hiányzó fájlok helyén (Crysis, GTA SA/VC, HP Titkok Kamrája, Szoftverforrások, CSS) üres, címsoros oldal jön létre; a menüfában nem szereplő `games/games.html` és `python/python.html` a „Besorolatlan" mappába kerül.
- Tanulság: a Qt Markdown-importja eldobja az üres alt-szövegű képeket (`![](x.png)`); a `tools/md_to_html.py` ezt már kezeli.
