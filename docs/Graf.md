# Graf hodnot z desky: `cpy plot` a `mpy plot`

Program na desce vypisuje čísla přes `print()` a počítač je hned kreslí do grafu. Hodí se, když chcete **vidět**, co robot dělá: jak rychle se točí kolo, co měří senzor čáry, jak se mění vzdálenost od překážky.

Graf umí dva pohledy:

- **průběh v čase**: jak se hodnoty mění, třeba PWM a rychlost kola během jízdy;
- **závislost jedné hodnoty na druhé**: například rychlost kola podle PWM, bez času.

---

## 1. Nejkratší cesta k prvnímu grafu

**Na desce** (v `code.py`) vypisujte čísla oddělená čárkou. Prvním číslem je čas:

```python
import time

start = time.monotonic()
while True:
    t = time.monotonic() - start          # cas od startu v sekundach
    hodnota = 100 * (t % 2)               # tady bude vase mereni
    print(f"{t:.2f}, {hodnota:.1f}")
    time.sleep(0.05)                      # 20 radku za sekundu
```

**Na počítači** v terminálu VS Code (`Ctrl+~`) spusťte:

```powershell
.\cpy plot          # CircuitPython (Linux, macOS: ./cpy.sh plot)
.\mpy plot          # MicroPython   (Linux, macOS: ./mpy.sh plot)
```

Otevře se okno s grafem, které se průběžně kreslí. Graf ukončíte **zavřením okna**. Všechny přijaté hodnoty se zároveň ukládají do souboru ve složce `data/` (kapitola 9).

> ⚠️ Graf čte stejnou sériovou linku jako konzole (REPL) nebo `cpy monitor`. Když je některá z nich otevřená, graf hlásí `Port ... nelze otevrit`. Konzoli nejdřív zavřete (`Ctrl+]`).

---

## 2. Jak musí vypadat řádek s daty

Graf zpracovává výstup **po řádcích**. Každý `print()` je jeden řádek a jeden řádek je **jedno měření**.

| Řádek z `print()` | Co s ním graf udělá |
|---|---|
| `1.25, 200, 0.172` | 3 čísla: 1. číslo je osa X, 2. a 3. číslo jsou dvě křivky |
| `1.25; 200; 0.172` nebo `1.25 200 0.172` | totéž (oddělit jde i středníkem nebo mezerou) |
| `(1.25, 200, 0.172)` | totéž: výstup `print((t, pwm, v))` se závorkami nevadí |
| `42` | jedno číslo: osa X je **pořadí měření** (1., 2., 3., …), ne čas |
| `Rychlost: 0.172` | **přeskočí**, protože to není řádek jen z čísel |
| `code.py output:`, `Stiskni A` | přeskočí (běžné texty programu nevadí) |
| `#plot: cas [s], PWM, rychlost [m/s]` | **jména hodnot** pro legendu a osy (kapitola 3) |

**Pravidla:**

1. **Na řádku jsou jen čísla.** Popisky (`"Rychlost:"`) dejte do samostatného `print()` nebo do komentáře v kódu. Řádek s popiskem se nenakreslí.
2. **Desetinná tečka, ne čárka.** `print(1.5)` vypíše `1.5`, a to je správně. Nikdy si čísla neformátujte s desetinnou čárkou (`1,5`): graf by z toho udělal dvě čísla 1 a 5.
3. **Vždy stejné pořadí čísel.** Graf pozná hodnoty jen podle pořadí na řádku. Bez jmen uvidíte v legendě `2. cislo`, `3. cislo`. Hodnoty proto pojmenujte řádkem `#plot:` (kapitola 3), nebo si do programu aspoň napište komentář, co je co:
   ```python
   # radek pro graf: cas [s], PWM [0-255], rychlost [m/s]
   print(f"{t:.2f}, {pwm}, {rychlost:.3f}")
   ```
