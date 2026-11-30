# JoyCar s Pico:ed – Vzorový výukový projekt řízení robota

Vzorový referenční projekt pro studenty kurzu **Základy stavby a programování robotů**.  
Běží na desce **Pico:ed v2** (Raspberry Pi RP2040) v prostředí **CircuitPython** na podvozku **Elecfreaks JoyCar**.

Projekt je navržen s důrazem na čistou modulární architekturu, objektové návrhové vzory, neblokující řízení (Superloop), deterministickou testovatelnost na PC a rozsáhlou výukovou dokumentaci (docstringy).

---

## 1. Architektura systému

Projekt využívá vrstvenou architekturu, kde je aplikační logika (stavový automat mise) oddělena od fyzického hardwaru prostřednictvím návrhového vzoru **Fasáda (Facade)**.

```mermaid
flowchart TD
    subgraph APL["Aplikační vrstva (code.py)"]
        LOOP["Superloop (while True)"]
        SM["CrossRoadsSM (Navigační automat)"]
        CPU["CPU (Plánovač a dispečer FSM)"]
    end

    subgraph FASADA["Fasáda robota (joycar/robot.py)"]
        ROBOT["JoyCarRobot"]
    end

    subgraph SUBSYSTEMS["Subsystémy robota"]
        SENS["Sensors (Sledování čáry a překážky)"]
        WHEELS["Wheels & Wheel (Řízení podvozku a motorů)"]
        LIGHTS["LightsControl & Indicator (NeoPixel 8x LED)"]
        HORN["HornController (Neblokující bzučák)"]
        DISP["Display (LED matice 17x7 IS31FL3731)"]
    end

    subgraph HW_DRIVERS["Ovladače periferií a I2C"]
        I2C["I2C Context Manager Wrapper"]
        PCA["PCA9633 (PWM řadič motorů)"]
        PCF["PCF8574 (I2C expandér senzorů)"]
        PWM["pwmio.PWMOut (Bzučák)"]
        NP["neopixel.NeoPixel (Světla)"]
    end

    LOOP --> CPU
    LOOP --> ROBOT
    CPU --> SM
    SM --> ROBOT
    ROBOT --> SENS
    ROBOT --> WHEELS
    ROBOT --> LIGHTS
    ROBOT --> HORN
    ROBOT --> DISP
    SENS --> PCF
    WHEELS --> PCA
    LIGHTS --> NP
    HORN --> PWM
    PCF --> I2C
    PCA --> I2C
```

---

## 2. Klíčové principy a návrhové vzory pro studenty

### A. Vzor Superloop & zákaz blokujícího `sleep()`
V autonomní robotice **nesmíme používat blokující čekání** typu `time.sleep()`.
Při jízdě rychlostí 0.3 m/s by i krátké zpoždění 300 ms znamenalo, že robot ujede téměř 0.10 m naslepo bez možnosti reagovat na křižovatku nebo překážku.

Celý projekt funguje jako **orchestr**:
- Hlavní smyčka v [code.py](code.py) neustále tiká:
  ```python
  while not button_a.was_pressed():
      CPU.tick()      # Krok logiky stavového automatu
      robot.update()  # Krok hardwaru (senzory, motory, světla, zvuk, displej)
      if log_period.ready():
          log.flush(5)
  ```
