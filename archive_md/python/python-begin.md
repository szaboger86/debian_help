# A Python beállításai .py fájl futtatásához, könnyű szerkesztéséhez

![](logo1.png)

Ahoz hogy futtass egy python programot, a következőt kell telepítened:

## - Telepítsd a python3-pip csomagot:

- **sudo apt install python3-pip**

### - Hozd létre a virtuális környezetet (érdemes minden programnak saját környezet)

- **python3 -m venv (program-neve)\_env**

(A \_env -elhagyható)

## - Aktiváld a környezetet:

- **source debian-sugo\_env/bin/activate**

### - Telepítsd a PyQt5 csomagot (vagy a KDE Qt verziójának megfelelőt)

- **pip install PyQt5 odfpy**

Szerkesztéséhez használhatsz bármilyen szövegszerkesztőt, de ajánlott a **Kate**  
 vagy a **Microsoft Visual Studio Code**

## A Visual Studio telepítése:

- **Áruház, csomagkezelő (GUI)**
- **Parancssor**

Parancssor esetén: **sudo snap install --classic code # or code-insiders**

#### - A VS Code beállításai

Miután telepítetted a programot, érdemes beállítanod a következőket:

#### Ajánlott bővítmények

A VS Code ereje a bővíthetőségében rejlik. Telepítsd a következőket a hatékony fejlesztéshez:

- **Python (Microsoft):** A hivatalos bővítmény a kód-kiegészítéshez, hibakereséshez és formázáshoz.
- **Pylance:** Gyorsabb kód-elemzést és kiegészítést biztosít.
- **Black Formatter:** Automatikusan formázza a kódodat.

#### Az értelmező kiválasztása

A VS Code-ban a `Ctrl+Shift+P` paranccsal nyisd meg a parancspalettát, majd írd be a `Python: Select Interpreter` parancsot. Válaszd ki a virtuális környezetedet (pl. `debian-sugo_env`).

#### A Python fájlok futtatása

A program futtatásához nyiss meg egy terminált a VS Code-ban, és add ki a következő parancsot:

`python3 (fajl-neve).py`
