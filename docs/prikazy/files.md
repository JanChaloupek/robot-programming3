<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `files` – Co se z projektu nahraje na desku a proč se co vynechá (bez desky)

[← Všechny příkazy](README.md) · skupina **Nastavení a nápověda**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy files` |
| MicroPython | `.\mpy files [pico|microbit]` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Ukáže přesný seznam souborů, které `upload` nahraje, kam na desce půjdou a proč se ostatní vynechají - podle pravidel v `.vscode/upload.toml`. Deska není potřeba.

### MicroPython

Pravidla se liší pro Pico a micro:bit (ten nemá složky). Bez parametru se použije připojená deska; jinou zvolíte parametrem `pico` nebo `microbit`.

## Příklady

```powershell
.\cpy files
.\mpy files
.\mpy files microbit    # pravidla pro micro:bit
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
