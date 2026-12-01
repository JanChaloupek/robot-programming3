<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `test` – Unit testy z pc/tests na PC

[← Všechny příkazy](README.md) · skupina **Na PC bez desky**

- **CircuitPython:** unit testy z pc/tests na PC
- **MicroPython:** unit testy z pc/tests_mpy na PC

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy test [vzor]` |
| MicroPython | `.\mpy test [vzor]` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Spustí unit testy programu na PC s falešným hardwarem (čas v testu sám neběží, test ho posouvá). Vzor vybere jen některé soubory testů.

## Volby

| Volba | Co dělá |
|---|---|
| `--coverage` | navíc pokrytí kódu: kolik řádků programu a knihoven testy spustily |
| `--html` | pokrytí i jako stránka s obarveným kódem (`htmlcov/index.html`, otevře se v prohlížeči) |

## Příklady

```powershell
.\cpy test               # všechny testy
.\cpy test --coverage    # s pokrytím kódu
.\mpy test               # všechny testy
.\mpy test --coverage    # s pokrytím kódu
```

## V panelu VS Code

Tlačítko **Testy code.py** (Na PC bez desky), **Testy main.py** (Na PC bez desky). Ostatní varianty v nabídce **Další příkazy** nebo pravým tlačítkem myši.
