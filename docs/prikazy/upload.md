<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `upload` – Nahraje projekt na desku (jen změněné soubory)

[← Všechny příkazy](README.md) · skupina **Soubory na desce**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy upload [--all]` |
| MicroPython | `.\mpy upload` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Nahraje na desku soubory projektu: program, vaše moduly a knihovny. Co se nahrává a kam, určuje `.vscode/upload.toml`; přehled bez desky ukáže příkaz `files`.

Nahrávají se jen soubory, které se od desky liší, takže opakované nahrání je rychlé.

### CircuitPython

Soubory se kopírují přímo na disk `CIRCUITPY` (sériový port není potřeba) a `code.py` jde jako poslední. Program pak spustí sám CircuitPython (autoreload). Když je disk jen pro čtení, příkaz jednou zkusí restartovat desku.

### MicroPython

Soubory se nahrávají přes sériový port (`mpremote`). MicroPython program po nahrání **sám nespustí** - spusťte ho příkazem `reset` (v panelu ▶ Spustit main.py).

## Vlastnosti

- potřebuje sériový port (zavřete předtím REPL a Serial Monitor) – jen MicroPython
- zapisuje na desku
- zastaví program na desce – jen MicroPython

## Volby

| Volba | Co dělá |
|---|---|
| `--all` | nahraje všechny soubory, i nezměněné *(jen CircuitPython)* |
| `--stop` | před zápisem zastaví program přes sériový port a po zápisu ho jednou spustí (hodí se pro velká nahrávání nebo když program vypnul autoreload) *(jen CircuitPython)* |
| `--watch` | po zápisu poslouchá sériový port a ukáže, jestli se program spustil a co vypsal (port musí být volný) *(jen CircuitPython)* |

## Příklady

```powershell
.\cpy upload           # nahraje změněné soubory
.\cpy upload --all     # nahraje všechno znovu
.\cpy upload --stop    # program při nahrávání stojí, pak se jednou spustí
.\mpy upload           # nahraje změněné soubory
```

## V panelu VS Code

Tlačítko **Nahrát projekt** (MicroPython), **Nahrát projekt** (CircuitPython). Ostatní varianty v nabídce **Další příkazy** nebo pravým tlačítkem myši.