4. **Desetinných míst tolik, aby hodnota měla aspoň 3 platné číslice.** V kurzu používáme **jednotky SI** (metry, sekundy, m/s), takže řada hodnot je malá. Kolik desetinných míst je potřeba, záleží na velikosti hodnoty:

   | Hodnota | Příklad | Formát | Vypíše |
   |---|---|---|---|
   | stovky (PWM 0 až 255) | `pwm = 200` | `{pwm}` nebo `{pwm:.0f}` | `200` |
   | jednotky (napětí, čas) | `u = 4.856` V | `{u:.2f}` | `4.86` |
   | desetiny a setiny (rychlost v m/s, vzdálenost v m) | `v = 0.17236` m/s | `{v:.3f}` | `0.172` |

   > ⚠️ S `{v:.1f}` by se rychlost 0,172 m/s vypsala jako `0.2` a 0,138 m/s také jako `0.1`. Z grafu by zbyly schody a skoro celá informace by se ztratila.

   Víc desetinných míst, než měření opravdu má, nepomůže: řádek je jen delší a vypisuje se déle.
5. **Nanejvýš 4 až 5 hodnot na řádku.** Pevný limit sice není (na řádek se vejdou stovky čísel), ale:
   - graf má **10 barev**, pak se opakují, takže od 11. křivky nepoznáte, která je která;
   - hodnoty s **různým rozsahem** (PWM 0 až 255 a rychlost 0 až 0,23 m/s) se na jedné ose Y nedají číst. Řešení je v kapitole 5 (`--y2`, `--split`);
   - delší řádek se déle vypisuje a graf překresluje víc čar.

   Když potřebujete posílat víc hodnot, posílejte všechny a v grafu si vyberte, které ukázat: `.\cpy plot --y=3,4` (kapitola 6). Program na desce se nemění.

---

## 3. Jména hodnot: `#plot:`

Aby legenda neukazovala `2. cislo`, `3. cislo`, pošlete grafu jména hodnot. Je to jeden řádek, který začíná `#plot:`, a jména v něm oddělíte čárkou ve stejném pořadí jako čísla:

```python
print("#plot: cas [s], PWM, rychlost [m/s]")
print(f"{t:.2f}, {pwm}, {rychlost:.3f}")     # cisla ve stejnem poradi jako jmena
```

- **Nepovinné:** bez řádku `#plot:` graf funguje stejně, jen ukazuje `2. cislo`.
- **Kdykoliv:** řádek může přijít na začátku i uprostřed měření. Legenda a popisky os se hned přepíšou.
- **Znovu:** další `#plot:` jména přepíše, třeba když program přepne na jiná data.
- **Jednotky** pište do jména: `rychlost [m/s]`.
- **Prázdné jméno** (`#plot: cas, , rychlost`) nechá u 2. čísla výchozí popisek.
- Jméno 1. čísla je popisek **osy X** (u `--x=2` jméno 2. čísla). Jména křivek se objeví i u **os Y**.

> 💡 **Vypisujte `#plot:` na začátku každého měření, ne jen jednou po startu programu.** Graf ukazuje jen to, co přijde **po** jeho otevření. Když ho otevřete až po startu programu, jednorázová hlavička z úplného začátku už je pryč.

---

## 4. Průběh v čase

Příkaz `.\cpy plot` bez voleb:

- **osa X** = 1. číslo na řádku (čas);
- **křivky** = všechna další čísla (2. číslo modře, 3. oranžově, …), spojená čarou;
- graf ukazuje **posledních 500 měření**, při 20 řádcích za sekundu tedy asi 25 s. Starší body z grafu postupně mizí.

### Jak správně posílat čas

- **Čas měřte od startu programu nebo měření**, ne absolutně: `t = time.monotonic() - start`. Na ose X pak budou malá čísla (0, 1, 2, … s).
- **Čas jen přibývá.** Kdyby se vrátil na 0 (nové měření s novým `start`), čára v grafu skočí zpátky doleva a nakreslí se přes staré body. Pro opakovaná měření si proto `start` uložte **jednou** na začátku programu.
- **Tempo 10 až 20 řádků za sekundu** stačí pro plynulý graf. Rychlejší vypisování zdržuje program na desce (výpis po USB trvá) a graf stejně nic navíc neukáže.

