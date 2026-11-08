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
- `assets(id, name, mime, data BLOB, sha256 UNIQUE)` – képek; HTML-ben `sugo-asset:<id>`
- `nodes_fts` – FTS5 index (cím + sima szöveg, `unicode61 remove_diacritics 2`: ékezetfüggetlen, szókezdet-egyezés); a sima szöveget a `html_to_text()` adja, külön oszlop a `nodes`-ban nincs

## Lépések (mindegyik külön tesztelhető)
1. ✅ KÉSZ – `sugo/store.py` – létrehozás/megnyitás, migráció, mappa/oldal CRUD, snapshot, Kuka, assets, FTS. GUI nélküli tesztek: `.venv/bin/python -m unittest -v` (49 teszt, `tests/test_store.py`).
2. ✅ KÉSZ – `sugo/importer.py` (menüfa szerinti és tetszőleges mappa-import, képek → assets, atomikus), `sugo/sample_help.py` (5 oldalas példa-súgó), `tools/import_sources.py <cél.db> [--sample]`. A mostani tartalom importálva: `debian-sugo-import.db` (10 mappa, 27 oldal, 1 kép; a fájl a `.gitignore`-ban van). Tesztek: 64 összesen (`tests/`).
3. ✅ KÉSZ – Témafa az adatbázisból + helyi menü (új oldal/mappa, átnevezés, törlés→Kuka, húzásos áthelyezés), Kuka nézet.
4. ✅ KÉSZ – `DocumentView` oldalazonosítóra váltása; `loadResource` a `sugo-asset:` képekhez; „Kép beszúrása"; „Korábbi állapot visszaállítása".
5. ✅ KÉSZ – Fájl menü: Új adatbázis (példával / üresen), Megnyitás, Mentés másként (SQLite backup API), Legutóbbiak, Importálás mappából, Exportálás HTML-mappába. Első indításkor: `~/.local/share/debian-sugo/sugo.db`.
6. ✅ KÉSZ – FTS keresés a keresősávba kötve (a mostani fájlolvasós szűrő helyett).

## Megjegyzések
- A `content.py` a lépések végén csak importálási minta marad.
- Mentés előtti `.bak` fájlok helyett az adatbázis-snapshotok veszik át a szerepet.
- Biztonsági mentés: a felhasználó adata a `.db` fájl – a program „Mentés másként"-nel másolatot ad.

## Állapot (a 6 lépés kész, 105 teszt)
Az alkalmazás teljesen az adatbázisból dolgozik (`sugo/app.py`: parancssori fájl → utoljára használt → alap
`~/.local/share/debian-sugo/sugo.db`, hiányzó esetén új, példa-súgóval). Menük: **Fájl** (Új adatbázis, Adatbázis betöltése,
Legutóbbi adatbázisok, Adatbázis mentése (.db), Importálás mappából, Exportálás HTML-mappába, Adatbázis ürítése (teszteléshez)), **Oldal** (új oldal/mappa, átnevezés,
törlés→Kuka, szerkesztés/mentés/kész/elvetés, Korábbi állapotok, Kuka). Fában: jobb klikk, F2, Del, húzás.

## Jó tudni
- Képhivatkozás: `sugo-asset:<id>` (NEM `sugo-asset://<id>`: a Qt a számot IP-címnek venné). A régi alakot a `parse_asset_url` még érti, de a Qt-n átmenve elromlik – régi importokat újra kell generálni.
- A Qt Markdown-importja eldobja az üres alt-szövegű képeket (`![](x.png)`); a `markdown_to_html` ezt kezeli.
- Mentetlenül beszúrt képek az adatbázis lezárásakor takarítódnak (`remove_unused_assets`).
- `odfpy` már nem kell (nincs .odt olvasás); a `requirements.txt` csak PyQt5.
- Importkor a hiányzó fájlok helyén üres, címsoros oldal jön létre; a menüfában nem szereplő fájlok a „Besorolatlan" mappába kerülnek.

