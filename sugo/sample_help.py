"""A kis példa-súgó, amit egy új (üres) adatbázis kaphat. Az oldalak törölhetők."""
from __future__ import annotations

from .store import Store

# (cím, HTML) - egyszerű HTML; a szerkesztő az első mentéskor a saját formájára alakítja
_WELCOME = ("Üdvözöllek!", """
<h1>Üdvözöllek a Debian Súgóban!</h1>
<p>Ez a súgó a saját tudásbázisod: te írod, te rendezed, és minden egyetlen adatbázisfájlban él.</p>
<h2>Mit találsz itt?</h2>
<ul>
<li>A bal oldali fában a témakörök vannak: kattints egy oldalra a megnyitáshoz. Jobb klikkel új oldalt vagy mappát hozhatsz létre, átnevezhetsz és törölhetsz; húzással át is rendezheted a fát.</li>
<li>A keresősáv a címekben és az oldalak szövegében is keres, ékezetek nélkül is.</li>
<li>A jobb oldalon az oldal olvasható; az <b>Oldal → Szerkesztés</b> menüponttal (vagy Ctrl+E) átírhatod.</li>
</ul>
<p>Ez a példa-súgó csak a bemutatáshoz van, nyugodtan töröld vagy írd át az oldalait.</p>
""")

_GUIDE = [
    ("Szerkesztés és formázás", """
<h1>Szerkesztés és formázás</h1>
<p>A szerkesztést az <b>Oldal → Szerkesztés</b> menüponttal (Ctrl+E) indíthatod. Ilyenkor megjelenik az eszköztár, alul pedig a Mentés, Kész és Mégse gomb:</p>
<ul>
<li><b>Stílus:</b> normál szöveg vagy cím (1-3 szintű).</li>
<li><b>Lista:</b> felsorolás és számozott lista.</li>
<li><b>Félkövér, dőlt, aláhúzott</b>, kiemelés és betűszín, valamint betűméret.</li>
<li><b>Kép:</b> beszúrja a kiválasztott képet a kurzor helyére; a kép az adatbázisba kerül.</li>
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
visszaállítható, ha egy módosítás elromlott. Az <b>Oldal</b> menü <b>Korábbi állapotok…</b> pontjában
előnézettel együtt kiválaszthatod, melyikre állítod vissza.</p>
<p>Az oldalak és mappák törlése nem végleges: a törölt elem a <b>Kukába</b> kerül (<b>Oldal</b> menü,
<b>Kuka…</b>), onnan visszaállítható, vagy véglegesen törölhető.</p>
"""),
    ("Az adatbázis", """
<h1>Az adatbázis</h1>
<p>A program a teljes tartalmát (oldalak, a témafa és a képek) egy <b>saját adatbázisban</b> őrzi,
ami újraindítás után is megmarad. Ezt bármikor elmentheted egy <b>.db</b> fájlba, és onnan vissza is töltheted:
a fájl a mentés vagy a betöltés kivételével <b>sosem változik</b>, a szerkesztés mindig a programban zajlik.</p>
<ul>
<li><b>Adatbázis mentése:</b> a program teljes tartalmát egy .db fájlba írja (létező fájlt megerősítés után felülír).</li>
<li><b>Adatbázis betöltése</b> és <b>Legutóbbi adatbázisok:</b> a .db fájl tartalma bekerül a programba, és felülírja a mostanit.
Ha a program tartalma még nincs elmentve, előbb figyelmeztet.</li>
<li><b>Új adatbázis:</b> új, kezdőállapotú tartalom (példa-súgóval vagy üresen); fájlhoz nem nyúl.</li>
<li><b>Importálás mappából:</b> HTML és Markdown oldalak betöltése egy mappából, a képekkel együtt.</li>
<li><b>Exportálás HTML-mappába:</b> az oldalak különálló HTML fájlokként.</li>
<li><b>Adatbázis ürítése:</b> teszteléshez, a program teljes tartalmát törli. A mentett .db fájlokhoz nem nyúl.</li>
</ul>
<p>Az ablak címében látod, melyik fájllal egyezik a program tartalma, és hogy vannak-e azóta nem mentett változások.</p>
"""),
    ("Billentyűparancsok", """
<h1>Billentyűparancsok</h1>
<ul>
<li><b>Ctrl+N / Ctrl+Shift+N</b>: új oldal / új mappa</li>
<li><b>F2 / Del</b> (a fában): átnevezés / törlés a Kukába</li>
<li><b>Ctrl+O</b>: adatbázis betöltése</li>
<li><b>Ctrl+Shift+S</b>: adatbázis mentése</li>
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
