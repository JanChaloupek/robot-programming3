<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `devices` – Jaké desky jsou připojené (CircuitPython i MicroPython)

[← Všechny příkazy](README.md) · skupina **Výběr desky a diagnostika**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy devices` |
| MicroPython | `.\mpy devices` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Vypíše připojené desky: port, disk, jméno desky (`name`), firmware a která je vybraná. Sériové porty neotevírá, takže nevadí běžícímu REPL ani monitoru. Stejně funguje i `python .vscode/deska.py devices`.

## Volby

| Volba | Co dělá |
|---|---|
| `--json` | výpis jako JSON (čte ho panel ve VS Code) |

## Příklady

```powershell
.\cpy devices
.\mpy devices
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