### V robotovi: neblokující vypisování

V superloopu robota nesmí být `time.sleep()` (vysvětlení: [superloop.md](https://github.com/JanChaloupek/pomucky/blob/main/superloop.md)). Řádek pro graf proto vypisujte jen jednou za čas, třeba každých 50 ms:

**CircuitPython**
```python
import time

start = time.monotonic()
dalsi_vypis = start
while True:
    robot.update()                         # prace robota - bez cekani
    ted = time.monotonic()
    if ted >= dalsi_vypis:                 # jednou za 50 ms radek pro graf
        dalsi_vypis += 0.05
        print(f"{ted - start:.2f}, {robot.pwm}, {robot.rychlost:.3f}")
```

**MicroPython**
```python
import time

start = time.ticks_ms()
dalsi_vypis = start
while True:
    robot.update()
    ted = time.ticks_ms()
    if time.ticks_diff(ted, dalsi_vypis) >= 0:
        dalsi_vypis = time.ticks_add(dalsi_vypis, 50)
        t = time.ticks_diff(ted, start) / 1000          # sekundy
        print("{:.2f}, {}, {:.3f}".format(t, robot.pwm, robot.rychlost))
```

(`robot.pwm` a `robot.rychlost` nahraďte tím, co chcete sledovat.)

---

## 5. Hodnoty s různým rozsahem: druhá osa Y a panely

PWM má rozsah 0 až 255, rychlost v m/s jen 0 až 0,23. Na jedné společné ose Y je rychlost **plochá čára u nuly**:

![PWM a rychlost na jedné ose: rychlost splývá s nulou](img/graf_jedna_osa.png)

Program na desce neměňte: rychlost má zůstat v m/s. Stačí grafu říct, jak hodnoty rozdělit.

### Druhá osa Y vpravo: `--y2`

```powershell
.\cpy plot --y2=3       # 3. cislo (rychlost) na prave ose Y s vlastnim meritkem
```

![PWM na levé ose, rychlost na pravé ose](img/graf_y2.png)

- Levá osa má měřítko pro PWM (0 až 200), pravá pro rychlost (0 až 0,175 m/s).
- Křivky na pravé ose jsou **čárkované** a v legendě mají `(prava osa)`, aby se osy nepletly.
- Na pravou osu může i víc čísel: `--y2=3,4`.
- Hodí se pro **dvě veličiny** v různých jednotkách.

### Každá hodnota ve vlastním panelu: `--split`

```powershell
.\cpy plot --split      # kazde cislo ve vlastnim grafu pod sebou, spolecny cas
```

![PWM a rychlost každá ve svém panelu](img/graf_split.png)

- Každý panel má vlastní měřítko a jméno hodnoty na ose Y.
- Osa X (čas) je společná, takže okamžiky jsou pod sebou.
- Hodí se pro **tři a více veličin** s různými jednotkami (PWM, rychlost v m/s, vzdálenost v m, napětí ve V), kde by nestačily ani dvě osy.
- S `--y2` dohromady nejde: v panelech už každá hodnota vlastní měřítko má.

---

## 6. Závislost jedné hodnoty na druhé (X/Y)

Někdy nás nezajímá čas, ale **vztah dvou veličin**: jak rychle se točí kolo při daném PWM, jak závisí hodnota senzoru na vzdálenosti od čáry, …

Program na desce **nemusíte měnit**. Stačí grafu říct, které číslo z řádku má být na ose X a které kreslit:

```powershell
.\cpy plot --x=2 --y=3
```

| Volba | Význam |
|---|---|
| `--x=N` | osa X = **N. číslo** na řádku (počítá se od 1) |
| `--y=M` | kreslit jen **M. číslo** (víc čísel: `--y=3,4`); bez `--y` se kreslí všechna ostatní, i čas |
| `--y2=M` | **M. číslo** na pravé ose Y s vlastním měřítkem (kapitola 5) |
| `--split` | každé číslo ve vlastním panelu (kapitola 5) |

Pro řádek `cas, PWM, rychlost` tedy:

| Příkaz | Osa X | Kreslí se |
|---|---|---|
| `.\cpy plot` | čas | PWM a rychlost na jedné ose |
| `.\cpy plot --y2=3` | čas | PWM vlevo, rychlost vpravo |
| `.\cpy plot --split` | čas | PWM a rychlost každá ve svém panelu |
| `.\cpy plot --y=3` | čas | jen rychlost |
| `.\cpy plot --x=2 --y=3` | PWM | rychlost podle PWM |

S volbou `--x` se body kreslí jako **tečky bez spojovací čáry**, protože jejich pořadí tu nic neznamená. Graf si pamatuje **posledních 2000 bodů**, takže tečky z několika měření se překrývají a vytvoří křivku. Na ose Y je jen jedna veličina, takže měřítko sedí samo.

> 💡 Bez `--y` by se s `--x=2` kreslil jako tečky i čas (1. číslo). Ten pořád roste, roztáhl by graf a skutečná závislost by se ztratila. Proto u závislosti vždy uvádějte `--y`.

### Příklad: rychlost kola podle PWM

**a) Během jízdy (průběh)**: PWM se plynule mění, rozjezd, skok, dojezd:

![Rychlost podle PWM během rozjezdu a dojezdu: smyčka](img/graf_xy_prubeh.png)

Tečky netvoří jednu čáru, ale **smyčku**. Při rozjezdu je rychlost menší, než by odpovídalo PWM, protože kolo ještě nestihlo zrychlit (setrvačnost). Při dojezdu je naopak větší. Svislé řady teček při PWM 100 a 200 vznikly tam, kde PWM chvíli stálo a rychlost se teprve ustalovala. Tomu se říká **dynamické chování** motoru.

**b) Statická charakteristika**: PWM po schodech a na každém schodu se počká, až se rychlost ustálí. Teprve pak se vypíše **jeden** řádek:

