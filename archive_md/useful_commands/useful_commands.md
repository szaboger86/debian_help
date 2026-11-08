# Hasznos terminal parancsok

Ennél a felhasználói felületnél a felhasználóval való kapcsolattartás parancsok segítségével történik.
A felhasználó a billentyűzeten parancsokat gépel be, melyet a számítógép értelmez, végrehajt, és
az eredményt (ha van) a képernyőn megjeleníti, esetleg hangjelzéssel jelzi
a parancsvégrehajtás befejezését. A kimenet nem csak a monitor lehet,
hanem tetszőleges fájl is.
Parancssori felhasználói felülettel szinte mindegyik operációs
rendszer rendelkezik, mert sok olyan feladat is megoldható vele,
amelyekre a grafikus felhasználói felület nem ad lehetőséget.

**Előnyei, és hátrányai**

Előnyei:

- **gyors különösen automatikus kiegészítés használatával)**
- **rugalmas parancsbevitel (sokféle opció megadható)**
- **automatizálás (kötegelt fájlok, szkriptek végrehajtása)**

Hátrányai:

- **nem szemléletes (általában rövid parancs- és paraméternevek)**
- **időbe telik az elsajátítása**

  

Az apt csomagkezelő parancsai gyakran használtak, az alábbiakban néhány példát találsz a használatukra.

#### 1. A backports tároló teljes tartalmának keresése

```bash
apt search "" --target-release bookworm-backports
```

**Magyarázat:**

**apt search ""**: Ez a parancs minden csomagot megkeres, mivel a keresési feltétel egy üres string.

**--target-release bookworm-backports**: Ez a kapcsoló mondja meg a programnak, hogy csak a bookworm-backports tárolóban keressen.

Ez a parancs hosszú kimenetet fog adni, de ez az, ami a legpontosabban megmutatja a backports tároló teljes tartalmát.

#### 2. Csomag keresése a backports tárolóban

```bash
apt search qbittorrent --target-release bookworm-backports
```

**Magyarázat:**

**apt search qbittorrent**: Megmondja a programnak, hogy a "qbittorrent" nevű csomagra keressen.

**--target-release bookworm-backports**: Ez a kapcsoló szűkíti a keresést, és csak a bookworm-backports tárolóban keresi meg a csomagot.

A kimenetből megtudhatod, hogy van-e a programból frissebb verzió a backports tárolóban, ami telepíthető a stabil kiadásra.
