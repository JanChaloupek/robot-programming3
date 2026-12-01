<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `list` – Stromový výpis souborů na desce

[← Všechny příkazy](README.md) · skupina **Soubory na desce**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy list` (zkratka `ls`) |
| MicroPython | `.\mpy list` (zkratka `ls`) |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Vypíše soubory a složky na desce jako strom, s velikostmi.

### MicroPython

U micro:bitu ukáže i odhad zaplnění úložiště (asi 20 kB).

## Vlastnosti

- potřebuje sériový port (zavřete předtím REPL a Serial Monitor) – jen MicroPython

## Příklady

```powershell
.\cpy list    # co je na desce
.\mpy list    # co je na desce
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
