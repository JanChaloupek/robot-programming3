<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `main` – Nahraje jen code.py

[← Všechny příkazy](README.md) · skupina **Soubory na desce**

- **CircuitPython:** nahraje jen code.py
- **MicroPython:** nahraje jen main.py

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy main [--all]` (zkratka `code`) |
| MicroPython | `.\mpy main` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Nahraje na desku jen hlavní program. Rychlejší než `upload`, když jste měnili jen jeho.

### CircuitPython

Program po zápisu spustí autoreload.

### MicroPython

Program se po nahrání nespustí sám - spusťte ho příkazem `reset`.

## Vlastnosti

- potřebuje sériový port (zavřete předtím REPL a Serial Monitor) – jen MicroPython
- zapisuje na desku

## Volby

| Volba | Co dělá |
|---|---|
| `--all` | zapíše i nezměněný soubor *(jen CircuitPython)* |
| `--stop` | před zápisem zastaví program přes sériový port a po zápisu ho jednou spustí (hodí se pro velká nahrávání nebo když program vypnul autoreload) *(jen CircuitPython)* |
| `--watch` | po zápisu poslouchá sériový port a ukáže, jestli se program spustil a co vypsal (port musí být volný) *(jen CircuitPython)* |

## Příklady

```powershell
.\cpy main    # nahraje hlavní program
.\mpy main    # nahraje hlavní program
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