![Ustálená rychlost podle PWM: statická charakteristika](img/graf_xy_charakteristika.png)

Teď je vidět jedna čistá křivka: do PWM 40 kolo stojí (**mrtvé pásmo**, motor ještě nepřekoná tření), pak rychlost roste téměř přímo úměrně až k 0,22 m/s. Z takového grafu se dá vyčíst třeba to, jaké nejmenší PWM má smysl motoru posílat.

Jak taková měření napsat, ukazuje příklad [`docs/priklady/graf_motor.py`](priklady/graf_motor.py): funkce `mereni()` (průběh) a `charakteristika()` (schody). Vyzkoušíte ho podle kapitoly 8.

---

## 7. Spouštění měření tlačítkem

Graf ukazuje jen data, která přijdou **po** jeho otevření. Když program začne měřit hned po startu, zmeškáte začátek, než okno grafu otevřete. Proto je lepší spouštět měření **tlačítkem**:

1. Nahrajte program: `.\cpy upload`.
2. Otevřete graf: `.\cpy plot`. Deska se tím **nerestartuje**, program na ní běží dál a čeká.
3. Na desce stiskněte tlačítko a měření začne.

CircuitPython na Pico:ed:

```python
import time
import picoed

print("Stiskni A = start mereni")          # text graf preskoci
while not picoed.button_a.was_pressed():
    time.sleep(0.02)
print("#plot: cas [s], PWM, rychlost [m/s]")    # jmena hodnot na zacatku mereni
# ... tady zacina mereni a radky s cisly
```

---

## 8. Vyzkoušejte si to: simulovaný motor kola

Příklad [`docs/priklady/graf_motor.py`](priklady/graf_motor.py) (CircuitPython, Pico:ed) simuluje motor kola. Deska nic neovládá, motor jen počítá, takže stačí samotná deska Pico:ed bez robota. Posílá řádky `cas, PWM, rychlost` (rychlost v m/s, 3 desetinná místa) a na začátku každého měření i jména `#plot:`.

