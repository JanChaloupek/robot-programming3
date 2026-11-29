import unittest
from unittest.mock import patch

from busio import I2C as FakeI2C

import joycar
from joycar import createJoyCarRobot, checkJoyCarConnected, JoyCarRobot, I2C, PCA9633


def fakeBus(*addresses):
    """Falešná I2C sběrnice, na které odpovídají jen zadané adresy."""
    bus = FakeI2C()
    bus._known_devices = set(addresses)
    return bus


class TestCreateRobot(unittest.TestCase):
    """
    Testy továrny createJoyCarRobot() a kontroly zapojení robota.

    Bez zapnutého robota (nebo se špatně zasunutou deskou) na I2C chybí
    čipy podvozku. Program má skončit hned a srozumitelnou zprávou,
    ne až při prvním zápisu chybou "[Errno 19] No such device".
    """

    def test_robot_zapojeny(self):
        """Senzory (0x38) i motory (0x62) odpovídají -> robot se vytvoří."""
        with patch.object(joycar, "pico_i2c", fakeBus(0x38, 0x62, 0x74)):
            robot = createJoyCarRobot()
        self.assertIsInstance(robot, JoyCarRobot)

    def test_robot_vypnuty(self):
        """Odpovídá jen displej desky (0x74) -> OSError se seznamem chybějících čipů."""
        with patch.object(joycar, "pico_i2c", fakeBus(0x74)), \
                self.assertRaises(OSError) as ctx:
            createJoyCarRobot()
        zprava = str(ctx.exception)
        self.assertIn("PCF8574", zprava)
        self.assertIn("PCA9633", zprava)
        self.assertIn("0x74", zprava)          # co na sběrnici je
        self.assertIn("Zapněte robota", zprava)

    def test_nic_na_sbernici(self):
        """Prázdná sběrnice -> zpráva říká 'Nalezeno: nic'."""
        with self.assertRaises(OSError) as ctx:
            checkJoyCarConnected(I2C(fakeBus()))
        self.assertIn("Nalezeno: nic", str(ctx.exception))

    def test_chybi_jen_motory(self):
        """Chybí jen budič motorů -> zpráva jmenuje jen ten."""
        with self.assertRaises(OSError) as ctx:
            checkJoyCarConnected(I2C(fakeBus(0x38)))
        self.assertIn("PCA9633", str(ctx.exception))
        self.assertNotIn("PCF8574", str(ctx.exception))

    def test_budic_pca9685(self):
        """driver='PCA9685' se hledá na 0x61, PCA9633 (0x62) není potřeba."""
        checkJoyCarConnected(I2C(fakeBus(0x38, 0x61)), driver="PCA9685")
        with self.assertRaises(OSError) as ctx:
            checkJoyCarConnected(I2C(fakeBus(0x38, 0x62)), driver="PCA9685")
        self.assertIn("PCA9685", str(ctx.exception))

    def test_rada_jiny_budic_pca9685(self):
        """Výchozí driver, ale na sběrnici je PCA9685 -> rada použít driver="PCA9685"."""
        with self.assertRaises(OSError) as ctx:
            checkJoyCarConnected(I2C(fakeBus(0x38, 0x61)))
        zprava = str(ctx.exception)
        self.assertIn('driver="PCA9685"', zprava)
        self.assertNotIn("Zapněte robota", zprava)     # robot je zapnutý

    def test_rada_jiny_budic_pca9633(self):
        """driver="PCA9685", ale na sběrnici je PCA9633 -> rada vynechat driver."""
        with self.assertRaises(OSError) as ctx:
            checkJoyCarConnected(I2C(fakeBus(0x38, 0x62)), driver="PCA9685")
        self.assertIn("bez parametru driver", str(ctx.exception))

    def test_rada_budic_i_napajeni(self):
        """Chybí i senzory -> kromě rady k budiči i rada k napájení."""
        with self.assertRaises(OSError) as ctx:
            checkJoyCarConnected(I2C(fakeBus(0x61)))
        zprava = str(ctx.exception)
        self.assertIn('driver="PCA9685"', zprava)
        self.assertIn("Zapněte robota", zprava)

    def test_adresy_z_ovladacu(self):
        """Kontrola bere adresy z ovladačů - změna ADDRESS se projeví i v ní."""
        with patch.object(PCA9633, "ADDRESS", 0x63):
            checkJoyCarConnected(I2C(fakeBus(0x38, 0x63)))
            with self.assertRaises(OSError):
                checkJoyCarConnected(I2C(fakeBus(0x38, 0x62)))

    def test_vlastni_budic(self):
        """Vlastní budič s _address se hledá na své adrese, bez ní se nekontroluje."""
        class Budic:
            _address = 0x50

        checkJoyCarConnected(I2C(fakeBus(0x38, 0x50)), driver=Budic())
        with self.assertRaises(OSError):
            checkJoyCarConnected(I2C(fakeBus(0x38)), driver=Budic())
        checkJoyCarConnected(I2C(fakeBus(0x38)), driver=object())


if __name__ == "__main__":
    unittest.main()
