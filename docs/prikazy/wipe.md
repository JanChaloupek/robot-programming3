<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `wipe` – Smaže všechny soubory na desce (zeptá se)

[← Všechny příkazy](README.md) · skupina **Soubory na desce**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy wipe [--format]` |
| MicroPython | `.\mpy wipe` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

> [!CAUTION]
> **Pozor: příkaz nevratně smaže data na desce.**

## Co dělá

Smaže z desky všechny soubory a složky - program, moduly i knihovny. Hodí se pro čistý začátek. Operace je **nevratná**: co nemáte v projektu na PC, je pryč.

### CircuitPython

`boot_out.txt` zůstane (zapisuje ho CircuitPython sám).

### MicroPython

Smaže se i `boot.py` a `main.py`; MicroPython pak po startu nic nespustí.

## Vlastnosti

- potřebuje sériový port (zavřete předtím REPL a Serial Monitor) – jen MicroPython
- zapisuje na desku

## Volby

| Volba | Co dělá |
|---|---|
| `--format` | místo mazání disk přeformátuje (`storage.erase_filesystem`) - když je souborový systém poškozený *(jen CircuitPython)* |
| `--stop` | před zápisem zastaví program přes sériový port a po zápisu ho jednou spustí (hodí se pro velká nahrávání nebo když program vypnul autoreload) *(jen CircuitPython)* |
| `--watch` | po zápisu poslouchá sériový port a ukáže, jestli se program spustil a co vypsal (port musí být volný) *(jen CircuitPython)* |

## Příklady

```powershell
.\cpy wipe          # zeptá se a smaže
.\cpy wipe --yes    # bez otázky
.\mpy wipe          # zeptá se a smaže
.\mpy wipe --yes    # bez otázky
```

## V panelu VS Code

Tlačítko **Smazat desku** (MicroPython), **Smazat desku** (CircuitPython). Ostatní varianty v nabídce **Další příkazy** nebo pravým tlačítkem myši.