## Eredeti (kézzel írt) HTML oldalak visszaállítása
- Az eredetik: `archive_html/` (12 nem üres oldal) és a git első commitja (`73fabeb`). A `backup/sources` a már átalakított változatokat tartalmazza, nem az eredetieket.
- `tools/restore_original_html.py <db> [--dry-run] [--only CÍM ...]`: a menüpont-címek szerint (tartalom-egyezéssel is) az eredeti oldalt új mentésként a helyére teszi; a régi állapot a „Korábbi állapotok" között marad. Idempotens.
- Oldal menü → **Tartalom cseréje fájlból…**: egy oldal tartalmát egy tetszőleges HTML fájléra cseréli (ugyanígy, előzménnyel).
- Az eredeti oldalak világos hátteret égetnek be: sötét témában világos „lap" látszik. Az első szerkesztés/mentés után a Qt a saját formájára írja át őket (a kinézet marad, a szerkezet – pl. kódblokkok – szétesik).
- `Store.open` idegen fájlhoz nem nyúl: előbb csak olvasva (`immutable=1`) ellenőriz, és csak utána állít journal_mode-ot.

## Kezelőfelület (a tesztelés után)
- Minden menüponthoz, gombhoz, eszköztár-elemhez és a fához tooltip tartozik (a menükben is látszik, és az állapotsorban is).
- Az alsó gombsor (Mentés / Kész / Mégse) csak szerkesztés közben látszik; a szerkesztés indítása az **Oldal → Szerkesztés** (Ctrl+E). A *Mentés* gomb továbbra is csak az oldal módosításait menti (az adatbázist az **Adatbázis mentése…** másolja).
- **Adatbázis ürítése** (Fájl menü, teszteléshez): `Store.clear_all()` – oldalak, mappák, előzmények, képek, Kuka végleg törlődnek, a fájl VACUUM-mal összehúzódik; a név és a séma marad. Megerősítést kér.
- **Adatbázis mentése… létező fájlra:** megerősítés után felülírja (alapból „Nem"; a kérdés megmondja, súgó-adatbázist vagy más fájlt ír-e felül). A mentés ideiglenes fájlba készül, és csak sikeres befejezés után cserélődik a cél (`Store.backup_to(..., overwrite=True)`), ezért hiba esetén a régi fájl érintetlen marad. A megnyitott adatbázisra magára nem menthető.

## Munka-adatbázis modell (a tesztelés után módosítva)
- A program **saját munka-adatbázisa** (`~/.local/share/debian-sugo/sugo.db`) tartalmazza az élő tartalmat; a szerkesztés mindig ebbe ír, újraindítás után is megmarad.
- **Adatbázis betöltése** = a .db fájl tartalma *bemásolódik* a munka-adatbázisba (`Store.replace_with`, SQLite backup API); a fájlhoz nem nyúl. **Adatbázis mentése** = a munka-adatbázis kiírása .db fájlba (`backup_to`, létező fájlnál megerősítéssel). **Adatbázis ürítése** és **Új adatbázis** csak a munka-adatbázist érinti. A .db fájlok tehát csak a Mentésre változnak.
- Nem mentett munka védelme: a tartalom ujjlenyomata (`Store.fingerprint`) összevetve a legutóbbi betöltéskor/mentéskor megjegyzettel (`meta.synced_*`, újraindítás után is él). Ha eltér, a Betöltés / Új / Ürítés előtt figyelmeztet, és felajánlja az előzetes mentést. Az ablak címe mutatja a hozzákötött fájlt és a „nem mentett változásokkal" állapotot.
- Indítás: mindig a munka-adatbázissal (hiányában új, példa-súgóval). `debian-sugo.py fájl.db`: a fájl betöltése a programba (a fenti figyelmeztetéssel).
- Korábban a betöltött fájl volt az élő adatbázis, ezért az ürítés közvetlenül a fájlt törölte – ez volt a hiba.

## Kezdőoldal, eszköztár (Menüsor / Szalag) és Beállítások
- **Kezdőoldal** (gomb az eszköztáron/szalagon, Alt+Home; a menükben nincs): mindig az **Üdvözöllek!** oldalra visz (a gyökér első oldala, ennek hiányában a fa első oldala), bárhol is állunk; a témafát összecsukja (kikapcsolható: Beállítások → Általános). A fa újraépítésekor (új oldal, átnevezés stb.) a mappák ki-/becsukott állapota megmarad, az új mappa nyitva jön.
- **Menüsor mód** (klasszikus): menüsor + kis gombos eszköztár (`#classicToolbar`; ikonokat később QSS-sel kaphat). **Szalag mód**: Office 2007-szerű szalag a menüsor helyett (`sugo/ribbon.py`, a Pénzügyi Napló mintájára): Fájl gomb lenyíló menüvel + fülek (Fő, Oldal, Adatbázis, Nézet, Súgó). A kettő ugyanazokat a `QAction`-öket használja, ezért parancs nem vész el, és az állapotok (engedélyezett/bejelölt) közösek; a gyorsbillentyűk az ablakhoz tartoznak, így szalag módban is működnek. A szalag a fülsorra dupla kattintva összecsukható.
- A választás megmarad (`QSettings: ui/toolbar_mode`), a program mindig azzal indul; alapból Menüsor. Váltható: **Nézet → Szalag mód / Menüsor mód (klasszikus)** és **Beállítások → Megjelenés → Eszköztár**.
- **Fájl → Beállítások…** (Ctrl+,): *Megjelenés* (Téma, Eszköztár) és *Általános* (Kezdőoldal összecsukja a fát). Tervezett az Általánosba: tálcaikon, háttérben futás, gyorskereső – finomhangolandó.

## Adatbázis információ és Alkalmazásnapló (Súgó menü)
- **Súgó → Adatbázis információ…** (`sugo/info_dialogs.py`, adatai: `sugo/db_info.py`): a program saját adatbázisának helye és mérete, az utoljára betöltött/mentett `.db` fájl és ideje, az állapot (egyezik a fájllal / nem mentett változások / nincs fájlhoz kötve), név, séma, létrehozás ideje, tartalom (oldal, mappa, Kuka, képek, előzmények), a naplófájl helye. Gombok: Másolás (hibajelentéshez), Adatbázis mappája, Betöltött fájl mappája. A fájlkötés (`meta.synced_file`, `synced_at`) a betöltéskor/mentéskor frissül.
- **Súgó → Alkalmazásnapló…**: a naplófájl élőben frissülő, szint szerint színezett nézete (Szoftver-Tervező `LogDialog` mintájára). Naplózási szint (DEBUG / INFO / WARNING / ERROR) állítható itt és a Beállítások → Általános alatt (azonnal érvényes, megmarad: `QSettings log/level`, alap: INFO); külön megjelenítési szűrő, Frissítés, Naplófájl/Mappa megnyitása, Másolás, Napló törlése.
- Naplófájl: `~/.local/share/debian-sugo/logs/debian-sugo.log` (rotálva: 1 MB × 5), súlyos hibánál `crash.log` is. A Qt saját üzenetei és a kezeletlen kivételek (traceback) is a naplóba kerülnek (`sugo/app_logging.py`). Minden modul `logging.getLogger(__name__)`-t használ.
- Mit naplóz: indulás/kilépés (verziók, adatbázis helye), adatbázis betöltés/mentés/ürítés/új/import/export (INFO, hibák ERROR), Kuka és végleges törlés (INFO/WARNING), fa-műveletek, oldal mentése, kép beszúrása, téma/eszköztár váltás; részletek (oldal megnyitása, szerkesztés indul, mentett oldal mérete) DEBUG szinten.

## Átállás Qt6-ra (PySide6 6.8.2.1) – `qt6` ág
- A program PyQt5 helyett **PySide6**-ot használ (a Szoftver-Tervező és a Pénzügyi Napló is ezt); a verzió a Debian 13 csomagolt `python3-pyside6` verzióját követi (6.8.2.1), csak az Essentials kell (`requirements.txt`).
- Átírás: importok (`PyQt5`→`PySide6`), `pyqtSignal`→`Signal`, `exec_()`→`exec()`, `QAction`/`QActionGroup` a `QtGui`-ba költözött, hatókörös enumok (`Qt.AlignmentFlag.AlignRight`, `QFrame.Shape.HLine` stb.), `QTextCharFormat.setFontFamilies`, verzió-konstansok (`qVersion()`, `PySide6.__version__`). A Napló-eszköztár és a szalag kódja most 1:1 összevethető a másik két projektével.
- Védőkorlát: `tests/test_qt6_port.py` (nincs PyQt5/`exec_`/`setFontFamily` maradvány, a PySide6 verzió egyezik a `requirements.txt` pinjével). A teljes tesztcsomag (297) tiszta venv-ben is lefut.
- Kinézet: ugyanaz a tartalom Qt5 és Qt6 alatt lényegében azonosan jelenik meg; Qt6-ban a `<code>` szövegek fix szélességű betűvel látszanak. A betűtípus a két Qt-csomag eltérő betűkonfigurációja miatt eltérhet.

## Ikonok (`sugo/icons.py`)
- **Nincs saját ikonkészlet és nincs külön megjelenési téma** (csak a Világos/Sötét/Automatikus marad): a műveletek a rendszer ikontémájából kapnak ikont, a Qt beépített ikonjai a tartalék.
- Minden művelethez szabványos (freedesktop) ikonnevek **listája** tartozik: a sima név (Breeze: `document-save`) és a `-symbolic` változat (a modern GTK/Adwaita csak ezt hozza), a végén a `QStyle.StandardPixmap` tartalék. Így KDE- és GTK-témákkal is működik, és ikon nélkül sosem marad művelet. A leképezés egy helyen van (`ACTION_ICONS`, a témafáé: `TREE_ICONS`); új műveletnél ide kell felvenni.
- A PySide6 saját Qt-ja a rendszer platformtémáját nem tölti be, ezért `setup_icon_theme()` induláskor felveszi a szabványos ikonmappákat (XDG), és a témát kideríti: KDE `kdeglobals` → GTK 3/4 `settings.ini` → `gsettings` → telepített Breeze/Adwaita/hicolor (KDE-n a KDE-beállítás az első, máshol a GTK). Csak telepített téma jó. A napló rögzíti a választott témát.
- Sötét témában az ikonok világosra színeződnek (`tint_icon`), a témafa (mappa/oldal) és a Kuka ikonjai is (a Qt standard ikonjai is a rendszertémából jönnek, ami sötéten maradna). Témaváltáskor minden ikon frissül.
- Megjelenik a menükben, a klasszikus eszköztáron (kis ikon + felirat) és a szalagon (28 px ikon a felirat fölött). A `tests/test_icons.py` ellenőrzi, hogy a gépen lévő Breeze/Adwaita minden művelethez ad ikont.

## Betűméretek és címsorok (`sugo/text_sizes.py`)
- **A hiba:** a címsorok betűmérete nem volt állítható. Ok: a Qt a HTML `<h1>`–`<h4>` címkékhez *relatív méretkorrekciót* (FontSizeAdjustment) fűz, a `font-size: xx-large` / `16px` CSS-hez korrekciót vagy pixelméretet, és ezek felülírják az explicit pontméretet. Elég a tulajdonság puszta megléte is: az `<h4>` 0 értékű korrekciót ír, és ettől a 30 pt is az alapméret marad. Újratöltéskor a címke újra beírja. (Csak a H5/H6 és a sima bekezdés működött.)
- **A megoldás:** szerkesztés indításakor `normalize_font_sizes()` a relatív/pixeles méreteket tényleges pontméretre váltja (a kinézet nem változik; px→pt 96/72-vel), ez nem számít módosításnak (nincs „mentetlen" jelzés, nincs visszavonható lépés). A méretállítás a korrekciót is kitisztítja (`clear_size_overrides`). Mentés/újratöltés után az explicit pontméret érvényesül, mert a normalizálás az explicit méretet részesíti előnyben. Szerkesztés nélkül az oldal HTML-je nem változik; az első mentéskor az oldal címsorai pontmérettel kerülnek a fájlba, onnantól stabilak.
- **Betűméret mező:** `QDoubleSpinBox` (tizedes), a kurzornál lévő szöveg *tényleges* méretét mutatja, címsoroknál is; a tooltip is jelzi.
- **Címsor-stílusok** (Normál szöveg, Cím 1–3): előre definiált méret és félkövér (Cím 1: 20 pt, Cím 2: 16 pt, Cím 3: 13 pt; `HEADING_STYLES`), utólag a méret szabadon állítható. A színt a téma adja (nem fix), így sötét módban is olvasható.

## Igazítás (balra / középre / jobbra)

- Három nem kizárólagos, benyomható gomb a formázó eszköztárban; a kijelölt összes bekezdésre hat.
- Állapotok: ami igaz a kijelölésre, az be van nyomva; ha egyik sem (nincs beállítva, vagy a kijelölésben vegyes), egyik sincs benyomva. A benyomott gombra újra kattintva az igazítás beállítása megszűnik.
- Mentés: a Qt a kifejezetten *balra* igazítást nem írja ki, ezért `html_export._keep_left_alignment` blokk-sorrend alapján visszaírja a `text-align:left`-et (csak ha a címkék és a blokkok száma egyezik).
- Az ikonok saját rajzú háromsoros ikonok a téma betűszínével.
