<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `setup` – Kompletní příprava desky: wipe + upload + list (zeptá se)

[← Všechny příkazy](README.md) · skupina **Soubory na desce**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy setup` |
| MicroPython | `.\mpy setup` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

> [!CAUTION]
> **Pozor: příkaz nevratně smaže data na desce.**

## Co dělá

Připraví desku od nuly: smaže z ní všechno, nahraje celý projekt a vypíše, co na desce je. Hodí se pro novou desku nebo když si nejste jisti, co na desce zůstalo. Smazání je **nevratné**.

## Vlastnosti

- potřebuje sériový port (zavřete předtím REPL a Serial Monitor) – jen MicroPython
- zapisuje na desku

## Volby

| Volba | Co dělá |
|---|---|
| `--stop` | před zápisem zastaví program přes sériový port a po zápisu ho jednou spustí (hodí se pro velká nahrávání nebo když program vypnul autoreload) *(jen CircuitPython)* |
| `--watch` | po zápisu poslouchá sériový port a ukáže, jestli se program spustil a co vypsal (port musí být volný) *(jen CircuitPython)* |

## Příklady

```powershell
.\cpy setup    # zeptá se, smaže a nahraje
.\mpy setup    # zeptá se, smaže a nahraje
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