| Krok | Co udělat |
|---|---|
| 0 | zkopírujte obsah `docs/priklady/graf_motor.py` do `code.py` (svůj `code.py` si předtím uložte jinam) |
| 1 | `.\cpy upload` nahraje `code.py` na desku |
| 2 | `.\cpy plot --y2=3` (průběh v čase, rychlost na pravé ose), `.\cpy plot --split` (panely) nebo `.\cpy plot --x=2 --y=3` (rychlost podle PWM) |
| 3 | na desce **A** = průběh 20 s (rozjezd, držení, skok, dojezd), **B** = charakteristika (PWM 0 až 250 po schodech, asi 31 s) |
| 4 | během měření ho kterékoli tlačítko ukončí; po konci zase A nebo B a další měření se přidá do grafu |

Displej ukazuje `?` (čeká), `>` (průběh) nebo `C` (charakteristika) a LED svítí během měření.

**Zkuste:**
- Spusťte průběh (A) s obyčejným `.\cpy plot`. Kde je rychlost? Pak graf zavřete, otevřete ho s `--y2=3` a spusťte průběh znovu.
- Spusťte průběh s `--x=2 --y=3`. Najdete smyčku?
- Spusťte charakteristiku (B) s `--x=2 --y=3`. Při jakém PWM se kolo rozjede?
- V `code.py` změňte formát rychlosti z `:.3f` na `:.1f` a podívejte se, co zbude z křivky.
- V `code.py` změňte `MRTVE_PASMO` nebo `SETRVACNOST_S` a podívejte se, jak se grafy změní.
- Změňte jména v `HLAVICKA` a spusťte další měření. Legenda se přepíše, aniž byste graf zavírali.

Testy příkladu na PC (bez desky) jsou v [`docs/priklady/test_graf_motor.py`](priklady/test_graf_motor.py). Když ho zkopírujete do `pc/tests/`, spustí je `.\cpy test` a s `--coverage` ukáže, které řádky příkladu testy prošly.

**Bez desky:** v `docs/priklady/` jsou i dvě skutečná měření tohoto příkladu z desky Pico:ed, uložená grafem (kapitola 9): [`graf_motor_rozjezd.csv`](priklady/graf_motor_rozjezd.csv) (průběh A, 416 řádků) a [`graf_motor_charakteristika.csv`](priklady/graf_motor_charakteristika.csv) (charakteristika B, 26 řádků). Graf je nakreslí i bez desky:

```powershell
.\cpy plot --file=docs/priklady/graf_motor_rozjezd.csv --y2=3
.\cpy plot --file=docs/priklady/graf_motor_rozjezd.csv --x=2 --y=3
.\cpy plot --file=docs/priklady/graf_motor_charakteristika.csv --x=2 --y=3
```

---

## 9. Uložení hodnot: soubor CSV a Excel

Graf **každé přijaté měření ukládá** do souboru ve složce `data/` v projektu, např. `data/graf_2026-11-30_12-34-56.csv`. Nemusíte nic zapínat a měření se neztratí, ani když deska vypadne nebo okno spadne (zapisuje se průběžně). Po zavření okna se vypíše, kam a kolik řádků se uložilo:

```text
Ulozeno: data/graf_2026-11-30_12-34-56.csv (402 radku). Pro cesky Excel: .\cpy excel data/graf_2026-11-30_12-34-56.csv
```

Soubor je tabulka **CSV**: první řádek jsou jména z `#plot:` (chybějící jméno je `2. cislo` apod.), další řádky čísla tak, jak je deska poslala, s čárkou mezi hodnotami a desetinnou tečkou:

```text
cas [s],PWM,rychlost [m/s]
0.05,0,0.000
0.10,10,0.002
```

- Ukládají se **všechna čísla** z řádku, i ta, která graf s `--x` nebo `--y` nekreslí.
- Když deska během měření pošle **jiná jména** `#plot:`, další řádky jdou do nového souboru (`…_2.csv`). V jedné tabulce tak nejsou sloupce s různým významem.
- Složka `data/` se na desku nenahrává.

