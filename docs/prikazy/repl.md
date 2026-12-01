<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `repl` – Interaktivní konzole Pythonu na desce (konec: Ctrl+])

[← Všechny příkazy](README.md) · skupina **Program na desce**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy repl` |
| MicroPython | `.\mpy repl` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Otevře konzoli (REPL) desky: můžete psát příkazy Pythonu a hned vidět výsledek, nebo sledovat výpisy programu. `Ctrl+C` zastaví program, `Ctrl+D` ho spustí znovu, `Ctrl+]` konzoli zavře.

## Vlastnosti

- potřebuje sériový port (zavřete předtím REPL a Serial Monitor)

## Příklady

```powershell
.\cpy repl
.\mpy repl
```

## V panelu VS Code

Tlačítko **Konzole (REPL)** (MicroPython), **Konzole (REPL)** (CircuitPython). Ostatní varianty v nabídce **Další příkazy** nebo pravým tlačítkem myši.
