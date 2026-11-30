import io
import sys
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest import mock

from utils.log import Log, LogLevelEnum

# Modul utils.log (ne "import utils.log as ...": balíček utils má i objekt log,
# který jménem zakryje modul)
logmod = sys.modules["utils.log"]


def fake_supervisor(connected=False, autoreload=True):
    """Falešný modul supervisor CircuitPythonu (jen runtime)."""
    return SimpleNamespace(runtime=SimpleNamespace(serial_connected=connected, autoreload=autoreload))


def vystup(funkce, *args, **kwargs):
    """Zavolá funkci a vrátí (výsledek, vypsané řádky)."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        vysledek = funkce(*args, **kwargs)
    return vysledek, buf.getvalue().splitlines()


class TestLog(unittest.TestCase):
    """
    Testy základní funkcionality třídy Log.

    Ověřujeme, že:
        - zprávy s úrovní INFO se ukládají, pokud je log nastaven na INFO
        - zprávy s úrovní DEBUG se filtrují, pokud je log nastaven na INFO
        - flush() správně vymaže všechny uložené záznamy

    Testy slouží jako sanity‑check správného filtrování a správy logovacích záznamů.
    """

    def test_log_info(self):
        """
        Ověříme, že zpráva s úrovní INFO se uloží,
        pokud je log nastaven na úroveň INFO.
        """
        log = Log(level=LogLevelEnum.INFO)
        log.info("hello")
        self.assertEqual(len(log._entries), 1)

    def test_log_debug_filtered(self):
        """
        Ověříme, že zpráva s úrovní DEBUG se neuloží,
        pokud je log nastaven na úroveň INFO.
        """
        log = Log(level=LogLevelEnum.INFO)
        log.debug("debug")
        self.assertEqual(len(log._entries), 0)

    def test_flush_clears(self):
        """
        Ověříme, že flush() vymaže všechny uložené záznamy.
        """
        log = Log(level=LogLevelEnum.DEBUG)
        log.info("x")
        vystup(log.flush)
        self.assertEqual(len(log._entries), 0)


class TestLogOutput(unittest.TestCase):
    """Výpis: formát řádků, max_line, data pro graf (header, data)."""

    def test_format_of_message(self):
        """Zpráva se vypíše s časem a úrovní."""
        log = Log(level=LogLevelEnum.DEBUG)
        log.warning("pozor")
        pocet, radky = vystup(log.flush)
        self.assertEqual(pocet, 1)
        self.assertEqual(len(radky), 1)
        self.assertRegex(radky[0], r"^\[ *\d+ ms\|WARNING\] pozor$")

    def test_max_line_keeps_rest(self):
        """flush(max_line=2) vypíše dva nejstarší, zbytek zůstane v paměti."""
        log = Log(level=LogLevelEnum.DEBUG)
        for i in range(5):
            log.info(f"z{i}")
        pocet, radky = vystup(log.flush, max_line=2)
        self.assertEqual(pocet, 2)
        self.assertTrue(radky[0].endswith("z0") and radky[1].endswith("z1"))
        self.assertEqual(len(log), 3)

    def test_header_and_data_for_plot(self):
        """header() a data() dají řádky, které čte cpy plot / cpy monitor."""
        log = Log(level=LogLevelEnum.ERROR)      # data se ukládají bez ohledu na úroveň
        log.header("čas [s], PWM, rychlost [m/s]")
        log.data(0.05, 120, f"{0.12345:.3f}")
        log.header(["a", "b"])
        _, radky = vystup(log.flush)
        self.assertEqual(radky, ["#plot: čas [s], PWM, rychlost [m/s]", "0.05, 120, 0.123", "#plot: a, b"])


class TestLogWithoutCable(unittest.TestCase):
    """Jízda bez USB kabelu: logy čekají v paměti, dokud PC neotevře port."""

    def test_no_supervisor_flushes_as_before(self):
        """Bez modulu supervisor (MicroPython, PC) flush() vždy vypíše."""
        with mock.patch.object(logmod, "supervisor", None):
            log = Log()
            log.info("x")
            pocet, _ = vystup(log.flush)
        self.assertEqual(pocet, 1)

    def test_not_connected_keeps_entries(self):
        """Nikdo nečte port: flush() nic nevypíše a nic nesmaže."""
        with mock.patch.object(logmod, "supervisor", fake_supervisor(connected=False)):
            log = Log()
            log.info("x")
            pocet, radky = vystup(log.flush, max_line=5)
            self.assertEqual((pocet, radky, len(log)), (0, [], 1))
            pocet, radky = vystup(log.flush, force=True)
            self.assertEqual((pocet, len(radky), len(log)), (1, 1, 0))

    def test_connected_flushes(self):
        with mock.patch.object(logmod, "supervisor", fake_supervisor(connected=True)):
            log = Log()
            log.info("x")
            pocet, _ = vystup(log.flush)
        self.assertEqual(pocet, 1)

    def test_full_memory_drops_oldest(self):
        """Plná paměť: zahodí nejstarší a výpis začne upozorněním."""
        log = Log(max_entries=3)
        for i in range(5):
            log.info(f"z{i}")
        self.assertEqual((len(log), log.dropped), (3, 2))
        _, radky = vystup(log.flush)
        self.assertEqual(len(radky), 4)
        self.assertIn("vynecháno 2 nejstarších záznamů", radky[0])
        self.assertIn("|WARNING]", radky[0])
        self.assertTrue(radky[1].endswith("z2") and radky[3].endswith("z4"))
        self.assertEqual(log.dropped, 0)
        _, radky = vystup(log.flush)
        self.assertEqual(radky, [])               # upozornění jen jednou

    def test_unlimited_memory(self):
        log = Log(max_entries=None)
        for i in range(1000):
            log.data(i)
        self.assertEqual((len(log), log.dropped), (1000, 0))

    def test_wait_and_flush_waits_for_pc(self):
        """Čeká, dokud PC neotevře port; během čekání volá tick a nerestartuje se."""
        sup = fake_supervisor(connected=False, autoreload=True)
        stav = {"on_wait": 0, "tick": 0, "autoreload": []}

        def on_wait():
            stav["on_wait"] += 1

        def tick():
            stav["tick"] += 1
            stav["autoreload"].append(sup.runtime.autoreload)
            if stav["tick"] == 3:
                sup.runtime.serial_connected = True      # student spustil cpy monitor

        with mock.patch.object(logmod, "supervisor", sup):
            log = Log()
            log.info("a")
            log.data(1, 2)
            pocet, radky = vystup(log.wait_and_flush, on_wait=on_wait, tick=tick)
        self.assertEqual(pocet, 2)
        self.assertEqual(radky[1], "1, 2")
        self.assertEqual((stav["on_wait"], stav["tick"]), (1, 3))
        self.assertEqual(stav["autoreload"], [False, False, False])
        self.assertTrue(sup.runtime.autoreload)           # po výpisu zase zapnuto
        self.assertEqual(len(log), 0)

    def test_wait_and_flush_connected_does_not_wait(self):
        sup = fake_supervisor(connected=True)
        on_wait = mock.Mock()
        with mock.patch.object(logmod, "supervisor", sup):
            log = Log()
            log.info("a")
            pocet, _ = vystup(log.wait_and_flush, on_wait=on_wait)
        self.assertEqual(pocet, 1)
        on_wait.assert_not_called()

    def test_wait_and_flush_nothing_to_print_does_not_wait(self):
        """Prázdný log bez kabelu: nečeká (program normálně skončí)."""
        on_wait = mock.Mock()
        with mock.patch.object(logmod, "supervisor", fake_supervisor(connected=False)):
            pocet, radky = vystup(Log().wait_and_flush, on_wait=on_wait)
        self.assertEqual((pocet, radky), (0, []))
        on_wait.assert_not_called()

    def test_wait_and_flush_restores_autoreload_on_error(self):
        """Chyba během čekání (např. Ctrl+C): autoreload se vrátí."""
        sup = fake_supervisor(connected=False, autoreload=True)

        def tick():
            raise KeyboardInterrupt

        with mock.patch.object(logmod, "supervisor", sup):
            log = Log()
            log.info("a")
            with self.assertRaises(KeyboardInterrupt):
                log.wait_and_flush(tick=tick)
        self.assertTrue(sup.runtime.autoreload)
        self.assertEqual(len(log), 1)                    # logy zůstaly
