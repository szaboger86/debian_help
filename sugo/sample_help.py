"""A kis példa-súgó, amit egy új (üres) adatbázis kaphat. Az oldalak törölhetők."""
from __future__ import annotations

from .store import Store

# (cím, HTML) - egyszerű HTML; a szerkesztő az első mentéskor a saját formájára alakítja
_WELCOME = ("Üdvözöllek!", """
<h1>Üdvözöllek a Debian Súgóban!</h1>
<p>Ez a súgó a saját tudásbázisod: te írod, te rendezed, és minden egyetlen adatbázisfájlban él.</p>
<h2>Mit találsz itt?</h2>
<ul>
<li>A bal oldali fában a témakörök vannak: kattints egy oldalra a megnyitáshoz.</li>
<li>A keresősáv a címekben és az oldalak szövegében is keres, ékezetek nélkül is.</li>
<li>A jobb oldalon az oldal olvasható; a <b>Szerkesztés</b> gombbal (vagy Ctrl+E) átírhatod.</li>
</ul>
<p>Ez a példa-súgó csak a bemutatáshoz van, nyugodtan töröld vagy írd át az oldalait.</p>
""")

_GUIDE = [
    ("Szerkesztés és formázás", """
<h1>Szerkesztés és formázás</h1>
<p>A szerkesztéshez kattints a <b>Szerkesztés</b> gombra. Ilyenkor megjelenik az eszköztár:</p>
<ul>
<li><b>Stílus:</b> normál szöveg vagy cím (1-3 szintű).</li>
<li><b>Lista:</b> felsorolás és számozott lista.</li>
<li><b>Félkövér, dőlt, aláhúzott</b>, kiemelés és betűszín, valamint betűméret.</li>
</ul>
<p>Amit látsz a szerkesztőben, az kerül mentésre: a formázás nem vész el.</p>
<h2>Mentés és kilépés</h2>
<ul>
<li><b>Mentés</b> (Ctrl+S): ment, és a szerkesztésben maradsz.</li>
<li><b>Kész</b> (Ctrl+Enter): ment, és visszatér az olvasó nézetbe.</li>
<li><b>Mégse</b>: elveti a módosításokat.</li>
</ul>
"""),
    ("Előzmények és Kuka", """
<h1>Előzmények és Kuka</h1>
<p>Minden mentéskor az oldal régi állapota is megmarad: oldalanként az <b>utolsó 10 mentés</b>
visszaállítható, ha egy módosítás elromlott.</p>
<p>Az oldalak és mappák törlése nem végleges: a törölt elem a <b>Kukába</b> kerül,
onnan visszaállítható, vagy véglegesen törölhető.</p>
"""),
    ("Az adatbázis", """
<h1>Az adatbázis</h1>
<p>A súgó teljes tartalma (oldalak, a témafa és a képek) egyetlen <b>.db</b> fájlban van.
Ezt bárhová átmásolhatod: ha egy másik gépen a Fájl menüben megnyitod, minden ott lesz.</p>
<ul>
<li><b>Új adatbázis:</b> üres súgót hoz létre.</li>
<li><b>Megnyitás:</b> egy meglévő adatbázis betöltése.</li>
<li><b>Mentés másként:</b> biztonsági másolat az aktuális állapotról.</li>
<li><b>Importálás mappából:</b> HTML oldalak betöltése egy mappából.</li>
</ul>
<p>A program egyszerre egy adatbázist tart nyitva; a legutóbbiakat megjegyzi.</p>
"""),
    ("Billentyűparancsok", """
<h1>Billentyűparancsok</h1>
<ul>
<li><b>Ctrl+E</b>: szerkesztés indítása</li>
<li><b>Ctrl+S</b>: mentés</li>
<li><b>Ctrl+Enter</b>: mentés és kilépés a szerkesztésből</li>
<li><b>Ctrl+B / Ctrl+I / Ctrl+U</b>: félkövér, dőlt, aláhúzott</li>
<li><b>F1</b>: súgó</li>
<li><b>Ctrl+Q</b>: kilépés</li>
</ul>
"""),
]


def populate_sample(store: Store) -> list[int]:
    """Betölti a példa-súgót. Az oldalak azonosítóit adja vissza (a Üdvözöllek! az első)."""
    ids: list[int] = []
    with store.transaction():
        ids.append(store.add_page(None, _WELCOME[0], _WELCOME[1].strip()))
        folder = store.add_folder(None, "Első lépések")
        for title, html in _GUIDE:
            ids.append(store.add_page(folder, title, html.strip()))
    return ids
