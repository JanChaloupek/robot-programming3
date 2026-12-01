# Firmware desek

Soubory s firmwarem (asi 20 MB) v tomto projektu **nejsou**, aby repozitář robota zůstal malý. Jsou ve startovací šabloně kurzu:

**[vsc_init_circuitPythonProject / firmware](https://github.com/JanChaloupek/vsc_init_circuitPythonProject/tree/develop/firmware)** – CircuitPython 10.3.2 a MicroPython 1.29.0 pro všechny desky kurzu, MicroPython pro micro:bit a mazací firmware pro RP2040 a RP2350. V [README](https://github.com/JanChaloupek/vsc_init_circuitPythonProject/blob/develop/firmware/README.md) je, který soubor patří ke které desce, jak ho nahrát a kontrolní součty.

Firmware pro Pico:ed stáhněte do této složky (nebo kamkoli) a nahrajte:

```powershell
.\cpy flash firmware\adafruit-circuitpython-elecfreaks_picoed-en_US-10.3.2.uf2
```

V panelu VS Code: **Další příkazy → flash → Vybrat soubor…** (soubor můžete nechat ve Stažených souborech). `cpy flash` odmítne firmware pro jiný čip, než má deska.
