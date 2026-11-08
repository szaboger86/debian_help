<!-- komment a nyelv-ben. -->
# Asztali felületek, és a hozzá tartozó opcionális lehetőségek

# Gnome 3 Desktop Enviroment:

--
### Minimális asztali felület:
* `gnome-session gnome-terminal nautilus`


### Teljes asztali felület: 
* `gnome gnome-audio` 
* `gnome-shell-extension-arc-menu` 
* `gnome-shell-extension gnome-shell-extension-dash-to-panel` 

### gnome-nettool: 
* `ifconfig` 
* `ping` 
* `netstat` 
* `traceroute` 
* `port scanning`
* `DNS lookup` 
* `finger` 
* `whois` 

## XFCE4 Desktop Enviroment: 
* `xfce4-session` 
* `xfce4-panel` 
* `xfce4-terminal` 
* `thunar`
* `xfce4-taskmanager`
* `xfce4-goodies` 


**Amennyiben nem jelenne meg a panel, nyiss egy terminal-t, majd írd be: xfce4-panel**

--
## MATE Desktop Enviroment:

**Minimális asztali felület: mate-desktop-environment-core**

**Teljes asztali felület: mate-desktop-environment-extra**

--







## KDE Desktop Environment:

Minimális asztali felület: kde-plasma-desktop

Teljes asztali felület: kde-full

Hagyományos asztali felület (standard): kde-standard





### Minimális asztali felület melllé:
* `kde-config-gtk-style`
* `kde-config-plymouth`
* `kde-config-sddm`
* `kde-config-systemd`
* `kdenetwork ksysguard`
* `ksystemlog`

--
## Oxygen témához:
* `plasma-theme-oxygen`
* `kwin-decoration-oxygen`
* `kde-style-oxygen-qt5`
* `oxygen-icon-theme`
* `oxygen-sounds`
* `oxygencursors`
* `fonts-oxygen`

--
## Nem szükséges:
* `kde-utils`

--
## Cinnamon Desktop Environment:

**Minimális asztali felület: cinnamon cinnamon-core**

**Teljes asztali felület: cinnamon-desktop-environment**


---
### Wifi beállítás
**Ha a wifi kapcsolódás nem érhető el grafikusan, kommenteld, vagy töröld az előre beállított wufi konfigurációt:**
* `/etc/network/interfaces`
