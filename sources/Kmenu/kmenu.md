## KDE Menü beállításai

# Menübejegyzés létrehozása


* `KDE Menüszerkesztővel`
* `.desktop fájl létrehozásával`



## 2. módszer:

Készítsd el az alkalmazáshoz a .desktop bejegyzést (akár az asztalon is......) :

Tartalma legyen a következő:
(A következő elemeket a KDE automatikusan hozzáadja, nem kell neked beleírni:)

### X-KDE-SubstituteUID=false
### X-KDE-Username=


* `[Desktop Entry]`
* `Comment[hu_HU]=`
* `Comment=`
* `Exec=/home/szaboger/szoftverforrások-python/software-sources.py`
* `GenericName[hu_HU]=`
* `GenericName=`
* `Icon=yast-software-group`
* `MimeType=`
* `Name[hu_HU]=Szoftverforrások megjelenítése`
* `Name=Szoftverforrások megjelenítése`
* `Path=`
* `StartupNotify=true`
* `Terminal=false`
* `TerminalOptions=`
* `Type=Application`
* `X-KDE-SubstituteUID=false`
* `X-KDE-Username=`
* `Categories=System;`

#### Az Exec= , Name=, Comment=, értelmszerűen kitöltendő

#### A Categories= sor fogja meghatározni melyik kategóriába fog megjelenni.
