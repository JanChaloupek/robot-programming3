<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `minify` – Zmenšení .py souborů při nahrávání (šetří místo)

[← Všechny příkazy](README.md) · skupina **Nastavení a nápověda**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy minify [off|simple|full]` |
| MicroPython | `.\mpy minify [off|simple|full|max]` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Zapne nebo vypne zmenšování `.py` souborů při nahrávání: `simple` odstraní komentáře a prázdné řádky, `full` navíc zkrátí jména. Zdrojáky v projektu se nemění. Nastavení se pamatuje v projektu. Bez parametru ukáže stav a kolik by se ušetřilo.

- `minify keep <jména>` - jména, která se nikdy nepřejmenují (`unkeep` = odebrat)
- `minify exclude <soubory>` - soubory, které se nezmenšují (`include` = vrátit)

### CircuitPython

Na Pico:ed obvykle není potřeba.

### MicroPython

Hlavně pro micro:bit (asi 20 kB místa). `max` navíc sloučí program a moduly do jednoho souboru. Podrobně v `docs/MicroBit.md`.

## Příklady

```powershell
.\cpy minify           # ukáže stav
.\cpy minify simple    # zapne
.\cpy minify off       # vypne
.\mpy minify           # ukáže stav
.\mpy minify simple    # zapne
.\mpy minify off       # vypne
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
