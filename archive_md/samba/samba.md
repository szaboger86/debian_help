<!-- komment a nyelv-ben. -->
# Samba fájlmegosztási beállítások

FONTOS: A samba megosztás nembiztos hogy működik az újabb kernell-el....

A probléma, hogy a "szaboger" felhasználó nem tagja a "sambashare" csoportnak, a következő paranccsal orvosolható a parancssorban (CLI): 1.sudo usermod -aG sambashare szaboger

Magyarázat: 
sudo: Ezzel a paranccsal rendszergazdai (root) jogosultságokkal hajtod végre a következő parancsot, ami szükséges a felhasználói csoportok módosításához.

usermod: Ez a parancs a felhasználói fiókok módosítására szolgál.

-a: Ez a kapcsoló az "append" (hozzáfűz) rövidítése. Azt jelenti, hogy a felhasználót hozzá kell adni a megadott csoporthoz, anélkül, hogy eltávolítanád a többi csoportból, aminek már tagja.

-G sambashare: Ez határozza meg a csoport nevét (sambashare), amelyhez hozzá szeretnéd adni a felhasználót. Fontos, hogy itt nagy G betű van (supplementary groups).

szaboger: Ez a felhasználónév, akit hozzá szeretnél adni a csoporthoz.


2.sudo smbpasswd -a szaboger
3.sudo systemctl restart smbd nmbd
