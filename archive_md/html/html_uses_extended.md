# Bővebb HTML Alapok

A weboldalak nem csupán szövegből állnak. Ez a példa megmutatja, hogyan adhatsz hozzá listákat, linkeket és képeket a tartalmadhoz.

## Listák (`<ul>` és `<ol>`)

A listák segítik a tartalmak rendszerezését. Az `<ul>` (unordered list) egy számozatlan, a `<ol>` (ordered list) pedig egy számozott listát hoz létre.

```html
<!-- Számozatlan lista -->
<ul>
  <li> HTML </li>
  <li> CSS </li>
  <li> JavaScript </li>
</ul>

<!-- Számozott lista -->
<ol>
  <li> Tervezés </li>
  <li> Kódolás </li>
  <li> Tesztelés </li>
</ol>
```

## Linkek (`<a>`)

Az `<a>` tag segítségével tudunk hivatkozásokat létrehozni más weboldalakra. A `href` (hypertext reference) attribútum adja meg a céloldal címét.

```html
<a href="https://www.google.com"> Ugrás a Google-re </a>
```

## Képek (`<img>`)

A `<img>` tag képeket szúr be az oldalra. Az `src` (source) attribútum a kép elérési útvonalát adja meg, az `alt` (alternative text) pedig egy szöveges leírást, ami akkor jelenik meg, ha a kép nem töltődik be, vagy képernyőolvasó programok használják.

```html
<img src="https://placehold.co/400x200/cccccc/333333?text=Kép+helye" alt="Helykitöltő kép">
```

## Nézd meg a gyakorlatban!

Itt a felsorolt elemeket láthatod működés közben, a magyarázatok nélkül:

### Kedvenc nyelveim

- HTML
- CSS
- JavaScript

[Kattints ide, hogy eljuss a Google-re!](https://www.google.com)
![Helykitöltő kép](https://placehold.co/400x200/cccccc/333333?text=Példa+kép)