- Žádný subsystém neblokuje procesor; časování se řídí neblokujícími časovači `Timer` a `Period`.
- 📖 *Podrobné vysvětlení:* [superloop.md](https://github.com/JanChaloupek/pomucky/blob/main/superloop.md) a [sleep.md](https://github.com/JanChaloupek/pomucky/blob/main/sleep.md).

### B. Přesné časování přes `adafruit_ticks`
Místo funkce `time.monotonic()` (která v CircuitPythonu používá 32bitová plovoucí čísla float32 a po několika hodinách ztrácí přesnost na milisekundy) využíváme celočíselné funkce `ticks_ms()` a `ticks_diff()` z knihovny `adafruit_ticks`.
- 📖 *Podrobné vysvětlení:* [compare_tick_function.md](https://github.com/JanChaloupek/pomucky/blob/main/compare_tick_function.md).

### C. Návrhový vzor Fasáda (`JoyCarRobot`)
Třída `JoyCarRobot` v [lib_cpy/joycar/robot.py](lib_cpy/joycar/robot.py) sjednocuje všechny hardwarové komponenty robota do jednoho intuitivního rozhraní:
- `robot.rideLine(baseSpeed=0.2, turnGain=0.4)` – proporcionální sledování čáry.
- `robot.setVelocity(vMps, omegaRad)` – diferenciální kinematika dopředné a úhlové rychlosti.
- `robot.stop()` – bezpečné zastavení s rozsvícením brzdových světel.
- `robot.emergencyShutdown()` – okamžité nouzové odpojení motorů, světel i zvuku.
- `robot.playHonk(tutu)` – spuštění znělky na pozadí.

### D. Konečné stavové automaty (`lib_cpy/utils/sm.py`)
Kooperativní framework pro stavové automaty umožňuje definovat komplexní autonomní mise:
- `CPU`: Centrální dispečer a plánovač.
- `Task`: Stav s periodickým voláním těla.
- `Step`: Jednorázový krok s automatickým přechodem (`autoNext = True`).
- `AbstractSM`: Základní třída s fázemi `__krok__init()` $\rightarrow$ `__krok()` $\rightarrow$ `__krok__done()`.
- Podpora Python name-manglingu: metody pojmenované `__nazev` jsou korektně dohledány i po přejmenování kompilátorem.
- *Původní návrh:* Martin Dostál ([výukové video](https://www.youtube.com/watch?v=NJkbWeEMMuw)), portace pro Pico:ed a přímé přechody: Jan Chaloupek.

### E. Bufferované logování bez zpoždění (`lib_cpy/utils/log.py`)
Výpis na sériovou linku (`print`) přes USB je operace náročná na čas procesoru. Modul `utils.log` ukládá ladicí zprávy do paměťového bufferu (`log.info()`, `log.debug()`, `log.error()`).
V superloopu se zprávy dávkově odesílají pomocí `log.flush(max_line=5)`, což eliminuje zadrhávání robota.

**Jízda bez USB kabelu (mapa 2×2 m):** `log.flush()` vypisuje jen tehdy, když má PC otevřený sériový port (`supervisor.runtime.serial_connected`). Bez kabelu zprávy zůstanou v paměti. Na konci jízdy `code.py` volá `log.wait_and_flush()`: robot zastaví, na displeji ukáže **L** a čeká.
1. Robot **nevypínejte**, jinak se paměť smaže. Pico:ed dál napájí baterie JoyCaru.
2. Připojte kabel a spusťte `.\cpy monitor` **bez** `--restart`. Restart by program spustil znovu a logy by zmizely.
3. Logy se vypíšou a monitor je uloží do `data/monitor_<datum>_<čas>.txt`.

Během čekání je vypnutý automatický restart po změně souborů (`supervisor.runtime.autoreload`), aby připojení kabelu program nespustilo znovu. Paměť je omezená (`Log(max_entries=500)`). Když se zaplní, zahodí se nejstarší záznamy a výpis začne řádkem „vynecháno N nejstarších záznamů“.

**Hodnoty pro graf:** `log.header("čas [s], PWM, rychlost [m/s]")` uloží jména hodnot a `log.data(t, pwm, f"{v:.3f}")` jeden řádek čísel. Oba zápisy jsou bez časové značky, takže je `cpy plot` bere jako data. Graf ze záznamu monitoru nakreslí `.\cpy plot --file=last`. S připojeným kabelem kreslí `.\cpy plot` živě.

---

## 3. Struktura repozitáře

```
3-SW_GIT/
├── code.py                 # Hlavní vstupní program spouštěný po zapnutí Pico:ed
├── code_joycar.py          # Samostatně spustitelná vzorová mise pro JoyCar (na desku se nenahrává)
├── code_cutebot.py         # Archiv původního kódu pro platformu CuteBotPro (na desku se nenahrává)
├── settings.toml           # Nastavení CircuitPythonu (zatím jen komentáře)
├── setup.bat / setup.sh    # Jednorázová příprava prostředí (.venv, rozšíření VS Code)
├── cpy.cmd / cpy.sh        # Nástroj cpy: nahrání na desku, konzole, simulace a testy na PC
├── run_coverage.bat        # Zkratka pro .\cpy test --coverage --html (pokrytí kódu testy)
│
├── lib/                    # Společné knihovny (na desce /lib)
├── lib_cpy/                # Knihovny jen pro CircuitPython (na desce také /lib)
│   ├── joycar/                 # Modulární balík robota JoyCar
│   │   ├── __init__.py         # Export veřejného API, createJoyCarRobot(), kontrola zapojení
│   │   ├── robot.py            # Hlavní řídicí fasáda robota JoyCarRobot
│   │   ├── sensors.py          # Logika čáry, detekce křižovatek, debounce filtr
│   │   ├── line_trackers.py    # Strategie sledování čáry pro 2 až 6 senzorů
│   │   ├── navigation.py       # Řízení misí na křižovatkách (CrossRoadsSM, Commands)
│   │   ├── lights.py           # NeoPixel světelný subsystém (potkávací, blinkry, brzdy)
│   │   ├── sound.py            # Neblokující bzučák (HornController, HonkData, znělky)
│   │   ├── wheels.py           # Diferenciální podvozek (dva motory)
│   │   ├── wheel.py            # Řízení jednotlivého kola, deadzone, bezpečný reverz
│   │   ├── calibration.py      # Model lineární kalibrace motorů CalibrateFactors
│   │   ├── display.py          # Rychlý framebuffer ovladač LED matice 17x7
│   │   ├── pca9633.py          # Nízkoúrovňový I2C driver PWM čipu PCA9633
│   │   ├── pca9685.py          # Nízkoúrovňový I2C driver 16kanálového PWM čipu PCA9685
│   │   ├── pcf8574.py          # Nízkoúrovňový I2C expandér PCF8574
│   │   ├── lcd.py              # Alfanumerický textový LCD displej (HD44780 na I2C)
│   │   ├── sonar.py            # Ultrazvukový dálkoměr HC-SR04 v metrech [m]
│   │   ├── i2c.py              # Zabezpečený I2C context manager (zamykání sběrnice)
│   │   ├── battery.py          # Měření napětí akumulátoru přes pin P2
│   │   └── direction.py        # Společná enumerace směrů (LEFT, RIGHT, FORWARD...)
│   │
│   └── utils/                  # Univerzální pomocné nástroje (nezávislé na robotovi)
│       ├── __init__.py         # Export veřejného API nástrojů
│       ├── timer.py            # Jednorázový časovač Timer
│       ├── period.py           # Periodický časovač Period (s automatickým restartem)
│       ├── log.py              # Bufferovaný logovací systém s časovými značkami
│       ├── sm.py               # Kooperativní plánovač a stavový automat (CPU, AbstractSM)
│       └── constants.py        # Matematické konstanty (PI, TWO_PI, HALF_PI)
│
├── pc/                     # Jen pro počítač (na desku se nenahrává)
│   ├── tests/              # Unit testy (132), spouští je .\cpy test
│   │   ├── create.py               # Pomocné funkce pro vytváření objektů v testech
│   │   ├── test_create_robot.py    # Kontrola zapojení robota (chybějící čipy na I2C)
│   │   ├── test_fake_time.py       # Falešný čas (time.monotonic, sleep, localtime)
│   │   ├── test_line_trackers.py   # Test vyhodnocování čáry pro 2 až 6 senzorů
│   │   ├── test_sm.py              # Test stavových automatů a hierarchie CPU
│   │   └── ...
│   ├── _fake/              # Simulovaný hardware (board, busio, picoed, time, ...)
│   ├── _stubs/             # Typové definice CircuitPython API pro nápovědu v editoru
│   └── simulace/           # Výpis simulovaného hardwaru pro .\cpy sim
│
├── docs/                   # Dokumentace projektu a návody k nástrojům cpy
├── worksheets/             # Pracovní listy pro studenty
└── .vscode/                # deska.py (nástroje cpy), upload.toml (co jde na desku), nastavení
```

---

## 4. Návod k použití a experimenty pro studenty

### A. Spuštění na fyzickém robotovi JoyCar
1. Jednou spusťte **`setup.bat`** (Windows) nebo **`./setup.sh`** (Linux, macOS) – připraví `.venv` a rozšíření VS Code.
2. Připojte Pico:ed k počítači datovým USB kabelem. V systému se objeví disková jednotka `CIRCUITPY`.
3. Nahrajte projekt na desku: **`.\cpy upload`** (nebo tlačítko *CPY Upload*). Na desku jde `code.py`, `settings.toml` a knihovny z `lib/` a `lib_cpy/` (na desce `/lib/joycar`, `/lib/utils`); co přesně, ukáže `.\cpy files`.
   Každý další uložený soubor (`Ctrl+S`) se nahraje sám.
4. Zapněte robota (vypínač, nabitá baterie) a desku restartujte (`.\cpy reset`):
   - Zobrazí napětí baterie na čelním LED displeji.
   - Zahraje uvítací znělku `hello`.
   - Rozsvítí potkávací světla a vyrazí po čáře.
5. Stiskem tlačítka **A** na desce Pico:ed robota kdykoliv bezpečně zastavíte.

Když robot není zapnutý nebo deska není správně zasunutá, `createJoyCarRobot()` hned skončí chybou, která řekne, který čip na I2C chybí (senzory PCF8574, budič motorů PCA9633 / PCA9685). Najde-li na sběrnici jiný budič, než je v programu zvolený, poradí, jak ho zvolit (`createJoyCarRobot(driver="PCA9685")`).

### B. Zadání vlastní navigační trasy křižovatek
V souboru [code.py](code.py) můžete změnit itinerář v proměnné `route`:

```python
from joycar import Commands, DirectionEnum

# Příklad: trasa se střídavým odbočováním
route = Commands([
    DirectionEnum.LEFT,
    DirectionEnum.FORWARD,
    DirectionEnum.RIGHT,
    DirectionEnum.LEFT,
])
```

### C. Jednoduché sledování čáry bez křižovatek
Pokud nepotřebujete křižovatkový automat a chcete pouze plynule projíždět trať:

```python
from joycar import createJoyCarRobot
from picoed import button_a

robot = createJoyCarRobot()

while not button_a.was_pressed():
    # baseSpeed: základní rychlost v m/s, turnGain: citlivost zatáčení
    robot.rideLine(baseSpeed=0.2, turnGain=0.4)
    robot.update()

robot.stop()
```

### D. Tvorba vlastních melodií a znělek
V modulu [lib_cpy/joycar/sound.py](lib_cpy/joycar/sound.py) můžete definovat vlastní melodii pomocí třídy `HonkData`:

```python
from joycar.sound import HonkData

moje_melodie = HonkData(
    tones=[523, 659, 784, 1046],    # Tóny C5, E5, G5, C6 v Hz
    durations=[150, 150, 150, 300],  # Délka každého tónu v ms
    pauses=[50, 50, 50, 100]         # Mezera ticha za každým tónem v ms
)

robot.playHonk(moje_melodie)
```

---

## 5. Vývoj a unit testy na PC (bez hardwaru)

Projekt obsahuje kompletní falešný hardware (`pc/_fake/`), který simuluje CircuitPython periferie (`busio.I2C`, `pwmio.PWMOut`, `picoed`, `adafruit_ticks`, `time`) v paměti na libovolném PC s běžným Pythonem 3. Je stejný jako ve šabloně projektu `_vsc_init_circuitPythonProject`.

### Spuštění všech testů
V terminálu VS Code (`Ctrl+~`) spusťte:

```powershell
.\cpy test                 # všechny testy z pc/tests (Linux/macOS: ./cpy.sh test)
.\cpy test test_sm         # jen testy, jejichž soubor odpovídá vzoru
```

Výstup testovací sady:
```
Ran 132 tests in 0.012s
OK
Vsechny testy prosly (132).
```

Čas v testu sám neplyne: `time.sleep(5)` ho jen posune o 5 s a před každým testem začíná na 0.

Testy ověřují všechny situace:
- Správnost výpočtu odchylky od čáry a debounce filtr při přejezdu přerušované čáry.
- Nezávislé časování blikání blinkrů i automatické zhasnutí brzdových světel.
- Neblokující běh zvukových sekvencí po milisekundách.
- Ošetření deadzone motorů a zamezení proudovým rázům při prudkém reverzu.
- Kompletní simulaci autonomní mise robota na křižovatce.

### Pokrytí kódu testy (coverage)
```powershell
.\cpy test --coverage      # testy + tabulka: kolik řádků code.py a knihoven testy spustily
.\cpy test --html          # navíc htmlcov/index.html s obarveným kódem, otevře se v prohlížeči
.\run_coverage             # zkratka pro .\cpy test --coverage --html (vypíše, jaký příkaz spouští)
```
Měří se to, co jde na desku (`code.py`, `lib_cpy/joycar`, `lib_cpy/utils`). Celkem 88 % (`code.py` 88 %, test simulace `pc/tests/test_code_simulation.py` spouští jeho `main()`).

Jak testy embedded kódu fungují a jak je psát: [testovani-embedded-kodu.md](https://github.com/JanChaloupek/pomucky/blob/main/testovani-embedded-kodu.md).

### Simulace programu na PC
`.\cpy sim` spustí `code.py` s falešným hardwarem. Čas běží skutečně a konzole vypisuje, co dělá hardware (LED, displej, NeoPixel, bzučák). Klávesy `a` / `b` stisknou tlačítko A / B, `q` simulaci ukončí.

Podrobnosti o nástroji `cpy` jsou v [docs/CircuitPython.md](docs/CircuitPython.md) a [docs/Nastroje.md](docs/Nastroje.md).

### Graf hodnot z robota
`.\cpy plot` kreslí čísla, která program vypisuje přes `print()`: průběh v čase, nebo závislost jedné hodnoty na druhé (`.\cpy plot --x=2 --y=3`). Hodnoty s různým rozsahem (PWM a rychlost v m/s): `.\cpy plot --y2=3` (pravá osa Y) nebo `.\cpy plot --split` (panely). Jména hodnot v legendě nastaví řádek `print("#plot: cas, PWM, rychlost")`. Návod s příkladem: [docs/Graf.md](docs/Graf.md).

---

## 6. Odkazy na studijní pomůcky

Veškeré teoretické podklady a vysvětlující texty pro studenty naleznete v repozitáři pomůcek:
- [superloop.md](https://github.com/JanChaloupek/pomucky/blob/main/superloop.md) – Metafora šéfkuchaře a orchestru: proč autonomní robot nesmí používat blokující `sleep()`.
- [compare_tick_function.md](https://github.com/JanChaloupek/pomucky/blob/main/compare_tick_function.md) – Proč používáme `adafruit_ticks` místo `time.monotonic()`.
- [sleep.md](https://github.com/JanChaloupek/pomucky/blob/main/sleep.md) – Rozdíl v blokování procesoru mezi MicroPythonem a CircuitPythonem.
- [testovani-embedded-kodu.md](https://github.com/JanChaloupek/pomucky/blob/main/testovani-embedded-kodu.md) – Jak se testuje embedded kód: logika oddělená od hardwaru, falešný hardware, simulovaný čas.
