<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `help` – Přehled příkazů; s příkazem podrobná nápověda

[← Všechny příkazy](README.md) · skupina **Nastavení a nápověda**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy help [příkaz]` |
| MicroPython | `.\mpy help [příkaz]` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Bez parametru vypíše přehled všech příkazů. S jménem příkazu vypíše podrobnou nápovědu: popis, volby a příklady. Totéž udělá volba `--help` za příkazem. Podrobné návody jsou v `docs/prikazy/`.

## Příklady

```powershell
.\cpy help           # přehled
.\cpy help plot      # nápověda k plot
.\cpy plot --help    # totéž
.\mpy help           # přehled
.\mpy help plot      # nápověda k plot
.\mpy plot --help    # totéž
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