| Příkaz | Co udělá |
|---|---|
| `.\cpy plot --save=rozjezd` | uloží do `data/rozjezd.csv` (když už existuje, do `rozjezd_2.csv`) |
| `.\cpy plot --no-save` | nic neukládá |
| `.\cpy plot --file=data/rozjezd.csv` | nakreslí **uložené** měření, deska není potřeba; funguje s `--x`, `--y`, `--y2`, `--split` |
| `.\cpy plot --file=last` | nakreslí nejnovější soubor v `data/` (měření grafu `.csv` nebo záznam monitoru `.txt`) |
| `.\cpy plot --file=data/monitor_….txt` | nakreslí čísla ze **záznamu monitoru** (viz níže) |
| `.\cpy excel` | nejnovější měření pro český Excel (`…_excel.csv`) |
| `.\cpy excel data/rozjezd.csv` | totéž pro vybraný soubor |
| `.\cpy excel docs/priklady/graf_motor_rozjezd.csv` | ukázka z kapitoly 8 pro Excel (vznikne vedle ní) |

**Kde se soubor hledá** (`--file=…` i `excel …`): jméno se zkouší postupně

1. v **aktuální složce** terminálu (ve VS Code je to kořen projektu),
2. v **kořeni projektu**,
3. ve složce **`data/`**.

Použije se první nalezený soubor. Přípona `.csv` (u `plot --file` i `.txt`) se může vynechat a celá cesta (`C:\...\mereni.csv`) se bere přímo. Proto stačí `--file=rozjezd` pro `data/rozjezd.csv`, kdežto ukázky se zadávají i se složkou (`--file=docs/priklady/...`). S `--file=last` se bere nejnovější soubor `.csv` nebo `.txt` ve složce `data/`, `excel` bez jména bere nejnovější `.csv`; ukázky v `docs/` nikdy.

**Záznam monitoru (`.txt`):** `.\cpy monitor` (i `.\mpy monitor`) ukládá všechno, co deska vypíše, do `data/monitor_<datum>_<čas>.txt` (`--save=jmeno`, `--no-save` stejně jako u grafu). Monitor nekreslí okno, takže se hodí na delší jízdu nebo když program vypisuje text i čísla dohromady. Graf si pak nakreslíte ze záznamu:

```powershell
.\cpy monitor                                   # jizda; konec Ctrl+C
.\cpy plot --file=last --y2=3                   # graf z prave ulozeneho zaznamu
```

Záznam se čte **stejně jako živá data**: text (`Konec mereni`, chybové hlášky) se přeskočí, `#plot:` nastaví jména, fungují všechny volby grafu. Když se během záznamu jména `#plot:` změní, platí pro celý graf ta poslední. Pro Excel ze záznamu tabulku nevyrobíte (`excel` převádí jen `.csv`); když chcete tabulku, měřte grafem.

**Excel:** česky nastavený Excel čeká středník a desetinnou čárku, takže původní soubor dvojklikem otevře špatně (čísla v jednom sloupci). `.\cpy excel` vedle něj vytvoří `…_excel.csv` se středníkem a desetinnou čárkou, který se dvojklikem otevře správně. Původní soubor zůstává; čte ho `plot --file`, Python i tabulkové programy s anglickým formátem čísel.

V Pythonu na počítači soubor načtete třeba takto:

```python
import csv

with open("data/rozjezd.csv", newline="", encoding="utf-8") as f:
    radky = list(csv.reader(f))
jmena, data = radky[0], [[float(c) for c in r] for r in radky[1:]]
```

Obrázek grafu uložíte ikonou diskety v okně grafu (PNG).

---

## 10. Když něco nefunguje

