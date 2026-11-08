# Harry Potter és a Bölcsek köve - wine

A Harry Potter 1 a te esetedben a következő beállítások kombinációjával működik stabilan és teljes képernyőn:

## Rendszerkövetelmények

- Rendszer: Ubuntu 24.04 LTS (Xorg-on)
- Wine Prefix: Alapértelmezett (~/.wine)
- Wine Verzió: Alapértelmezett (ami az Ubuntu tárolóiból jött)

## Beállítások

### winecfg beállítások

A winecfg-ben a következőket kell beállítanod:

- Windows verzió: **Windows XP**
- Grafika fül:
  - Virtuális asztal emulálása (Emulate a virtual desktop): Kikapcsolva.
  - Ablakkezelő engedélyezése az ablakok díszítésére (Allow the window manager to decorate the windows): Bekapcsolva.
- Függvénykönyvtárak (Libraries) fül:
  - A d3dx9\_24 és d3dx9\_43 könyvtárakat állítsd **natív (native)** módra.

### regedit beállítás

A `wine regedit` paranccsal elérhető beállítások:

- A `HKEY_CURRENT_USER\Software\Wine\Direct3D` alatt:
  - Hozd létre a `DirectDrawRenderer` nevű karakterlánc (string) értéket, és add meg neki az `opengl` értéket.

Ez egy klasszikus és gyakran alkalmazott beállítási kombináció a régi DirectX 8/9-es játékokhoz Wine alatt. Most már tudod, mit kell keresni és beállítani, ha hasonló problémával találkozol!

## Összegzés a Harry Potter 1 Sikeréhez

A kulcsfontosságú beállítások, amikkel a Harry Potter 1 most stabilan, teljes képernyőn fut az Ubuntu 24.04 LTS (Xorg-on) rendszeren, a következők:

- **Rendszer:** Ubuntu 24.04 LTS (fontos, hogy Xorg grafikus szerveren fusson).
- **Wine Prefix:** Az alapértelmezett Wine prefix (`~/.wine`).
- **Wine Verzió:** Az Ubuntu tárolóiból telepített alapértelmezett Wine verzió.
- **winecfg beállítások** (a .wine prefixhez):
  - Windows verzió: Windows XP.
  - Grafika fül:
    - Emulate a virtual desktop (Virtuális asztal emulálása): Kikapcsolva.
    - Allow the window manager to decorate the windows (Ablakkezelő engedélyezése az ablakok díszítésére): Bekapcsolva.
    - Allow the window manager to control the windows (Ablakkezelő engedélyezése az ablakok vezérlésére): Bekapcsolva.
  - Függvénykönyvtárak (Libraries fül):
    - d3dx9\_24 - d3dx9\_43: Beállítva natív (native) módra.
    - ddraw, dinput, directplay: Nincsenek felülírva (azaz a beépített (builtin) Wine verziókat használják).
- **regedit beállítás** (`wine regedit` paranccsal elérhető, a `~/.wine` prefixben):
  - A `HKEY_CURRENT_USER\Software\Wine\Direct3D` kulcs alatt:
    - Hozd létre (ha nincs) vagy módosítsd a `DirectDrawRenderer` nevű Karakterlánc érték-et, és állítsd az értékét `opengl`-re.

## Mire figyelj újratelepítés esetén?

Ha egyszer a nulláról kell kezdened (például újratelepíted az Ubuntu-t, vagy törlöd a Wine prefixet), akkor a fenti lépések pontos betartásával (különösen a winetricks parancsok futtatásával a d3dx9\_xx telepítéséhez, majd a regedit módosítással a DirectDrawRenderer-hez) újra működőképessé teheted a játékot.
