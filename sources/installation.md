<!-- komment a nyelv-ben. -->
# Debian telepítési Útmutató

Ha nem szeretnél később a sudo beállításokkal foglalkozni, válasz az egyedi telepítést!
A telepítés teljesen grafikus, ha nem akarsz teljes asztali felületet, akkor ne jelölj ki semmit a megfelelő helyen!
Normál telepítésnél is van lehetőség Asztali felületek választására.

---

## Szükséged lesz a sudo beállítására kézileg:

`usermod -aG {Group} {Username}`

Például: `sudo usermod -aG sudo szaboger`

* `sudo`: Work with root rights
* `usermod`: changes a user account
* `aG`: –append (adds the user to further groups), G = –groups (groups)

---

## Egyedi telepítés:
root login: nem (ha igen, nem használhatsz sudo-t)

* `linux-header` (a kernel verziójának megfelelő csomag)

Bejelentkezéskezelő módosítása:

* `sudo dpkg-reconfigure gdm` (Gnome 3)
* `sudo dpkg-reconfigure lightdm` (XFCE, Lxqt…)
* `sudo dpkg-reconfigure kdm` (KDE 4, 5)
