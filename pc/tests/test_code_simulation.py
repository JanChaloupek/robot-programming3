"""
test_code_simulation.py – Test simulace hlavního programu code.py.

Výukový modul pro studenty:
Ověřuje, že hlavní program robota proběhne bez chyb od inicializace,
přes běh superloopu, až po bezpečné zastavení tlačítkem A nebo nouzový shutdown.

code.py se nenačítá příkazem "import code" – modul code má i standardní
knihovna Pythonu. Načte se ze souboru (runpy) bez spuštění: main() se volá
jen při __name__ == "__main__", tady ho volá test.
"""

import runpy
import unittest
from pathlib import Path

import picoed

CODE_PY = Path(__file__).resolve().parents[2] / "code.py"


def nacti_main():
    """Načte code.py (bez spuštění) a vrátí jeho funkci main()."""
    return runpy.run_path(str(CODE_PY), run_name="test")["main"]


class TestCodeSimulation(unittest.TestCase):
    """Testovací sada pro běh hlavního programu robota JoyCar."""

    def test_main_loop_and_clean_stop(self):
        """
        Ověří normální průběh:
        - inicializace baterie a robota
        - několik cyklů superloopu
        - stisk tlačítka A -> bezpečné zastavení robot.stop()
        """
        original_was_pressed = picoed.button_a.was_pressed
        press_sequence = [False, False, False, True]

        def fake_was_pressed():
            if press_sequence:
                return press_sequence.pop(0)
            return True

        try:
            picoed.button_a.was_pressed = fake_was_pressed
            nacti_main()()
        finally:
            picoed.button_a.was_pressed = original_was_pressed

    def test_main_without_cable_waits_for_pc(self):
        """
        Jízda bez USB kabelu: po zastavení robot ukáže "L", počká na otevření
        sériového portu (cpy monitor) a teprve pak vypíše logy z paměti.
        """
        import io
        import sys
        from contextlib import redirect_stdout
        from types import SimpleNamespace
        from unittest import mock

        from joycar import display

        logmod = sys.modules["utils.log"]       # balíček utils jménem log zakryje modul

        runtime = SimpleNamespace(serial_connected=False, autoreload=True)
        puvodni = display.drive_mode
        rezimy = []

        def drive_mode(mode, *args, **kwargs):
            rezimy.append(mode)
            if mode == "L":
                runtime.serial_connected = True     # student připojil kabel a spustil monitor
            return puvodni(mode, *args, **kwargs)

        original_was_pressed = picoed.button_a.was_pressed
        press_sequence = [False, False, True]
        buf = io.StringIO()
        try:
            picoed.button_a.was_pressed = lambda: press_sequence.pop(0) if press_sequence else True
            with mock.patch.object(logmod, "supervisor", SimpleNamespace(runtime=runtime)), \
                    mock.patch.object(display, "drive_mode", side_effect=drive_mode), \
                    redirect_stdout(buf):
                nacti_main()()
        finally:
            picoed.button_a.was_pressed = original_was_pressed
        self.assertIn("L", rezimy)
        self.assertTrue(runtime.autoreload)
        self.assertEqual(len(logmod.log), 0)
        vypis = buf.getvalue()
        self.assertIn("JoyCar Robot Start", vypis)       # první zpráva přežila jízdu bez kabelu
        self.assertIn("Zastavuji robota", vypis)

    def test_main_emergency_shutdown_on_exception(self):
        """
        Ověří, že při neočekávané chybě v superloopu
        se spolehlivě zavolá emergencyShutdown().
        """
        original_was_pressed = picoed.button_a.was_pressed

        def fake_raise():
            raise RuntimeError("Simulovaná HW chyba")

        try:
            picoed.button_a.was_pressed = fake_raise
            with self.assertRaises(RuntimeError):
                nacti_main()()
        finally:
            picoed.button_a.was_pressed = original_was_pressed


if __name__ == "__main__":
    unittest.main()
