"""
joycar – modulární implementace robota JoyCar.

Studentům:
- Tento balík obsahuje vše potřebné pro ovládání robota.
- JoyCarRobot je hlavní třída (fasáda), která propojuje displej, senzory, motory a světla.
- Podporuje přepínání budičů motoru (PCA9633 pro 0–255 nebo PCA9685 pro 0–4095).
- Podporuje přepínání 2 až 6 senzorů čáry pro různé verze podvozku.
- Podporuje textový LCD displej (HD44780 na I2C), který lze snadno zapínat a vypínat.
- sm obsahuje stavový automat a plánovač CPU pro neblokující chování.
- lights obsahuje kompletní ovládání světel (NeoPixel páska na P0).
- navigation obsahuje řízení misí a průjezdu křižovatkami.
"""

from typing import Any, Optional
from picoed import i2c as pico_i2c

from .display import Display, display
from .battery import battery_voltage
from .i2c import I2C
from .pcf8574 import PCF8574
from .pca9633 import PCA9633, PCA9633_registers
from .pca9685 import PCA9685, PCA9685_registers
from .calibration import CalibrateFactors
from .lcd import TextDisplay
from .sonar import Sonar
from .robot import JoyCarRobot
from .sensors import Sensors, LineSituationEnum, CrossRoadType
from .line_trackers import (
    BaseLineTracker,
    LineTracker2,
    LineTracker3,
    LineTracker4,
    LineTracker5,
    LineTracker6,
    createLineTracker,
)
from .wheel import Wheel, DirectionEnum
from .wheels import Wheels
from utils.sm import CPU, Task, Step, AbstractSM
from .lights import LightsControl, Indicator, BeamsEnum
from .navigation import Commands, CrossRoadsSM
from .sound import (
    HornController,
    HonkData,
    honk_data,
    tutu,
    warningShort,
    warningLong,
    hello,
    panic,
    brzdeni,
)
from utils.log import log, LogLevelEnum, Log


def checkJoyCarConnected(i2c: I2C, driver: Any = None) -> None:
    """
    Ověří, že na I2C sběrnici odpovídají čipy podvozku JoyCar.

    Bez zapnutého robota (vypínač, baterie) nebo se špatně zasunutou deskou
    by program spadl až při prvním zápisu do čipu s nesrozumitelnou chybou
    "[Errno 19] No such device". Tady se to pozná hned a zpráva řekne, co
    chybí a co zkontrolovat.

    Hledané čipy (adresy podle výchozích adres ovladačů, atribut ADDRESS):
        PCF8574 (senzory čáry),
        budič motorů podle driver: PCA9633 (výchozí), PCA9685 ('PCA9685')
        nebo vlastní objekt s atributem _address (jinak se nekontroluje).

    Když chybí zvolený budič, ale na sběrnici je ten druhý, zpráva poradí,
    jak ho v createJoyCarRobot() zvolit.

    Args:
        i2c (I2C): Zabezpečený I2C wrapper.
        driver (Any): Stejná hodnota jako u createJoyCarRobot().

    Raises:
        OSError: Některý z čipů na sběrnici neodpovídá.
    """
    # Známé budiče motorů: třída a jak ji zvolit v createJoyCarRobot()
    drivers = (
        (PCA9633, "createJoyCarRobot() bez parametru driver"),
        (PCA9685, "createJoyCarRobot(driver=\"PCA9685\")"),
    )

    expected = {PCF8574.ADDRESS: "PCF8574 (senzory čáry)"}
    motor = None
    if driver is None:
        motor = PCA9633.ADDRESS
        expected[motor] = "PCA9633 (motory)"
    elif driver == "PCA9685":
        motor = PCA9685.ADDRESS
        expected[motor] = "PCA9685 (motory)"
    elif getattr(driver, "_address", None) is not None:
        expected[driver._address] = f"{type(driver).__name__} (motory)"

    with i2c:
        found = i2c.scan()

    missing = [f"{name} na adrese {hex(addr)}"
               for addr, name in expected.items() if addr not in found]
    if not missing:
        return

    message = ("Robot JoyCar neodpovídá na I2C - chybí " + ", ".join(missing)
               + ". Nalezeno: " + (", ".join(hex(a) for a in found) or "nic") + ".")

    other = [(cls, how) for cls, how in drivers
             if motor is not None and motor not in found
             and cls.ADDRESS != motor and cls.ADDRESS in found]
    if other:
        cls, how = other[0]
        message += (f" Na adrese {hex(cls.ADDRESS)} je budič {cls.__name__}"
                    f" - použijte {how}.")
    # Je-li jen jiný budič, robot je zapnutý - rada k napájení by mátla
    if not other or len(missing) > 1:
        message += (" Zapněte robota (vypínač, nabitá baterie) a zkontrolujte,"
                    " že je deska Pico:ed správně zasunutá v konektoru.")
    raise OSError(message)


def createJoyCarRobot(line_sensors: int = 3,
                      driver: Any = None,
                      calibration: Optional[CalibrateFactors] = None,
                      lcd_enabled: bool = False,
                      sonar_enabled: bool = False,
                      heartbeat_enabled: bool = True) -> JoyCarRobot:
    """
    Vytvoří a nakonfiguruje instanci robota JoyCar.

    Args:
        line_sensors (int): Počet senzorů čáry (2, 3, 4, 5 nebo 6). Výchozí: 3.
        driver (Any): Budič motorů (PCA9633, PCA9685 nebo řetězec 'PCA9685').
        calibration (Optional[CalibrateFactors]): Kalibrační hodnoty motorů.
        lcd_enabled (bool): Zda má být textový LCD displej aktivní (výchozí False).
        sonar_enabled (bool): Zda má být ultrazvukový dálkoměr aktivní (výchozí False).
        heartbeat_enabled (bool): Zda má být aktivní LEDka života (výchozí True).

    Raises:
        OSError: Čipy podvozku nejsou na I2C (robot vypnutý nebo deska
            není zasunutá) - se srozumitelnou zprávou místo
            "[Errno 19] No such device" z první komunikace s čipem.
    """
    i2c = I2C(pico_i2c)
    checkJoyCarConnected(i2c, driver)

    return JoyCarRobot(
        i2c,
        line_sensors=line_sensors,
        driver=driver,
        calibration=calibration,
        lcd_enabled=lcd_enabled,
        sonar_enabled=sonar_enabled,
        heartbeat_enabled=heartbeat_enabled
    )
