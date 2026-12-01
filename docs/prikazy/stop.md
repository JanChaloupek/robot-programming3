<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `stop` – Zastaví program (Ctrl+C), deska zůstane v REPL

[← Všechny příkazy](README.md) · skupina **Program na desce**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy stop [--wait]` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Zastaví běžící program jako `Ctrl+C`. Deska pak čeká v REPL, dokud program znovu nespustíte (`reset`) nebo nenahrajete nový.

## Vlastnosti

- potřebuje sériový port (zavřete předtím REPL a Serial Monitor)
- zastaví program na desce

## Volby

| Volba | Co dělá |
|---|---|
| `--wait` | nejdřív počká, až se deska připojí - tak jde zastavit i program, který desku hned po startu zahltí |

## Příklady

```powershell
.\cpy stop
.\cpy stop --wait    # a pak připojte desku
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
