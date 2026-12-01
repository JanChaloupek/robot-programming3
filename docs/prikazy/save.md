<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `save` – Zkopíruje jeden soubor na desku (volá ho Run on Save po Ctrl+S)

[← Všechny příkazy](README.md) · skupina **Soubory na desce**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy save <soubor>` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Zkopíruje na disk `CIRCUITPY` jeden soubor, pokud ho pravidla v `.vscode/upload.toml` povolují a liší se od desky. Tohle volá rozšíření **Run on Save** po každém `Ctrl+S` - ručně ho potřebujete jen výjimečně.

Sériový port nepoužívá, funguje i s otevřeným Serial Monitorem.

## Vlastnosti

- zapisuje na desku

## Příklady

```powershell
.\cpy save code.py    # zkopíruje code.py
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
