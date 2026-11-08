# Debian telepítési útmutató

Egyszerű lépések a sikeres telepítéshez

## Telepítési Módok

**Alapértelmezett telepítés**

A telepítés teljesen grafikus, de ha nem szeretnél teljes asztali felületet, a megfelelő ponton ne jelölj ki semmit. A grafikus felületek közül is választhatsz.

**Hátránya:**

- Később kézzel kell beállítanod a `sudo` jogosultságot.

```bash
sudo usermod -aG sudo szaboger
```

**Egyedi telepítés**

Ha a telepítés során a "root login" kérdésre **nem**mel válaszolsz, a `sudo` automatikusan beállításra kerül.

## Bejelentkezéskezelő beállítása

Ha utólag szeretnéd módosítani a bejelentkezéskezelőt (display manager), használd a következő parancsok egyikét:

- `sudo dpkg-reconfigure gdm` (Gnome 3)
- `sudo dpkg-reconfigure lightdm` (XFCE, Lxqt…)
- `sudo dpkg-reconfigure kdm` (KDE 4, 5)

A telepítési útmutató a Debian projekt dokumentációi alapján készült.
