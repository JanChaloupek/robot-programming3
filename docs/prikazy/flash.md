<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `flash` – Nahraje do desky firmware (.uf2)

[← Všechny příkazy](README.md) · skupina **Firmware (mění desku)**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy flash <soubor.uf2>` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

> [!CAUTION]
> **Pozor: příkaz mění firmware desky.** Používejte ho jen, když víte, proč.

## Co dělá

Nahraje do desky nový firmware ze souboru `.uf2` (např. jinou verzi CircuitPythonu, nebo MicroPython). Když deska není v bootloaderu, nejdřív ho do něj přepne. Firmware pro všechny desky kurzu a mazací firmware jsou ve složce `firmware/` (přehled v `firmware/README.md`).

Soubor pro jiný čip, než má deska (RP2040 / RP2350), příkaz odmítne - bootloader by ho tiše ignoroval a deska by nic neudělala.

**Pozor:** jiný firmware může znamenat jiné knihovny a jiný jazyk desky - po nahrání MicroPythonu se deska ovládá příkazy `mpy`, ne `cpy`.

## Vlastnosti

- potřebuje sériový port (zavřete předtím REPL a Serial Monitor)
- zastaví program na desce

## Příklady

```powershell
.\cpy flash firmware\adafruit-circuitpython-elecfreaks_picoed-en_US-10.3.2.uf2    # CircuitPython pro Pico:ed
.\cpy flash firmware\RPI_PICO-20260824-v1.29.0.uf2                                # MicroPython pro Pico / Pico:ed
.\cpy flash firmware\flash_nuke.uf2                                               # smaže celou paměť desky RP2040
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
