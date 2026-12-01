<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `runmain` – Spustí code.py (nebo jiný soubor) z RAM bez zápisu na desku

[← Všechny příkazy](README.md) · skupina **Program na desce**

- **CircuitPython:** spustí code.py (nebo jiný soubor) z RAM bez zápisu na desku
- **MicroPython:** spustí main.py (nebo jiný soubor) z RAM bez zápisu na desku

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy runmain [soubor]` (zkratka `run`) |
| MicroPython | `.\mpy runmain [soubor]` (zkratka `run`) |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Pošle program do paměti desky a spustí ho - na disk se nic nezapisuje. Hodí se na rychlé vyzkoušení. Moduly, které program importuje, se ale načítají **z desky**: když jste je změnili, nejdřív je nahrajte (`upload`).

## Vlastnosti

- potřebuje sériový port (zavřete předtím REPL a Serial Monitor)
- zastaví program na desce

## Příklady

```powershell
.\cpy runmain             # spustí hlavní program z PC
.\cpy runmain pokus.py    # spustí jiný soubor
.\mpy runmain             # spustí hlavní program z PC
.\mpy runmain pokus.py    # spustí jiný soubor
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
