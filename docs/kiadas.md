# Verzió és kiadás

## Hol van a verziószám?
Egyetlen helyen: a **`version_info.py`** (a projekt gyökerében). Csak ezt kell szerkeszteni; a Névjegy, a naplófejléc,
a `config.py` és a későbbi `.deb` csomagolás is innen olvas. A fejlécében le van írva a verziólépés szabálya
(major / minor / patch). Teszt őrzi, hogy máshol kézzel beírt `APP_VERSION` ne legyen.

```python
APP_VERSION = "0.1.0"
BUILD_CHANNEL = "auto"   # "auto" | "dev" | "preview" | "stable"
```

## Kiadási csatorna
`auto` (ajánlott): a git ágból derül ki: `main` → stable, `preview` → preview, `dev` és minden más ág → dev; git nélkül
(telepített példány) stable. A Névjegyben a csatorna csak akkor látszik, ha nem stable (pl. „0.1.0 (dev)"), mellette a
build (commit, dátum, ág). Így a `dev → preview → main` beolvasztásnál a fájlt nem kell ágonként átírni.

## Ágak
`dev` (fejlesztés) → `preview` (kipróbálás) → `main` (stabil). Helyi repó, remote nélkül. Beolvasztás: `git checkout preview &&
git merge --ff-only dev`, majd `git checkout main && git merge --ff-only preview`.

## .deb csomagolás (terv)
- A csomagoló szkript a verziót a `version_info.py`-ból olvassa, kézzel nem írja be:
  `python3 -c "import version_info; print(version_info.APP_VERSION)"`
- Telepített példányban nincs `.git`, ezért a build közben a szkript a **staging mappába** írja a `sugo/_build_stamp.py`
  fájlt (`BRANCH`, `COMMIT`, `DATE`, `CHANNEL`); a program ezt olvassa a git helyett (`sugo/build_info.py`).
  A fájl a `.gitignore`-ban van, a repóba nem kerül.
- A `requirements.txt` a `PySide6-Essentials` és a `shiboken6` Debian 13-mal egyező verzióját (6.8.2.1) tartalmazza; a `.deb` a rendszer `python3-pyside6.qtcore/qtgui/qtwidgets` csomagjaira épüljön, a verzió-megkötés a fejlesztői környezetnek szól.
