<!-- komment a nyelv-ben. -->
# Itt hasznos terminal parancsokat sorolunk fel

Szoftverek keresése:

apt search "" --target-release bookworm-backports


Magyarázat:

    apt search "": Ez a parancs minden csomagot megkeres, mivel a keresési feltétel egy üres string.

    --target-release bookworm-backports: Ez a kapcsoló mondja meg a programnak, hogy csak a bookworm-backports tárolóban keressen.

Ez a parancs hosszú kimenetet fog adni, de ez az, ami a legpontosabban megmutatja a backports tároló teljes tartalmát.


apt search qbittorrent --target-release bookworm-backports

Magyarázat:

    apt search qbittorrent: Megmondja a programnak, hogy a "qbittorrent" nevű csomagra keressen.

    --target-release bookworm-backports: Ez a kapcsoló szűkíti a keresést, és csak a bookworm-backports tárolóban keresi meg a csomagot.

A kimenetből megtudhatod, hogy van-e a programból frissebb verzió a backports tárolóban, ami telepíthető a stabil kiadásra.

