"""
Falešný modul time pro CircuitPython (cpy sim, cpy test).

Čas je společný s ostatními falešnými moduly (adafruit_ticks, machine.Timer):
- test: čas sám neběží, posouvá ho jen time.sleep() a adafruit_ticks
        (advance_ticks, set_ticks_ms); před každým testem začíná na 0
- sim:  čas běží podle skutečných hodin a time.sleep() opravdu čeká

Podle tohoto času jdou monotonic(), monotonic_ns(), time() a time_ns().
Na rozdíl od adafruit_ticks.ticks_ms() nepřetékají (jako na desce).

Datum a čas (localtime, mktime, struct_time) se počítají bez časového
pásma (UTC) - deska časové pásmo nezná. Bez nastavených hodin začíná
time() na 0, tedy 1. 1. 1970.

Funkce, které CircuitPython nemá (perf_counter, strftime, ...), se berou ze
skutečného modulu time - potřebuje je standardní knihovna Pythonu (unittest,
datetime). Co CircuitPython opravdu má, ukazuje našeptávání (pc/_stubs/time.pyi).
"""

import calendar as _calendar
import time as _real_time

import adafruit_ticks as _ticks

struct_time = _real_time.struct_time

# Pro standardní knihovnu Pythonu (unittest měří délku testů)
perf_counter = _real_time.perf_counter


def monotonic() -> float:
    """Sekundy od začátku (desetinné číslo), podle simulovaného času."""
    return _ticks._cas_us() / 1_000_000


def monotonic_ns() -> int:
    """Nanosekundy od začátku (celé číslo), podle simulovaného času."""
    return _ticks._cas_us() * 1000


def time() -> float:
    """Sekundy od 1. 1. 1970 podle simulovaného času (bez nastavených hodin od 0)."""
    return _ticks._cas_us() // 1000 / 1000.0


def time_ns() -> int:
    """Nanosekundy od 1. 1. 1970 podle simulovaného času."""
    return _ticks._cas_us() * 1000


def localtime(secs=None) -> struct_time:
    """Datum a čas pro sekundy secs (výchozí: time()), bez časového pásma."""
    return _real_time.gmtime(int(time() if secs is None else secs))


def mktime(t) -> int:
    """Opak localtime(): datum a čas -> sekundy od 1. 1. 1970."""
    return _calendar.timegm(tuple(t))


def sleep(seconds: float) -> None:
    """Počká (sim) nebo jen posune simulovaný čas (test).

    Na celé milisekundy se zaokrouhluje, ne usekává: 0.29 je v počítači
    0.28999..., useknutím by se čekalo 289 ms. Záporný čas odmítne jako
    CircuitPython na desce (jinak by se simulovaný čas vrátil zpět)."""
    if seconds < 0:
        raise ValueError("sleep length must be non-negative")
    _ticks.advance_ticks(round(seconds * 1000))


def sleep_ms(ms: int) -> None:
    """Jako sleep(), v milisekundách."""
    _ticks.advance_ticks(int(ms))


def __getattr__(jmeno):
    return getattr(_real_time, jmeno)
