<p align="center">
  <img src="debian-help-logo.png" alt="Debian Súgó ikon: kérdőjel" width="96">
</p>

<h1 align="center">Debian Súgó</h1>

<p align="center">
  Saját, szerkeszthető Linux-tudásbázis magyarul, egyetlen adatbázisfájlban.
</p>

![A Debian Súgó szerkesztője: szalag, témafa és formázható oldal](docs/kepek/szerkeszto.png)

A Debian Súgó egy asztali jegyzetgyűjtemény Linuxos leírásokhoz, parancsokhoz és
beállításokhoz. Az oldalakat te írod és rendezed, a program pedig kereshetően, egy helyen
tárolja őket. Elsősorban Debian és KDE Plasma alá készül, és aktív fejlesztés alatt áll.

> **Megjegyzés az AI-közreműködésről:** A kód nagy része AI (Claude) segítségével
> készült, emberi tervezés, irányítás és folyamatos ellenőrzés mellett. A
> funkcionalitásért és a projekt irányáért a szerző felel.

## Mit tud?

| Terület | Mit kínál |
|---|---|
| **Témafa** | Oldalak mappákba rendezve, átrendezés húzással |
| **Szerkesztő** | Címsorok, listák, igazítás, színek, betűméret és képek, külön program nélkül |
| **Keresés** | A címekben és az oldalak szövegében is, ékezetek nélkül is |
| **Előzmények** | Oldalanként az utolsó 10 mentés visszaállítható |
| **Kuka** | A törölt oldalak és mappák visszahozhatók |
| **Mentés** | A teljes tartalom egyetlen `.db` fájlba menthető és onnan betölthető |
| **Import és export** | HTML- és Markdown-fájlok behozatala, kimentés HTML-mappába |
| **Megjelenés** | Világos, sötét és automatikus téma, szalag vagy klasszikus menüsor |

<details markdown="1">
<summary><b>Így néz ki sötét témával és klasszikus menüsorral</b></summary>

![A Debian Súgó sötét témával, olvasó nézetben](docs/kepek/sotet.png)

</details>

## Telepítés

```bash
git clone https://github.com/szaboger86/debian_help.git
cd debian_help
```

### Debian csomagból

```bash
bash packaging/deb/build_deb.sh
sudo apt install ./build/debian-sugo.deb
```

A csomag a Debian 13 PySide6-csomagjaira (6.8) épül. A `preview` és a `dev` ágról külön nevű
csomag készül (`debian-sugo-preview.deb`, `debian-sugo-dev.deb`).

### Futtatás forrásból

A `python3-venv` csomag kell hozzá. A telepítő létrehozza a virtuális környezetet, és a
programot az alkalmazásmenübe is felveszi:

```bash
./install-venv.sh
.venv/bin/python debian-sugo.py
```

Ha nem kérsz menübejegyzést: `./install-venv.sh --no-menu`

## Első lépések

A program első indításkor egy rövid példa-súgóval nyílik meg, ezt nyugodtan átírhatod vagy
törölheted.

**Kész tartalom:** a projekt `sources/` mappájában több leírás is van (Debian telepítése, asztali
felületek, terminálparancsok, Python- és HTML-alapok). Behozatal:
**Fájl → Importálás mappából…**, majd válaszd ki a `sources` mappát.

| Billentyű | Művelet |
|---|---|
| `Ctrl+N` / `Ctrl+Shift+N` | Új oldal / új mappa |
| `Ctrl+E` | Szerkesztés |
| `Ctrl+S` | Az oldal mentése |
| `Ctrl+Enter` | Mentés és kilépés a szerkesztésből |
| `F2` / `Del` | Átnevezés / törlés a Kukába (a témafában) |
| `Ctrl+O` | Adatbázis betöltése |
| `Ctrl+Shift+S` | Adatbázis mentése |
| `Alt+Home` | Kezdőoldal |
| `Ctrl+,` | Beállítások |

## Hol vannak az adatok?

| Mi | Hely |
|---|---|
| A súgó tartalma | `~/.local/share/debian-sugo/sugo.db` |
| Napló | `~/.local/share/debian-sugo/logs/` |

A program mindig a saját adatbázisában dolgozik. A máshová mentett `.db` fájlokat csak akkor
módosítja, ha kifejezetten felülíratod őket.

## Licenc

Copyright (c) 2026 Szabó Gergely

Ez a projekt a **CC BY-NC-SA 4.0** licenc alatt áll. Szabadon használható,
módosítható és ingyenesen továbbadható a szerző feltüntetésével, ugyanezen
licenc alatt, de **nem értékesíthető**. Részletek: [LICENSE.md](LICENSE.md)

**Mások munkái, saját licencük alatt:** az ikon a KDE Oxygen ikonkészletéből való (The Oxygen
Team, LGPL), a terminálparancsok oldalának bevezetője pedig a
[magyar Wikipédiából](https://hu.wikipedia.org/wiki/Parancssoros_felhasználói_felület)
(CC BY-SA 4.0), átdolgozva.

Ez egy független projekt, nem a Debian hivatalos része.

## Fejlesztőknek

<details markdown="1">
<summary><b>A projekt szerkezete</b></summary>

```text
debian_help/
├── debian-sugo.py     indító
├── version_info.py    a verziószám egyetlen helye
├── sugo/              a program kódja
├── themes/            világos és sötét téma (QSS)
├── sources/           importálható súgóoldalak
├── archive_html/      az eredeti, kézzel írt HTML-oldalak
├── archive_md/        az oldalak Markdown-változata
├── tools/             átalakító és importáló szkriptek
├── tests/             automatikus tesztek
└── packaging/deb/     a .deb csomag készítése
```

</details>

<details markdown="1">
<summary><b>Tesztek</b></summary>

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -t .
```

</details>

<details markdown="1">
<summary><b>Jegyzetek</b></summary>

- [Verzió, ágak és kiadás](docs/kiadas.md)
- [Az adatbázis felépítése és a tervezési döntések](docs/adatbazis_terv.md)

</details>
