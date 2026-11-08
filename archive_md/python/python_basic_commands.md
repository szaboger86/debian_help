# Python alapparancsok

## Ezen az oldalon ismerheted meg a Python nyelv alapparancsait.

### `print()`

A `print()` parancs a képernyőre ír ki szöveget vagy változók értékét. Ez a parancs elengedhetetlen a program teszteléséhez és a felhasználóval való kommunikációhoz.

```python
print("Szia, világ!")
nev = "Géza"
print(f"Szia, {nev}!")
```

### `class`

A `class` (osztály) egy sablon, amivel objektumokat hozhatsz létre. Egy osztályban a változókat (tulajdonságokat) és a függvényeket (metódusokat) együtt tudod tárolni. A programunkban a fő ablakot is egy `class`-ként definiáltuk.

```python
class ProgramAblak:
    def __init__(self):
        self.cim = "Szia, világ!"
    
    def megjelenit(self):
        print(self.cim)
```

### `def`

A `def` kulcsszóval hozhatsz létre egy függvényt (vagy metódust, ha egy osztályon belül van). A függvények újra felhasználható kódrészek, amiket később a nevükkel hívhatsz meg.

```python
def osszead(a, b):
    return a + b

osszeg = osszead(5, 3)
print(osszeg)  # 8-at fog kiírni
```

### `if` és `else`

Az `if` és az `else` kulcsszavakkal döntéseket hozhatsz a programodban. Az `if` blokk csak akkor fut le, ha a feltétel igaz. Az `else` blokk akkor, ha az `if` feltétele hamis.

```python
szam = 10
if szam > 5:
    print("A szám nagyobb, mint 5.")
else:
    print("A szám kisebb, mint 5.")
```

### `try` és `except`

A `try` és `except` blokkok a hibakezelésre szolgálnak. A `try`-ba teszed azt a kódot, ami hibát okozhat, az `except` blokk pedig akkor fut le, ha hiba történik.

```python
try:
    print(10 / 0)
except ZeroDivisionError:
    print("Hiba: Nullával nem lehet osztani!")
```

### `pass`

A `pass` egy "semmittevő" parancs. Akkor használják, ha a programnak szintaktikailag szüksége van egy blokkra (pl. egy `if` vagy `def` után), de még nem akarunk bele kódot írni. Ez egyfajta helykitöltő.

```python
def majd_megcsinalom():
    pass

if a == b:
    pass
else:
    print("Nem egyenlőek")
```

### `with`

A `with` utasítás segít a fájlokkal való munkában. Biztosítja, hogy a fájl automatikusan bezáródjon, miután végeztél vele, még akkor is, ha hiba történik.

```python
with open("fajl.txt", "r") as f:
    tartalom = f.read()
    print(tartalom)
```

### Webes és grafikus felület elemei

Ezek az elemek a programod grafikus felületéért felelnek, a PyQt5 könyvtárból származnak, nem a Python alap parancsai.

- **`QApplication`:** Ez hozza létre a teljes grafikus alkalmazást. Minden PyQt programnak ezzel kell kezdődnie.
- **`QMessageBox`:** Ezzel a parancssal tudsz felugró ablakokat megjeleníteni, amik a felhasználóval kommunikálnak (pl. figyelmeztetés, hibaüzenet).
- **`Exception`:** Ez egy általános hibaosztály a Pythonban. A `try/except` blokkoknál ezzel tudsz lekezelni mindenféle hibát.

## Hibakeresés

### A vessző esete

Ahogy tapasztaltad is, egy apró hiba, mint a hiányzó vessző, sok hibát okozhat. Ennek oka, hogy a Python listáit és szótárait (amilyen a menüstruktúrád is) vesszővel kell tagolni. Ha egy vessző hiányzik, a program nem tudja, hol ér véget az egyik elem és hol kezdődik a következő, ezért hibás kódot jelez.

A hibajelzések sokszor a hiba utáni sorra vonatkoznak, ami félrevezető lehet. A legjobb módszer ilyenkor a következő:

- Nézd meg a hibajelzésben szereplő sort.
- Ha a sorban minden rendben van, nézd meg az előtte lévő sort is.
- Gyakran egy hiányzó zárójel, vagy egy hiányzó vessző az oka a hibának.

Ez egy nagyon fontos tanulság, amit minden programozónak meg kell tanulnia!

### Nyelvi szabályok: Behúzás, vessző használat, elválasztás

A Python nagyon szigorú a formázási szabályokkal kapcsolatban. A kódnak nem csak helyesnek kell lennie, de olvashatónak is. Ha figyelmet fordítasz a következőkre, elkerülheted a leggyakoribb szintaktikai hibákat.

#### Behúzás (Indentation)

A Pythonban a behúzás nem csak a szépségért van, hanem a kódblokkokat is kijelöli. Minden kódblokknak, ami egy `:` után következik (pl. egy `if`, `for`, `def`, vagy `class` után) azonos behúzással kell kezdődnie. A standard egy behúzásra **négy szóköz** használata.

```python
# Helyes behúzás
if szam > 5:
    print("A szám nagyobb, mint 5.")
    print("Szia.") # Ez a sor is az if blokk része

# Helytelen behúzás (SyntaxError-t okoz)
if szam > 5:
    print("A szám nagyobb, mint 5.")
        print("Szia.")
```

#### Vessző használat (Comma Usage)

A vesszők elválasztják a listák, szótárak, és függvények elemeit. Fontos, hogy ne hagyd ki a vesszőt, ahol szükség van rá, mert ez szintaktikai hibát okoz.

```python
# Helyes vesszőhasználat listákban és szótárakban
lista = [1, 2, 3]
szotar = {"nev": "Géza", "kor": 30}

# Helytelen vesszőhasználat (SyntaxError-t okoz)
lista = [1 2 3]
szotar = {"nev": "Géza" "kor": 30}
```

#### Elválasztás (Spacing)

A szóközök helyes használata javítja a kód olvashatóságát. Javasolt szóközöket használni az operátorok körül (`=`, `+`, `-`, stb.), és a függvényhívásoknál is.

```python
# Helyes elválasztás
szam = 10
osszeg = szam + 5

# Kevésbé olvasható
szam=10
osszeg=szam+5
```
