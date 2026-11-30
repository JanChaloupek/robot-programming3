"""
log.py – jednoduchý logovací systém s časovými značkami.

Poskytuje:
- různé úrovně logování (ERROR, WARNING, INFO, DEBUG),
- ukládání logů do paměti (RAM),
- tisk logů s časovými značkami,
- možnost filtrování podle úrovně,
- naměřené hodnoty pro graf (header() a data()),
- jízdu bez USB kabelu: logy počkají v paměti, dokud se nepřipojí PC.

Jízda bez kabelu (např. po mapě 2×2 m):
    Bez kabelu nemá kdo výpis číst. flush() proto v CircuitPythonu vypisuje
    jen tehdy, když má PC otevřený sériový port (supervisor.runtime.serial_connected,
    např. běží `cpy monitor`). Jinak logy nechá v paměti. Na konci programu
    wait_and_flush() počká, až PC port otevře, a vypíše všechno najednou.

    1. Nahrajte program, odpojte kabel, nechte robota jet (napájí ho baterie).
    2. Robot po dojetí čeká (displej ukáže „L“). NEVYPÍNEJTE ho – paměť by se smazala.
    3. Připojte kabel a spusťte `cpy monitor` (BEZ --restart – restart by
       program spustil znovu a logy by zmizely).
    4. Logy se vypíšou a monitor je uloží do data/monitor_<datum>_<čas>.txt.
       Graf z nich: `cpy plot --file=last`.

Paměť je omezená (max_entries): když se zaplní, nejstarší záznamy se zahodí
a výpis začne řádkem „vynecháno N nejstarších záznamů“.

Vhodné pro libovolné projekty v CircuitPythonu. V MicroPythonu (a na PC bez
modulu supervisor) se flush() chová jako dřív: vždy vypíše a smaže.
"""

import time

from adafruit_ticks import ticks_ms, ticks_diff

try:
    import supervisor
except ImportError:         # MicroPython, PC
    supervisor = None


# Kolik záznamů se nejvýš drží v paměti. Jeden záznam zabere zhruba 50–100 bajtů
# (podle délky textu), 500 záznamů tedy asi 25–50 kB RAM.
DEFAULT_MAX_ENTRIES = 500


def serial_connected():
    """Čte PC výpis? V CircuitPythonu podle supervisor.runtime.serial_connected
    (PC má otevřený sériový port). Kde to nejde zjistit, vrací True."""
    runtime = getattr(supervisor, "runtime", None)
    return getattr(runtime, "serial_connected", True)


class LogLevel:
    """Reprezentuje jednu úroveň logování."""

    def __init__(self, name, value):
        self.name = name
        self.value = value


class LogLevelEnum:
    """Enum-like kolekce úrovní logování."""

    ERROR = LogLevel("ERROR", 1)
    WARNING = LogLevel("WARNING", 2)
    INFO = LogLevel("INFO", 3)
    DEBUG = LogLevel("DEBUG", 4)


# Druh záznamu místo jména úrovně (zprávy mají jméno úrovně, např. "INFO")
_HEADER = "#plot"
_DATA = None


