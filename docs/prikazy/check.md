<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `check` – Diagnostika desky

[← Všechny příkazy](README.md) · skupina **Výběr desky a diagnostika**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy check [--no-repl]` |
| MicroPython | `.\mpy check` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Zkontroluje desku a vypíše, co zjistí.

### CircuitPython

Disk (i jestli jde zapisovat - disk jen pro čtení pozná a jednou zkusí restartovat desku), firmware, verzi Pico:ed (v1 / v2), sériový port a test REPL (program se zastaví a znovu spustí), nouzový režim a vypnutý autoreload.

### MicroPython

Odpověď desky, firmware, volnou paměť a místo, soubory na desce a nastavení zmenšení souborů.

## Vlastnosti

- potřebuje sériový port (zavřete předtím REPL a Serial Monitor)
- zastaví program na desce – jen CircuitPython

## Volby

| Volba | Co dělá |
|---|---|
| `--no-repl` | bez testu REPL - program na desce běží dál *(jen CircuitPython)* |

## Příklady

```powershell
.\cpy check
.\mpy check
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
