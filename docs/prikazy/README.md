<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# Příkazy `cpy` a `mpy`

Návod ke každému příkazu nástroje `.vscode/deska.py`. V terminálu totéž vypíše `.\cpy help <příkaz>` / `.\mpy help <příkaz>`, v panelu VS Code ⓘ u příkazu nebo pravé tlačítko myši → **Nápověda**.

Sloupce: **C** = CircuitPython (`cpy`), **M** = MicroPython (`mpy`).

## Program na desce

| Příkaz | C | M | Co dělá |
|---|---|---|---|
| [`reset`](reset.md) | ✓ | ✓ | C: znovu spustí code.py · M: spustí main.py (restart desky) |
| [`runmain`](runmain.md) | ✓ | ✓ | C: spustí code.py (nebo jiný soubor) z RAM bez zápisu na desku · M: spustí main.py (nebo jiný soubor) z RAM bez zápisu na desku |
| [`stop`](stop.md) | ✓ |  | zastaví program (Ctrl+C), deska zůstane v REPL |
| [`repl`](repl.md) | ✓ | ✓ | interaktivní konzole Pythonu na desce (konec: Ctrl+]) |

## Soubory na desce

| Příkaz | C | M | Co dělá |
|---|---|---|---|
| [`upload`](upload.md) | ✓ | ✓ | nahraje projekt na desku (jen změněné soubory) |
| [`main`](main.md) | ✓ | ✓ | C: nahraje jen code.py · M: nahraje jen main.py |
| [`save`](save.md) | ✓ |  | zkopíruje jeden soubor na desku (volá ho Run on Save po Ctrl+S) |
| [`list`](list.md) | ✓ | ✓ | stromový výpis souborů na desce |
| [`open`](open.md) | ✓ |  | otevře disk CIRCUITPY ve správci souborů |
| [`lib`](lib.md) | ✓ |  | knihovny z Adafruit Bundle (circup): install, update, list… |
| [`wipe`](wipe.md) | ✓ | ✓ | ⚠ smaže všechny soubory na desce (zeptá se) |
| [`setup`](setup.md) | ✓ | ✓ | ⚠ kompletní příprava desky: wipe + upload + list (zeptá se) |

## Výstup, graf a měření

| Příkaz | C | M | Co dělá |
|---|---|---|---|
| [`monitor`](monitor.md) | ✓ | ✓ | sleduje výstup print() a ukládá ho do data/ (konec: Ctrl+C) |
| [`plot`](plot.md) | ✓ | ✓ | živý graf čísel, která program vypisuje (ukládá do data/*.csv) |
| [`excel`](excel.md) | ✓ | ✓ | uložené měření pro český Excel (středník, desetinná čárka) |

## Výběr desky a diagnostika

| Příkaz | C | M | Co dělá |
|---|---|---|---|
| [`devices`](devices.md) | ✓ | ✓ | jaké desky jsou připojené (CircuitPython i MicroPython) |
| [`select`](select.md) | ✓ | ✓ | vybere aktivní desku, když je jich připojeno víc |
| [`name`](name.md) | ✓ | ✓ | pojmenuje aktivní desku (např. Robot1) |
| [`identify`](identify.md) | ✓ | ✓ | která deska je aktivní? zabliká LED a ukáže jméno |
| [`check`](check.md) | ✓ | ✓ | diagnostika desky |

## Nastavení a nápověda

| Příkaz | C | M | Co dělá |
|---|---|---|---|
| [`files`](files.md) | ✓ | ✓ | co se z projektu nahraje na desku a proč se co vynechá (bez desky) |
| [`minify`](minify.md) | ✓ | ✓ | zmenšení .py souborů při nahrávání (šetří místo) |
| [`help`](help.md) | ✓ | ✓ | přehled příkazů; s příkazem podrobná nápověda |

## Na PC bez desky

| Příkaz | C | M | Co dělá |
|---|---|---|---|
| [`sim`](sim.md) | ✓ | ✓ | C: simulace code.py na PC (falešný hardware) · M: simulace main.py na PC (falešný hardware) |
| [`test`](test.md) | ✓ | ✓ | C: unit testy z pc/tests na PC · M: unit testy z pc/tests_mpy na PC |

## Firmware (mění desku)

| Příkaz | C | M | Co dělá |
|---|---|---|---|
| [`bootloader`](bootloader.md) | ✓ |  | ⚠ přepne desku do režimu BOOTSEL (disk RPI-RP2 / RP2350) |
| [`flash`](flash.md) | ✓ |  | ⚠ nahraje do desky firmware (.uf2) |

## Volby pro více příkazů

| Volba | CircuitPython | MicroPython |
|---|---|---|
| `--port COMx` | sériový port desky (jinak automaticky; proměnná CIRCUITPY_PORT) | port desky (jinak automaticky; proměnná MICROPYTHON_PORT) |
| `--drive F:` | disk desky (jinak automaticky; proměnná CIRCUITPY_PATH) | – |
| `-y, --yes` | bez potvrzovací otázky (wipe, setup, flash) | bez potvrzovací otázky (wipe, setup) |
| `--help` | podrobná nápověda k příkazu | podrobná nápověda k příkazu |

Práce se soubory (save, upload, main, list, wipe, setup) sériový port NEPOUŽÍVÁ - soubory se zapisují přímo na disk a nový kód spustí autoreload. Port potřebují jen příkazy, které s deskou mluví (repl, runmain, monitor, plot, stop, reset, check, identify, wipe --format, bootloader) - před nimi Serial Monitor odpojte.

Všechny příkazy, které pracují s deskou, potřebují sériový port - před nimi zavřete REPL nebo Serial Monitor v jiném okně.