| Problém | Příčina a řešení |
|---|---|
| `Port COMx nelze otevrit` | Port drží jiný program: konzole (REPL), `cpy monitor`, jiné okno grafu nebo Serial Monitor. Zavřete je. |
| Okno grafu je prázdné | Program nic nevypisuje, nebo jen text. Ověřte v konzoli (`.\cpy monitor`), že řádky obsahují **jen čísla**. |
| Křivka je plochá čára u nuly | Hodnota má mnohem menší rozsah než ostatní (m/s vedle PWM). Dejte ji na pravou osu (`--y2=3`) nebo použijte panely (`--split`). |
| Křivka jde po schodech | Málo desetinných míst (`0.2` místo `0.172`). U malých hodnot vypisujte `:.3f`. |
| Na ose X jsou místo času čísla 1, 2, 3, … (popisek `poradi mereni`) | Na řádku je jen jedno číslo, graf proto bere pořadí měření. Přidejte čas jako 1. číslo. |
| Čára skáče po ose X tam a zpět | Program posílá jednou jedno číslo (`42`) a jindy víc čísel (`1.25, 200, 0.172`). Osa X pak střídá pořadí měření a čas. Posílejte vždy stejný počet čísel; když chcete jen jednu hodnotu, pošlete i čas: `print(f"{t:.2f}, {hodnota}")`. |
| Čára skáče zpátky doleva | Čas se vrátil na 0 (nový `start` při každém měření). Uložte `start` jednou na začátku programu. |
| Z jednoho čísla jsou dvě křivky | Desetinná čárka (`1,5`). Vypisujte desetinnou tečku (`1.5`). |
| Graf se zasekává, robot reaguje pomalu | Vypisujete moc často. Stačí 10 až 20 řádků za sekundu. |
| S `--x=2` je graf divně roztažený | Kreslí se i čas. Přidejte `--y` s číslem, které chcete vidět (`--x=2 --y=3`). |
| `Volba --x potrebuje ...` (`--y`, `--y2`) | Pište se rovnítkem a celým číslem od 1: `--x=2`, `--y=3`, `--y=3,4`, `--y2=3`. |
| `Volby --y2 a --split nejdou spolu` | Vyberte jedno: dvě osy (`--y2`), nebo panely (`--split`). |
| V legendě je `2. cislo` místo jména | Řádek `#plot:` přišel dřív, než se graf otevřel, nebo nezačíná přesně `#plot:`. Vypisujte ho na začátku každého měření. |
| Jména patří ke špatným křivkám | Pořadí jmen v `#plot:` neodpovídá pořadí čísel v datech. |
| Excel ukáže všechna čísla v jednom sloupci | Otevřeli jste původní soubor. Použijte `.\cpy excel` a otevřete `…_excel.csv`. |
| `... je soubor pro Excel` u `plot --file` | Graf kreslí původní soubor (bez `_excel`). |

---

## Tahák

```text
print("#plot: cas [s], PWM, v [m/s]")  jmena hodnot (nepovinne; na zacatku kazdeho mereni)
print(f"{t:.2f}, {pwm}, {v:.3f}")      jeden radek = jedno mereni, jen cisla, desetinna tecka,
                                       aspon 3 platne cislice, nejvys 4 az 5 hodnot na radku

.\cpy plot                             osa X = 1. cislo (cas), cary, jedna osa Y
.\cpy plot --y2=3                      3. cislo na prave ose Y (jiny rozsah, jine jednotky)
.\cpy plot --split                     kazde cislo ve vlastnim panelu
.\cpy plot --y=3                       jen 3. cislo
.\cpy plot --x=2 --y=3                 3. cislo podle 2. cisla, tecky
.\mpy plot ...                         totez pro MicroPython
zavreni grafu: zavrit okno

ukladani: vzdy do data/graf_<datum>_<cas>.csv
.\cpy plot --save=rozjezd               do data/rozjezd.csv      --no-save   neukladat
.\cpy plot --file=last                  nakreslit posledni ulozene mereni (bez desky)
.\cpy excel                             posledni mereni pro cesky Excel (..._excel.csv)
.\cpy monitor                           vystup bez grafu, uklada data/monitor_<datum>_<cas>.txt
                                        (konec Ctrl+C); graf z nej: .\cpy plot --file=last
```
