# HTML Űrlapok

## Alapvető űrlap elemek

### Az `<form>`, `<input>` és `<label>` tag-ek

A webes űrlapok adatgyűjtésre szolgálnak. A `<form>` tag egy konténer az űrlap elemei számára. Az `<input>` tag a beviteli mező, a `<label>` pedig a hozzátartozó címke.

```html
<form>
  <label for="username">Felhasználónév:</label>
  <input type="text" id="username" name="username">
  
  <label for="password">Jelszó:</label>
  <input type="password" id="password" name="password">
  
  <button type="submit">Küldés</button>
</form>
```

### Az `type` attribútum

Az `<input>` tag sokoldalúsága a `type` attribútumából fakad. Ez határozza meg, hogy a beviteli mező hogyan viselkedjen (pl. szöveges mező, jelszómező, gomb).

```html
<!-- Szöveges beviteli mező -->
<input type="text">

<!-- Jelszó mező (a karakterek elrejtve jelennek meg) -->
<input type="password">

<!-- Gomb -->
<input type="submit">
```

## Példa: Belépő űrlap

Felhasználónév:

Jelszó:

Belépés
