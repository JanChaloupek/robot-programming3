<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `name` – Pojmenuje aktivní desku (např. Robot1)

[← Všechny příkazy](README.md) · skupina **Výběr desky a diagnostika**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy name [jméno]` |
| MicroPython | `.\mpy name [jméno]` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Uloží jméno aktivní desky. Jméno patří desce (číslu UID jejího čipu), ne portu ani disku, takže platí i po `wipe`, po přehrání firmwaru a po přepojení do jiného USB - ale jen na tomto PC. Jméno pak ukazují `devices`, `select` a panel a deska se dá vybrat jménem (`select Robot1`).

Bez jména příkaz vypíše jméno aktivní desky a všechny pojmenované desky. Jméno má nejvýš 24 znaků (písmena, číslice, mezera, `.`, `-`, `_`) a jedno jméno může mít jen jedna deska.

## Volby

| Volba | Co dělá |
|---|---|
| `--clear` | jméno zruší |

## Příklady

```powershell
.\cpy name Robot1     # pojmenuje aktivní desku
.\cpy name            # ukáže jména
.\cpy name --clear    # zruší jméno
.\mpy name Robot1     # pojmenuje aktivní desku
.\mpy name            # ukáže jména
.\mpy name --clear    # zruší jméno
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
