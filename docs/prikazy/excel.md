<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `excel` – Uložené měření pro český Excel (středník, desetinná čárka)

[← Všechny příkazy](README.md) · skupina **Výstup, graf a měření**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy excel [soubor]` |
| MicroPython | `.\mpy excel [soubor]` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Převede uložené měření (`.csv` z `plot`) do tvaru pro český Excel: středník jako oddělovač, desetinná čárka, kódování UTF-8 s BOM. Vznikne vedle něj `<jméno>_excel.csv`. Bez jména vezme nejnovější měření v `data/`. Deska není potřeba.

## Příklady

```powershell
.\cpy excel                       # nejnovější měření
.\cpy excel graf_motor_rozjezd    # konkrétní soubor (přípona není nutná)
.\mpy excel                       # nejnovější měření
.\mpy excel graf_motor_rozjezd    # konkrétní soubor (přípona není nutná)
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
