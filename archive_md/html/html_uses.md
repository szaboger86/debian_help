# HTML Alapok

## Ezen az oldalon megismerheted a HTML alapvető építőköveit.

### HTML nyelvről

A HTML (HyperText Markup Language) egy jelölőnyelv, amivel a weboldalak szerkezetét hozhatjuk létre. Nem programozási nyelv, hanem "összefűzi" a tartalmakat (szöveg, kép, videó) tag-ek (címkék) segítségével.

### `<body>`

A `<body>` tag tartalmazza a weboldal összes látható tartalmát, beleértve a szöveget, képeket, és a többi elemet. Minden, amit a felhasználó látni fog, ezen a tagon belül kell lennie.

```html
<html>
  <head>
    <title>Az én oldalam</title>
  </head>
  <body>
    <h1>Szia, világ!</h1>
    <p>Ez az én első oldalam.</p>
  </body>
</html>
```

### `<p>`

A `<p>` tag egy bekezdést jelöl a HTML-ben. A böngészők automatikusan helyet hagynak előtte és utána, ami megkönnyíti az olvashatóságot. A kódunkban ez a tag írja ki a magyarázatokat.

```html
<p>Ez az első bekezdés.</p>
<p>Ez a második bekezdés.</p>
```

### `class` attribútum

A `class` attribútummal adhatsz egyedi nevet a HTML elemeidnek, amiket később a CSS-ben (a stílusnyelvben) tudsz megcélozni a formázásához. A programunkban a `code-container` osztályt használtuk a sötét dobozok létrehozásához.

```html
<div class="code-container">
    <h3>Példa</h3>
    <p>Ez a doboz a CSS stílusát használja.</p>
</div>
```
