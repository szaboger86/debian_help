"""Egyetlen közös forrás a program verziójához és kiadási csatornájához.

Ezt a fájlt kell módosítani kiadáskor. A verziószámot máshol (config.py, Névjegy,
naplófejléc, csomagolás) NE írd át kézzel, azok innen olvasnak.

Verziólépés (major.minor.patch):
    Nagy funkció / átalakítás:       0.3.0 --> 1.0.0   (major)
    Kisebb újítás / bővítés:         0.3.0 --> 0.4.0   (minor)
    Javítás / apró finomítás:        0.3.0 --> 0.3.1   (patch)

major: nagy funkció vagy átalakítás, pl. egy komplett új alrendszer (adatbázisos tárolás, szalag mód),
       vagy olyan változás, ami érdemben átalakítja, hogyan használod a programot.
minor: kisebb újítás a meglévő rendszeren belül, pl. új ablak (Adatbázis információ), új beállítás.
patch: hibajavítás, finomítás, amit önállóan is ki lehetne adni.

BUILD_CHANNEL:
    "auto"    - a git ágból derül ki: main -> stable, preview -> preview, dev (és minden más ág) -> dev;
                ha nincs git (telepített/csomagolt példány), akkor stable. Ez az ajánlott, így a
                dev -> preview -> main beolvasztásnál ezt a fájlt nem kell ágonként átírni.
    "dev" | "preview" | "stable" - kézzel rögzített csatorna (az automatikus felismerést felülírja).
"""

APP_VERSION = "0.1.0"
BUILD_CHANNEL = "auto"  # "auto" | "dev" | "preview" | "stable"
