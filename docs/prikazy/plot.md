<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->

# `plot` – Živý graf čísel, která program vypisuje (ukládá do data/*.csv)

[← Všechny příkazy](README.md) · skupina **Výstup, graf a měření**

| Platforma | Zápis (Windows PowerShell) |
|---|---|
| CircuitPython | `.\cpy plot [volby]` |
| MicroPython | `.\mpy plot [volby]` |

Na Linuxu a macOS místo `.\cpy` / `.\mpy` pište `./cpy.sh` / `./mpy.sh`.

## Co dělá

Kreslí v okně graf hodnot, které program vypisuje přes `print()`: každý řádek čísel (`print(cas, pwm, rychlost)`) je jeden bod, první číslo je osa X. Jména hodnot do legendy pošlete řádkem `print("#plot: čas, PWM, rychlost")`. Ostatní text se přeskočí.

Přijaté hodnoty se ukládají do `data/graf_<datum>_<čas>.csv` (čárka, desetinná tečka). Pro český Excel je převede příkaz `excel`. Podrobně v `docs/Graf.md`.

## Vlastnosti

- potřebuje sériový port (zavřete předtím REPL a Serial Monitor)

## Volby

| Volba | Co dělá |
|---|---|
| `--x=N` | osa X = N. číslo na řádku (závislost jedné hodnoty na druhé, kreslí se tečky) |
| `--y=M[,K]` | kreslit jen tato čísla |
| `--y2=M[,K]` | tato čísla na pravé ose Y s vlastním měřítkem |
| `--split` | každé číslo ve vlastním grafu pod sebou |
| `--save=jmeno` | uložit pod tímto jménem do složky `data/` |
| `--no-save` | nic neukládat |
| `--file=soubor` | nakreslit uložené měření `.csv` nebo záznam monitoru `.txt` bez desky; `last` = nejnovější soubor v `data/` |
| `--seconds=N` | graf po N sekundách sám skončí |

## Příklady

```powershell
.\cpy plot                # živý graf
.\cpy plot --y2=3         # 3. číslo na pravé ose
.\cpy plot --x=2 --y=3    # 3. číslo podle 2. (např. rychlost podle PWM)
.\cpy plot --file=last    # poslední uložené měření
.\mpy plot                # živý graf
.\mpy plot --y2=3         # 3. číslo na pravé ose
.\mpy plot --x=2 --y=3    # 3. číslo podle 2. (např. rychlost podle PWM)
.\mpy plot --file=last    # poslední uložené měření
```

## V panelu VS Code

V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou a volbami.
