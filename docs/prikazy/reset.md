<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `reset` – Znovu spustí code.py

[← Všechny příkazy](README.md) · skupina **Program na desce**

- **CircuitPython:** znovu spustí code.py
- **MicroPython:** spustí main.py (restart desky)

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy reset [--hard]` |
| MicroPython | `.\mpy reset [--hard]` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Spustí program na desce znovu od začátku (měkký restart, jako `Ctrl+D` v REPL) a ukáže jeho první výstup.

### MicroPython

U MicroPythonu je to způsob, jak spustit program po nahrání.

## Vlastnosti

- potřebuje sériový port (zavřete předtím REPL a Serial Monitor)
- zastaví program na desce

## Volby

| Volba | Co dělá |
|---|---|
| `--hard` | restart celé desky (jako tlačítko RESET): deska se odpojí z USB a znovu připojí |

## Příklady

```powershell
.\cpy reset           # program znovu od začátku
.\cpy reset --hard    # restart celé desky
.\mpy reset           # program znovu od začátku
.\mpy reset --hard    # restart celé desky
```

## V panelu VS Code

Tlačítko **Spustit main.py** (MicroPython), **Restartovat program** (CircuitPython). Ostatní varianty v nabídce **Další příkazy** nebo pravým tlačítkem myši.
