<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `identify` – Která deska je aktivní? zabliká LED a ukáže jméno

[← Všechny příkazy](README.md) · skupina **Výběr desky a diagnostika**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy identify` (zkratka `blink`) |
| MicroPython | `.\mpy identify` (zkratka `blink`) |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Ukáže, se kterou deskou nástroj pracuje: zastaví program, bliká LED a pak program spustí znovu. Na disk se nic nezapisuje.

### CircuitPython

Pico:ed navíc bliká celým displejem a projede na něm jméno desky (nebo port).

### MicroPython

Pico bliká LED. micro:bit LED nemá - ukáže srdíčko a jméno desky (nebo port).

## Vlastnosti

- potřebuje sériový port (zavřete předtím REPL a Serial Monitor)
- zastaví program na desce

## Příklady

```powershell
.\cpy identify
.\cpy blink       # totéž
.\mpy identify
.\mpy blink       # totéž
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