class Log:
    """
    Jednoduchý logovací systém s časovými značkami.

    Logy se ukládají do interního bufferu a lze je kdykoliv vytisknout
    pomocí metody flush().

    Args:
        level (LogLevel): nejvyšší ukládaná úroveň (DEBUG uloží vše).
        max_entries (int|None): nejvýš tolik záznamů v paměti, None = bez omezení.
    """

    def __init__(self, level=LogLevelEnum.INFO, max_entries=DEFAULT_MAX_ENTRIES):
        self._initTime = ticks_ms()
        self._level = level
        self._entries = []
        self.max_entries = max_entries
        self.dropped = 0        # kolik nejstarších záznamů se zahodilo (plná paměť)

    def _store(self, entry):
        """Uloží záznam; v plné paměti zahodí nejstarší."""
        if self.max_entries is not None and len(self._entries) >= self.max_entries:
            self._entries.pop(0)
            self.dropped += 1
        self._entries.append(entry)

    def _ms(self):
        return ticks_diff(ticks_ms(), self._initTime)

    def _log(self, level, text):
        """Zapíše log do bufferu, pokud úroveň odpovídá nastavení."""
        if self._level.value >= level.value:
            self._store((self._ms(), level.name, text))

    @staticmethod
    def _format(entry):
        """Záznam -> řádek výpisu."""
        dif, name, text = entry
        if name is _DATA:
            return ", ".join([str(v) for v in text])
        if name == _HEADER:
            return "#plot: " + text
        return f"[{dif:6d} ms|{name:7}] {text}"

    def __len__(self):
        """Počet záznamů čekajících v paměti."""
        return len(self._entries)

    def flush(self, max_line=None, force=False):
        """
        Vytiskne logy a smaže je.

        Bez připojeného PC (CircuitPython: nikdo nemá otevřený sériový port)
        nic nevypíše a logy nechá v paměti - jinak by se ztratily.

        Args:
            max_line (int|None): Maximální počet vypsaných řádků.
            force (bool): vypsat, i když PC není připojené.

        Returns:
            int: počet vypsaných záznamů.
        """
        if not (force or serial_connected()):
            return 0
        if self.dropped:
            print(f"[{self._ms():6d} ms|{'WARNING':7}] vynecháno {self.dropped} nejstarších "
                  f"záznamů (plná paměť logu, max_entries={self.max_entries})")
            self.dropped = 0
        count = len(self._entries) if max_line is None else min(max_line, len(self._entries))
        for i in range(count):
            print(self._format(self._entries[i]))
        del self._entries[:count]
        return count

    def wait_and_flush(self, on_wait=None, tick=None, poll_s=0.02, settle_s=0.5):
        """
        Konec jízdy bez kabelu: počká, až PC otevře sériový port, a vypíše
        všechny logy. Když je PC připojené (nebo nejsou žádné logy), vypíše hned.

        Během čekání je vypnuté automatické restartování po změně souborů na
        disku CIRCUITPY (supervisor.runtime.autoreload) - připojení kabelu
        by jinak mohlo program spustit znovu a logy smazat.

        Args:
            on_wait (callable|None): zavolá se jednou na začátku čekání
                (např. ukázat na displeji, že robot čeká na kabel).
            tick (callable|None): volá se v čekací smyčce (např. robot.update,
                aby dohrál bzučák a držel zastavené motory).
            poll_s (float): jak často kontrolovat připojení [s].
            settle_s (float): po připojení ještě počkat [s] - terminál se rozjede.

        Returns:
            int: počet vypsaných záznamů.
        """
        if (self._entries or self.dropped) and not serial_connected():
            runtime = getattr(supervisor, "runtime", None)
            autoreload = getattr(runtime, "autoreload", None)
            if autoreload is not None:
                runtime.autoreload = False
            try:
                if on_wait is not None:
                    on_wait()
                while not serial_connected():
                    if tick is not None:
                        tick()
                    time.sleep(poll_s)
                time.sleep(settle_s)
                return self.flush(force=True)
            finally:
                if autoreload is not None:
                    runtime.autoreload = autoreload
        return self.flush(force=True)

    def header(self, names):
        """
        Jména hodnot pro graf: ve výpisu řádek '#plot: a, b, c'.

        Args:
            names (str|list): "čas [s], PWM, rychlost [m/s]" nebo seznam jmen.
        """
        if not isinstance(names, str):
            names = ", ".join(names)
        self._store((self._ms(), _HEADER, names))

    def data(self, *values):
        """
        Jeden řádek naměřených hodnot pro graf: ve výpisu čísla oddělená čárkou
        (bez časové značky - cpy plot a cpy monitor je berou jako data).
        Ukládá se vždy, bez ohledu na úroveň logování.

        Příklad: log.data(t, pwm, f"{v:.3f}")
        """
        self._store((self._ms(), _DATA, values))

    def debug(self, text):
        """Zapíše ladicí zprávu."""
        self._log(LogLevelEnum.DEBUG, text)

    def info(self, text):
        """Zapíše informativní zprávu."""
        self._log(LogLevelEnum.INFO, text)

    def warning(self, text):
        """Zapíše varování."""
        self._log(LogLevelEnum.WARNING, text)

    def error(self, text):
        """Zapíše chybovou zprávu."""
        self._log(LogLevelEnum.ERROR, text)

    def exception(self, e):
        """Zapíše výjimku jako chybu."""
        self.error("Exception: " + str(e))


log = Log(level=LogLevelEnum.DEBUG)
