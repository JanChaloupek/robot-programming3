"""Testy prikladu docs/priklady/graf_motor.py - simulovany motor kola pro graf.

Pouziti: graf_motor.py zkopirujte do code.py a tento soubor do pc/tests/.
Spusteni:  .\\cpy test test_graf_motor   (s pokrytim kodu: --coverage --html)

Cas v testu sam neplyne - time.sleep() ho jen posune, takze 20 s mereni
probehne okamzite a vzdy stejne.
"""

import contextlib
import io
import runpy
import time
import unittest
from pathlib import Path

import picoed

CODE_PY = Path(__file__).resolve().parents[2] / "code.py"


def nacti_code_py():
    """Provede code.py bez spusteni main() a vrati jeho funkce a konstanty."""
    return runpy.run_path(str(CODE_PY), run_name="test")


def radky_dat(vystup):
    """Radky, ktere graf nakresli (jen cisla oddelena carkou)."""
    data = []
    for radek in vystup.splitlines():
        try:
            data.append([float(v) for v in radek.split(",")])
        except ValueError:
            pass                    # textovy radek - graf ho preskoci
    return data


class TestPwmAMotor(unittest.TestCase):
    def setUp(self):
        self.k = nacti_code_py()

    def test_pwm_profil(self):
        pwm = self.k["pwm_profil"]
        self.assertEqual([pwm(t) for t in (0, 1.9, 4, 8, 12, 16, 19)], [0, 0, 100, 200, 100, 50, 0])

    def test_motor_mrtve_pasmo_a_setrvacnost(self):
        motor = self.k["Motor"]()
        self.assertEqual(motor.krok(30, 0.05), 0.0)         # pod mrtvym pasmem stoji
        prvni = motor.krok(255, 0.05)
        self.assertGreater(prvni, 0)
        self.assertLess(prvni, self.k["MAX_RYCHLOST"] / 4)  # na plnou rychlost neskoci hned
        for _ in range(100):                                 # 5 s - dost na ustaleni
            motor.krok(255, 0.05)
        self.assertAlmostEqual(motor.rychlost, self.k["MAX_RYCHLOST"], delta=0.001)


class TestMereni(unittest.TestCase):
    def setUp(self):
        self.k = nacti_code_py()

    def zmer(self, delka_s):
        vystup = io.StringIO()
        with contextlib.redirect_stdout(vystup):
            radku = self.k["mereni"](delka_s)
        return radku, vystup.getvalue()

    def test_mereni_20_s_posle_400_radku_pro_graf(self):
        zacatek = time.monotonic()
        radku, vystup = self.zmer(20.0)
        data = radky_dat(vystup)
        self.assertEqual(radku, 400)                        # 20 s x 20 radku za sekundu
        self.assertEqual(len(data), 400)
        self.assertTrue(all(len(r) == 3 for r in data))     # cas, PWM, rychlost
        casy = [r[0] for r in data]
        self.assertEqual(casy, sorted(casy))                # osa X roste
        self.assertAlmostEqual(time.monotonic() - zacatek, 20.0, places=1)
        self.assertEqual(max(r[1] for r in data), 200)
        self.assertGreater(max(r[2] for r in data), 0.15)    # kolo se roztocilo

    def test_rychlost_se_zpozduje_za_pwm(self):
        _, vystup = self.zmer(20.0)
        data = radky_dat(vystup)
        pri_skoku = next(r for r in data if r[0] >= 10.0)   # PWM prave spadlo na 100
        self.assertEqual(pri_skoku[1], 100)
        self.assertGreater(pri_skoku[2], 0.15)              # rychlost jeste z PWM 200

    def test_mereni_zacina_jmeny_hodnot(self):
        """Prvni radek mereni je '#plot: ...' - legenda grafu dostane jmena."""
        _, vystup = self.zmer(0.2)
        self.assertEqual(vystup.splitlines()[0], "#plot: cas [s], PWM, rychlost [m/s]")

    def test_dalsi_mereni_pokracuje_v_case(self):
        """Druhe mereni ma cas od spusteni programu - v grafu se prida vpravo."""
        zacatek = time.monotonic()
        vystup = io.StringIO()
        with contextlib.redirect_stdout(vystup):
            self.k["mereni"](1.0, zacatek)
            time.sleep(3)                               # cekani na tlacitko A
            self.k["mereni"](1.0, zacatek)
        casy = [r[0] for r in radky_dat(vystup.getvalue())]
        self.assertEqual(len(casy), 40)
        self.assertEqual(casy, sorted(casy))            # osa X se nevraci
        self.assertGreaterEqual(casy[20], 4.0)          # 1 s mereni + 3 s cekani

    def test_led_sviti_jen_pri_mereni(self):
        self.zmer(0.2)
        self.assertEqual(picoed.led.state_history[-2:], [True, False])

    def test_tlacitko_b_mereni_ukonci(self):
        picoed.button_b.set_pressed(True)
        try:
            radku, _ = self.zmer(20.0)
        finally:
            picoed.button_b.set_pressed(False)
        self.assertEqual(radku, 0)


class TestCharakteristika(unittest.TestCase):
    def setUp(self):
        self.k = nacti_code_py()

    def zmer(self):
        vystup = io.StringIO()
        with contextlib.redirect_stdout(vystup):
            radku = self.k["charakteristika"]()
        return radku, radky_dat(vystup.getvalue())

    def test_charakteristika_zacina_jmeny_hodnot(self):
        vystup = io.StringIO()
        with contextlib.redirect_stdout(vystup):
            self.k["charakteristika"]()
        self.assertTrue(vystup.getvalue().startswith("#plot: "))

    def test_jeden_bod_na_kazdy_schod_pwm(self):
        zacatek = time.monotonic()
        radku, data = self.zmer()
        self.assertEqual(radku, 26)                         # PWM 0, 10, ..., 250
        self.assertEqual([r[1] for r in data], list(range(0, 251, 10)))
        self.assertAlmostEqual(time.monotonic() - zacatek, 26 * 1.2, places=1)

    def test_ustalena_rychlost_podle_pwm(self):
        _, data = self.zmer()
        rychlost = {int(r[1]): r[2] for r in data}
        for pwm in (0, 10, 20, 30):
            self.assertLessEqual(rychlost[pwm], 0.002)     # mrtve pasmo: jen sum
        ustalena = self.k["MAX_RYCHLOST"] * (250 - 40) / (255 - 40)
        self.assertAlmostEqual(rychlost[250], ustalena, delta=0.06 * ustalena)
        stoupa = [rychlost[p] for p in range(50, 251, 10)]
        self.assertEqual(stoupa, sorted(stoupa))           # nad pasmem roste

    def test_tlacitko_charakteristiku_ukonci(self):
        picoed.button_a.set_pressed(True)
        try:
            radku, _ = self.zmer()
        finally:
            picoed.button_a.set_pressed(False)
        self.assertEqual(radku, 0)


if __name__ == "__main__":
    unittest.main()
