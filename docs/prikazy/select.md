<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `select` – Vybere aktivní desku, když je jich připojeno víc

[← Všechny příkazy](README.md) · skupina **Výběr desky a diagnostika**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy select [disk|port|jméno|auto]` |
| MicroPython | `.\mpy select [port|jméno|auto]` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Určí, se kterou deskou budou příkazy pracovat. Bez parametru nabídne očíslovaný seznam. Vybrat jde portem, u CircuitPythonu i diskem, nebo jménem z příkazu `name` - deska se pak najde i po přepojení do jiného USB. `auto` výběr zruší (použije se první nalezená deska).

Totéž udělá kliknutí na desku v panelu. Kterou desku máte vybranou, ukáže `identify`.

## Příklady

```powershell
.\cpy select           # nabídne seznam
.\cpy select COM5      # podle portu
.\cpy select F:        # podle disku
.\cpy select Robot1    # podle jména
.\cpy select auto      # zrušit výběr
.\mpy select           # nabídne seznam
.\mpy select COM5      # podle portu
.\mpy select Robot1    # podle jména
.\mpy select auto      # zrušit výběr
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
