<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `bootloader` – Přepne desku do režimu BOOTSEL (disk RPI-RP2 / RP2350)

[← Všechny příkazy](README.md) · skupina **Firmware (mění desku)**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy bootloader` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

> [!CAUTION]
> **Pozor: příkaz mění firmware desky.** Používejte ho jen, když víte, proč.

## Co dělá

Přepne desku do režimu pro nahrání firmwaru (BOOTSEL): disk `CIRCUITPY` zmizí a objeví se disk `RPI-RP2` (čip RP2040: Pico, Pico W, Pico:ed) nebo `RP2350` (Pico 2, Pico 2 W, Cytron MOTION 2350 Pro). Program přestane běžet. Zpět: tlačítko RESET na desce, nebo nahrajte firmware příkazem `flash`.

## Vlastnosti

- potřebuje sériový port (zavřete předtím REPL a Serial Monitor)
- zastaví program na desce

## Příklady

```powershell
.\cpy bootloader
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
