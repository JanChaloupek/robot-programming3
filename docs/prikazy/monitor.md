<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `monitor` – Sleduje výstup print() a ukládá ho do data/ (konec: Ctrl+C)

[← Všechny příkazy](README.md) · skupina **Výstup, graf a měření**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy monitor [--restart]` |
| MicroPython | `.\mpy monitor [--restart]` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Jen čte, co program na desce vypisuje (`print`), a nic do desky neposílá - program běží dál. Všechno se zároveň ukládá do `data/monitor_<datum>_<čas>.txt`; graf ze záznamu nakreslí `plot --file=last`.

Hodí se i pro jízdu bez kabelu: program počká, až se připojíte monitorem, a pak vypíše uložené logy - v tom případě **nepoužívejte** `--restart`.

## Vlastnosti

- potřebuje sériový port (zavřete předtím REPL a Serial Monitor)

## Volby

| Volba | Co dělá |
|---|---|
| `--restart` | program nejdřív spustí znovu od začátku |
| `--save=jmeno` | uložit pod tímto jménem do složky `data/` |
| `--no-save` | nic neukládat |

## Příklady

```powershell
.\cpy monitor                  # sleduje výstup
.\cpy monitor --restart        # spustí program znovu a sleduje ho
.\cpy monitor --save=jizda1    # uloží do data/jizda1.txt
.\mpy monitor                  # sleduje výstup
.\mpy monitor --restart        # spustí program znovu a sleduje ho
.\mpy monitor --save=jizda1    # uloží do data/jizda1.txt
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
