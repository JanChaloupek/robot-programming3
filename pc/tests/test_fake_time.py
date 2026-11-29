import datetime
import time
import unittest

import adafruit_ticks


class TestFakeTime(unittest.TestCase):
    """
    Testy falešného modulu time (pc/_fake/time.py).

    Čas na PC sám neběží: posouvá ho jen time.sleep() a adafruit_ticks.
    Díky tomu jsou testy přesné a rychlé - smyčka "čekej 1 s" proběhne
    okamžitě a vždy stejně.
    """

    def test_1_monotonic_podle_sleep(self):
        """time.monotonic() jde podle time.sleep(), každý test začíná v čase 0."""
        self.assertEqual(time.monotonic(), 0.0)
        time.sleep(1.5)
        self.assertAlmostEqual(time.monotonic(), 1.5)
        self.assertEqual(time.monotonic_ns(), 1_500_000_000)
        adafruit_ticks.set_ticks_ms(5_000_000)

    def test_2_dalsi_test_zase_od_nuly(self):
        """Čas z předchozího testu (5 000 s) se do dalšího nepřenese."""
        self.assertEqual(time.monotonic(), 0.0)
        self.assertEqual(adafruit_ticks.ticks_ms(), 0)

    def test_smycka_s_monotonic_je_presna(self):
        """Smyčka měřená přes monotonic() proběhne přesně 10x po 0,1 s."""
        start, n = time.monotonic(), 0
        while time.monotonic() - start < 1:
            time.sleep(0.1)
            n += 1
        self.assertEqual(n, 10)

    def test_monotonic_nepretece_ticks_ano(self):
        """ticks_ms() přeteče (jako na desce), monotonic() jde dál."""
        adafruit_ticks.set_ticks_ms(adafruit_ticks._TICKS_MAX - 10)
        pred = time.monotonic()
        time.sleep(0.02)
        self.assertLess(adafruit_ticks.ticks_ms(), 100)
        self.assertAlmostEqual(time.monotonic() - pred, 0.02)

    def test_localtime_a_mktime(self):
        """Datum a čas bez časového pásma; bez nastavených hodin od 1. 1. 1970."""
        t = time.localtime(0)
        self.assertIsInstance(t, time.struct_time)
        self.assertEqual((t.tm_year, t.tm_mon, t.tm_mday, t.tm_hour), (1970, 1, 1, 0))
        self.assertEqual(time.mktime(time.struct_time((2000, 1, 1, 0, 0, 0, 5, 1, -1))), 946684800)
        self.assertEqual(time.mktime(time.localtime(1_700_000_000)), 1_700_000_000)
        time.sleep(3600)
        self.assertEqual(time.localtime().tm_hour, 1)

    def test_time_podle_simulovaneho_casu(self):
        """time.time() a time_ns() jdou podle stejného času."""
        time.sleep(2.5)
        self.assertEqual(time.time(), 2.5)
        self.assertEqual(time.time_ns(), 2_500_000_000)

    def test_standardni_knihovna(self):
        """Standardní knihovna Pythonu (datetime, unittest) s falešným time funguje."""
        self.assertEqual(datetime.datetime(2026, 1, 2).strftime("%Y-%m-%d"), "2026-01-02")
        self.assertIsInstance(time.perf_counter(), float)

    def test_sleep_zaokrouhluje_a_odmitne_zaporny_cas(self):
        """sleep(0.29) posune čas o 290 ms (ne 289); záporný čas odmítne jako deska."""
        time.sleep(0.29)
        self.assertEqual(adafruit_ticks.ticks_ms(), 290)
        with self.assertRaises(ValueError):
            time.sleep(-0.01)
        self.assertEqual(adafruit_ticks.ticks_ms(), 290)


if __name__ == "__main__":
    unittest.main()
