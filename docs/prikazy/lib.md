<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `lib` – Knihovny z Adafruit Bundle (circup): install, update, list…

[← Všechny příkazy](README.md) · skupina **Soubory na desce**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy lib [příkaz circup]` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Spravuje knihovny CircuitPythonu na desce nástrojem `circup` (stáhne je z Adafruit Bundle ve verzi pro firmware desky). Bez parametru vypíše nainstalované knihovny (`freeze`).

Potřebuje internet a nástroj `circup` (nainstaluje `setup.bat`).

## Vlastnosti

- zapisuje na desku

## Příklady

```powershell
.\cpy lib install adafruit_motor    # nainstaluje knihovnu
.\cpy lib update                    # aktualizuje knihovny na desce
.\cpy lib list                      # co jde aktualizovat
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
