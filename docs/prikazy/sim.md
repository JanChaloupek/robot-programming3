<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `sim` – Simulace code.py na PC (falešný hardware)

[← Všechny příkazy](README.md) · skupina **Na PC bez desky**

- **CircuitPython:** simulace code.py na PC (falešný hardware)
- **MicroPython:** simulace main.py na PC (falešný hardware)

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy sim [soubor]` |
| MicroPython | `.\mpy sim [soubor]` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Spustí program na PC místo na desce. Moduly desky nahradí falešný hardware z `pc/_fake` a konzole vypisuje, co by dělala LED, displej a bzučák. Klávesy `a` / `b` stisknou tlačítko A / B, `q` simulaci ukončí.

### CircuitPython

Simuluje Pico:ed.

### MicroPython

Simuluje Pico:ed v2, Raspberry Pi Pico nebo micro:bit (na micro:bitu `l` = logo). Bez volby podle připojené desky: micro:bit, jinak Pico:ed.

## Volby

| Volba | Co dělá |
|---|---|
| `--picoed` | simulovat ELECFREAKS Pico:ed v2 *(jen MicroPython)* |
| `--pico` | simulovat Raspberry Pi Pico *(jen MicroPython)* |
| `--microbit` | simulovat BBC micro:bit v2 *(jen MicroPython)* |

## Příklady

```powershell
.\cpy sim               # simulace hlavního programu
.\mpy sim               # simulace hlavního programu
.\mpy sim --microbit    # jako na micro:bitu
```

## V panelu VS Code

Tlačítko **Simulace code.py** (Na PC bez desky), **Simulace main.py** (Na PC bez desky). Ostatní varianty v nabídce **Další příkazy** nebo pravým tlačítkem myši.
