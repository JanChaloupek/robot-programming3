#!/usr/bin/env python3
# ============================================================
# deska.py - nastroj pro praci s deskami s MicroPythonem a CircuitPythonem
#
# Verze: viz SCRIPT_VERSION a SCRIPT_DATE v oddilu 1 (jen tam, at se nerozchazi)
#
# K CEMU TO JE
#   Jeden soubor, ktery umi nahrat program do desky, spustit ho,
#   otevrit konzoli (REPL), vypsat a smazat soubory, zobrazit graf
#   hodnot a zjistit, jake desky jsou pripojene. Funguje stejne ve
#   Windows, v Linuxu i v macOS (je to Python, ne PowerShell/bash).
#
# JAK SE TO SPOUSTI
#   Obvykle pres kratke spoustece v koreni projektu:
#       Windows (PowerShell):   .\mpy upload        .\cpy upload
#       Windows (cmd):          mpy upload          cpy upload
#       Linux / macOS:          ./mpy.sh upload     ./cpy.sh upload
#   Nebo primo (to dela i panel ve VS Code):
#       python .vscode/deska.py mpy upload
#       python .vscode/deska.py cpy upload
#   Spolecne prikazy:
#       python .vscode/deska.py devices   ... jake desky jsou pripojene
#       python .vscode/deska.py vscode    ... nastavi panel a Run on Save
#                                             v .vscode/settings.json
#
# DVE SADY PRIKAZU - PROC SE LISI
#   mpy = MicroPython (BBC micro:bit, Raspberry Pi Pico, Pico:ed v2)
#       Deska nema USB disk. Vsechno (kopirovani souboru, spusteni,
#       vypis) jde pres seriovou linku nastrojem mpremote. Jinak to
#       u MicroPythonu nejde.
#   cpy = CircuitPython (Pico:ed v1 a v2)
#       Deska se v pocitaci ukaze jako USB disk CIRCUITPY. Soubory se
#       proto kopiruji PRIMO NA DISK (stejne jako pri Ctrl+S v editoru)
#       a CircuitPython po zapisu sam znovu spusti code.py (autoreload).
#       Seriova linka se pouziva jen tam, kde to jinak nejde
#       (zastaveni programu, REPL, spusteni z RAM, restart, ...).
#
# OBSAH SOUBORU (hledej nadpisy "ODDIL")
#   ODDIL 1  Nastaveni a tabulky desek
#   ODDIL 2  Vypis na obrazovku (barvy, hlasky)
#   ODDIL 3  Hledani desek (USB disky, seriove porty)
#   ODDIL 4  Seriova konzole desky (REPL a raw REPL)
#   ODDIL 5  Soubory projektu (pravidla upload.toml) a stromovy vypis
#   ODDIL 6  Spolecne prikazy (devices, vscode, graf)
#   ODDIL 7  CircuitPython - prikazy cpy (a sim / test na PC pro cpy i mpy)
#   ODDIL 8  MicroPython - prikazy mpy
#   ODDIL 9  Napoveda, cteni parametru a hlavni funkce
#
# KDE CO HLEDAT (jmena funkci - hledej "def jmeno")
#   start programu, prikazy      main (oddil 9) -> cp_* (oddil 7), mp_* (oddil 8)
#   co se nahrava (upload.toml)  load_upload_rules, upload_check, project_walk (oddil 5)
#   nahravani na desku           cp_upload, cp_save, cp_setup (7); mp_upload, mp_setup (8)
#   zmenseni (minify)            minify_source, board_bytes (5); minify_cmd (8)
#   slouceni pro minify max      mp_merge_program, mp_max_unused (5)
#   simulace a testy na PC       pc_sim, pc_test, pc_sim_board (7)
#   pokryti kodu testy           pc_coverage_files, pc_coverage_start/_report, pc_open_browser (7)
#   pripojene desky, profil      collect_devices (6); mp_profile (8)
#   konzole (REPL), graf         terminal (4); run_plotter, data grafu PlotReader (6)
#   panel ve VS Code             cmd_vscode (6)
#   Testy: .vscode/tests/test_deska.py (prikazy) a test_deska_unit.py (ciste funkce).
#
# CO POTREBUJE
#   - Python 3.9 nebo novejsi (3.9 a 3.10 navic knihovnu tomli)
#   - mpremote   - komunikace s MicroPythonem, obsahuje i pyserial
#   - matplotlib - jen pro graf (plot)
#   - coverage   - jen pro pokryti kodu testy (test --coverage)
#   - circup     - jen pro cpy lib (setup ho neinstaluje)
#   Knihovny instaluje setup.bat / setup.sh do virtualniho prostredi
#   .venv v koreni projektu (jen pro tento projekt, systemovy Python
#   zustane cisty). Kdyz .venv existuje, deska.py se v nem sam spusti
#   znovu - prikazy proto staci psat s obycejnym "python" / "python3".
# ============================================================
import contextlib
import csv
import fnmatch
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

SCRIPT_NAME = "deska.py"
SCRIPT_VERSION = "2.14"
SCRIPT_DATE = "2026-12-01"


# ============================================================
# ODDIL 1  Nastaveni a tabulky desek
# ============================================================
HERE = Path(__file__).resolve().parent          # slozka .vscode
PROJECT = HERE.parent                            # koren projektu
UPLOAD_RULES = HERE / "upload.toml"              # co se nahrava na desku (CircuitPython i MicroPython)
OLD_RULE_FILES = (".ignoreCopy", "upload_config.txt")   # drivejsi pravidla, uz se nepouzivaji
# Slozky s knihovnami v projektu. Na desce jsou vsechny v jedne slozce /lib
# (tam je hleda CircuitPython i MicroPython): lib/ = spolecne knihovny,
# lib_cpy/ = jen CircuitPython, lib_mpy/ = jen MicroPython. Ktera slozka jde
# na kterou desku, urcuje upload.toml; stejne ji pouziva i simulace na PC.
LIB_DIRS = ("lib", "lib_cpy", "lib_mpy")
BOARD_LIB = "lib"
SETTINGS_FILE = HERE / "settings.json"           # nastaveni VS Code
ACTIVE_FILE = HERE / ".active_device.json"       # rucne zvolena aktivni deska (mpy/cpy select)

CP_ENTRY = "code.py"            # hlavni program CircuitPythonu
MP_ENTRY = "main.py"            # hlavni program MicroPythonu

DRIVE_LABEL = "CIRCUITPY"       # jmeno USB disku desky s CircuitPythonem
BOOT_LABEL = "RPI-RP2"          # jmeno disku RP2040 v rezimu bootloaderu (BOOTSEL)
BOOT_LABELS = (BOOT_LABEL, "RP2350")    # ... a RP2350 (Pico 2, Pico 2 W, Cytron MOTION 2350 Pro)
BOOT_TEXT = "RPI-RP2 / RP2350"          # pro hlasky
BAUD = 115200                   # u USB serioveho portu na rychlosti nezalezi

# Kazde USB zarizeni ma dve cisla: VID (vyrobce) a PID (vyrobek).
# Podle nich pozname, o jakou desku jde. Tabulka MicroPython desek je
# prevzata z puvodniho utils.ps1.
CP_DEVICES = [
    (0x2E8A, 0x1026, "ELECFREAKS Pico:ed (CircuitPython)"),
    (0x2E8A, 0x1096, "Cytron MOTION 2350 Pro (CircuitPython)"),
]
MP_DEVICES = [
    (0x2E8A, 0x000A, "ELECFREAKS Pico:ed (MicroPython)"),
    (0x2E8A, 0x0005, "Raspberry Pi Pico / Pico W (MicroPython)"),
    (0x303A, 0x1001, "ESP32-S2 (MicroPython)"),
    (0x303A, 0x1002, "ESP32-S3 (MicroPython)"),
    (0x303A, 0x1003, "ESP32-C3 (MicroPython)"),
    (0x303A, 0x1004, "ESP32-C6 (MicroPython)"),
    (0x303A, 0x1005, "ESP32-H2 (MicroPython)"),
    (0x2886, 0x0046, "Seeed XIAO RP2040 (MicroPython)"),
    (0x239A, 0x00F1, "Adafruit Feather RP2040 (MicroPython)"),
    (0x0D28, 0x0204, "BBC micro:bit (MicroPython)"),
]

# Co se na desku nikdy nenahraje (CircuitPython i MicroPython), at je
# v .vscode/upload.toml cokoliv. Navic se nikdy nenahravaji skryte polozky
# (.git, .vscode, .venv, ...) a predprelozene knihovny .mpy jine platformy
# (mpy_platform). Vse ostatni urcuje .vscode/upload.toml.
SKIP_DIRS = {"__pycache__"}
SKIP_FILES = ["*.pyc", "boot_out.txt"]
# Systemove polozky na disku CIRCUITPY - nevypisuji se a nemazou.
SYSTEM_ENTRIES = {"System Volume Information", ".fseventsd", ".Trashes", ".Trash-1000",
                  ".metadata_never_index", "boot_out.txt"}

# Prepinace pomoci promennych prostredi (nepovinne):
#   CPY_DEBUG=1        vypisuje vsechno, co jde po seriove lince
#   CIRCUITPY_PORT     port CircuitPython desky (jinak automaticky)
#   CIRCUITPY_PATH     disk CircuitPython desky (jinak automaticky)
#   MICROPYTHON_PORT   port MicroPython desky (jinak automaticky)
#   NO_COLOR=1         bez barev
DEBUG = bool(os.environ.get("CPY_DEBUG"))
IS_WIN = sys.platform == "win32"

# Zjistene verze hardwaru desek (Pico:ed v1 / v2) podle UID desky. Soubor je
# u uzivatele, ne v projektu: deska svou verzi nezmeni a pouziva se ve vice
# projektech (Windows: %LOCALAPPDATA%\deska, Linux/macOS: ~/.cache/deska).
HW_FILE = (Path(os.environ["LOCALAPPDATA"]) if IS_WIN and os.environ.get("LOCALAPPDATA")
           else Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")) / "deska" / "hw_desek.json"
PICOED_BOARD_ID = "elecfreaks_picoed"           # Board ID v boot_out.txt (v1 i v2 stejne)

# Nastaveni projektu, ktere patri do gitu (ucitel ho muze v sablone
# prednastavit): zatim jen zmenseni souboru pri nahravani - zvlast pro
# MicroPython a CircuitPython (prikazy mpy minify / cpy minify).
PROJECT_SETTINGS = HERE / "deska.json"
# Tyto soubory se nikdy nezmensuji: student je ladi a cisla radku
# v chybovych hlaskach musi sedet se zdrojakem.
NO_MINIFY = {"code.py", "main.py", "boot.py"}
# Urovne zmenseni (python-minifier), jeden prepinac: mpy|cpy minify off|simple|full
# - "simple" (jednoduche): odstrani komentare, dokumentacni retezce a mezery, jmena
#   necha - chybova hlaska porad rika, o jakou promennou jde.
# - "full" (plne): navic prejmenuje LOKALNI promenne (uvnitr funkci) na kratka
#   jmena a opakovane konstanty da do promenne. Bezpecne i pro vic souboru:
#   jmena, ktera vidi jine moduly (tridy, funkce, globalni promenne), zustanou.
# - "max" (nejvetsi, jen mpy): main.py a mistni moduly, ktere importuje, slouci
#   do jednoho main.py a prejmenuje v nem i tridy, funkce a globalni promenne
#   (mp_merge_program). Chybove hlasky pak ukazuji nesmyslna jmena i radky -
#   posledni zachrana, kdyz se program nevejde ani s "full".
# Namereno na cely_projekt + program: 19.2 kB -> simple 12.9 kB -> full 10.8 kB
# -> max 9.4 kB. Jmena ze seznamu "minify_keep" v deska.json se neprejmenuji
# nikdy; soubory ze seznamu "minify_exclude" se nezmensuji (ani neslucuji).
MINIFY_LEVELS = {
    "simple": dict(remove_literal_statements=True, rename_locals=False, rename_globals=False,
                   hoist_literals=False, remove_explicit_return_none=False),
    "full": dict(remove_literal_statements=True, rename_locals=True, rename_globals=False,
                 hoist_literals=True),
    "max": dict(remove_literal_statements=True, rename_locals=True, rename_globals=True,
                hoist_literals=True),
}
MINIFY_NAMES = {"simple": "jednoduche", "full": "plne", "max": "nejvetsi - slouceni do main.py"}
MINIFY_ONLY_MPY = {"max"}       # slucovani umi jen mpy upload (cpy zapisuje soubor po souboru)

# Virtualni prostredi projektu s knihovnami (vytvari ho setup.bat / setup.sh).
VENV_DIR = PROJECT / ".venv"
VENV_PY = VENV_DIR / ("Scripts/python.exe" if IS_WIN else "bin/python")
SETUP_HINT = "spust setup.bat (Windows) nebo ./setup.sh (Linux, macOS) - nainstaluje knihovny do .venv"
# Python pro nastroje spoustene jako samostatny proces (mpremote, circup).
# use_venv() ho prepne na Python z .venv.
TOOL_PY = sys.executable


def pip_cmd(name):
    """Prikaz pro rucni instalaci knihovny (do .venv, kdyz existuje)."""
    if VENV_PY.exists():
        py = r".venv\Scripts\python" if IS_WIN else ".venv/bin/python"
    else:
        py = "python" if IS_WIN else "python3"
    return f"{py} -m pip install {name}"


def missing_lib(name, what=""):
    """Chyba pro chybejici Python knihovnu - s radou, jak ji ziskat."""
    return CpyError(f"Chybi knihovna {name}{what}: {SETUP_HINT}\n"
                    f"       (rucne: {pip_cmd(name)})")


def _same_path(a, b):
    try:
        return Path(a).resolve() == Path(b).resolve()
    except OSError:
        return False


def use_venv():
    """Zpristupni knihovny z .venv projektu (mpremote, pyserial, matplotlib).
    Bez .venv nedela nic.

    Bezny pripad: .venv vzniklo ze stejneho Pythonu, jaky prave bezi - pak
    staci pridat jeho slozku site-packages do sys.path (rychle, zadny dalsi
    proces). Jinak (jiny Python nez ten, ze ktereho .venv vzniklo) se
    deska.py spusti znovu Pythonem z .venv."""
    global TOOL_PY
    if not VENV_PY.exists() or _same_path(sys.prefix, VENV_DIR):
        return                                  # bez .venv, nebo uz bezime v nem
    home = None
    with contextlib.suppress(OSError):
        for row in (VENV_DIR / "pyvenv.cfg").read_text(encoding="utf-8").splitlines():
            key, _, value = row.partition("=")
            if key.strip() == "home":
                home = value.strip()
    if IS_WIN:
        site_dir = VENV_DIR / "Lib" / "site-packages"
    else:
        site_dir = VENV_DIR / "lib" / f"python{sys.version_info[0]}.{sys.version_info[1]}" / "site-packages"
    base_exe = getattr(sys, "_base_executable", None) or sys.executable
    if home and site_dir.is_dir() and _same_path(home, Path(base_exe).parent):
        import site
        site.addsitedir(str(site_dir))
        TOOL_PY = str(VENV_PY)
        return
    names = ("python.exe",) if IS_WIN else ("python3", "python")
    if not home or not any((Path(home) / n).exists() for n in names):
        # Python, ze ktereho .venv vzniklo, uz neexistuje (odinstalovany,
        # aktualizovany) - .venv nejde spustit. Pokracuje se bez nej.
        print(f"Upozorneni: virtualni prostredi .venv nejde pouzit, {SETUP_HINT}.", file=sys.stderr)
        return
    run_in_venv()


def run_in_venv():
    """Spusti deska.py znovu Pythonem z .venv a skonci s jeho navratovym
    kodem. Kdyz .venv nejde spustit, pokracuje se bez nej."""
    if os.environ.get("DESKA_VENV"):
        return
    env = dict(os.environ, DESKA_VENV="1")  # pojistka proti zacykleni
    args = [str(VENV_PY), str(Path(__file__).resolve()), *sys.argv[1:]]
    if not IS_WIN:
        try:
            os.execve(args[0], args, env)   # nahradi tento proces
        except OSError:
            return                          # rozbite .venv - pokracuj bez nej
    try:
        child = subprocess.Popen(args, env=env)
    except OSError:
        return
    while True:                             # Ctrl+C patri detskemu procesu (REPL, graf)
        try:
            sys.exit(child.wait())
        except KeyboardInterrupt:
            continue


# ============================================================
# ODDIL 2  Vypis na obrazovku (barvy, hlasky)
# ============================================================
def _setup_console():
    """Pripravi konzoli: neznamy znak nezpusobi padek a ve Windows
    zapne barevne (ANSI) sekvence."""
    with contextlib.suppress(Exception):
        sys.stdout.reconfigure(errors="replace")
        sys.stderr.reconfigure(errors="replace")
    if IS_WIN:
        with contextlib.suppress(Exception):
            import ctypes
            k = ctypes.windll.kernel32
            for std in (-11, -12):                      # stdout, stderr
                h = k.GetStdHandle(std)
                mode = ctypes.c_uint32()
                if k.GetConsoleMode(h, ctypes.byref(mode)):
                    k.SetConsoleMode(h, mode.value | 0x0004)   # VT sekvence


_setup_console()
USE_COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
# Stejne barevne profily jako mely puvodni PowerShell skripty.
COLORS = {"info": "96", "error": "91", "file": "93", "dir": "95",
          "size": "90", "done": "92", "warn": "33"}


def col(text, kind):
    """Obarvi text (jen kdyz vystup jde do terminalu)."""
    if not USE_COLOR:
        return str(text)
    return f"\x1b[{COLORS[kind]}m{text}\x1b[0m"


def say(text="", kind=None):
    print(col(text, kind) if kind else text, flush=True)


def warn(text):
    print(col("POZOR", "warn") + ": " + text, flush=True)


def line(ch="-"):
    print(ch * 38, flush=True)


def write_raw(data):
    """Vypise bajty z desky tak, jak prisly (vcetne ceskych znaku v UTF-8)."""
    if data:
        sys.stdout.flush()
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()


def fmt_size(n):
    """Velikost citelne: B, kB, MB, GB."""
    for unit, size in (("GB", 1024 ** 3), ("MB", 1024 ** 2), ("kB", 1024)):
        if n >= size:
            return f"{n / size:.1f} {unit}"
    return f"{n} B"


class CpyError(Exception):
    """Ocekavana chyba (deska nenalezena, port obsazeny, ...).
    Hlavni funkce ji vypise jako 'ERROR: ...' bez dlouheho vypisu
    Pythonu a skonci s navratovym kodem 1."""


def stdin_is_console():
    """Je vstup opravdovy terminal, kde muze clovek psat?
    (Ve Windows hlasi isatty() True i pro zarizeni NUL, proto
    se navic overuje konzole pres GetConsoleMode.)"""
    if not sys.stdin or not sys.stdin.isatty():
        return False
    if IS_WIN:
        import ctypes
        import msvcrt
        mode = ctypes.c_uint32()
        return bool(ctypes.windll.kernel32.GetConsoleMode(
            msvcrt.get_osfhandle(sys.stdin.fileno()), ctypes.byref(mode)))
    return True


def confirm(question, opts):
    """Zepta se pred nevratnou akci. Volba --yes otazku preskoci."""
    if opts.has("yes"):
        return True
    if not stdin_is_console():
        raise CpyError("Potvrzeni vyzaduje interaktivni terminal (nebo pouzij volbu --yes).")
    try:
        ans = input(col(question, "warn") + " Napis 'ano' pro potvrzeni: ")
    except EOFError:
        ans = ""
    return ans.strip().lower() in ("ano", "a", "yes", "y")


class Steps:
    """Podrobny vypis po ocislovanych krocich.

    Pouzivaji ho prikazy, ktere student spousti z panelu nebo z Run on Save
    (upload, reset, repl, wipe, save), aby bylo videt, co se deje a KDE
    pripadne nastala chyba:

        Nahrani projektu na desku s MicroPythonem (09:22:58)
        --------------------------------------
        1) Co se nahrava
           soubor:      main.py (3003 B)
        2) Deska s MicroPythonem
           port:        COM4
        ...
        Hotovo: ...                      (nebo: ERROR: v kroku 2 - ... + rady)
    """

    def __init__(self, title):
        self.n = 0
        say(f"{title} ({time.strftime('%H:%M:%S')})")
        line()

    def head(self, text):
        """Zacatek dalsiho kroku."""
        self.n += 1
        say(f"{self.n}) {text}", "info")

    def info(self, label, value, kind=None):
        """Jeden udaj v kroku (zarovnany popisek a hodnota)."""
        value = str(value)
        say(f"   {label:<12} " + (col(value, kind) if kind else value))

    def fail(self, text, *tips):
        """Chyba v aktualnim kroku - ukonci prikaz s radami, co delat."""
        raise CpyError(f"v kroku {self.n} - {text}" + "".join(f"\n       - {t}" for t in tips))

    def done(self, text, kind="done"):
        """Zaverecna veta (uspech nebo ocekavany konec)."""
        line()
        say(text, kind)


@contextlib.contextmanager
def ctrl_c_to_child():
    """Behem interaktivniho programu (mpremote repl / run) nechame Ctrl+C
    jen jemu - jinak by Python tento skript ukoncil a REPL zabil."""
    old = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, old)


@contextlib.contextmanager
def ctrl_c_as_key():
    """Ve Windows behem konzole (REPL) bude Ctrl+C obycejna klavesa (znak 0x03),
    ne signal. Signal by jinak dostal i cmd.exe, ve kterem bezi mpy.cmd/cpy.cmd,
    a po konci REPLu by se ptal 'Terminate batch job (Y/N)?'.
    Znak 0x03 precte terminal (nas i mpremote) a posle ho do desky."""
    if not IS_WIN:
        yield
        return
    import ctypes
    k = ctypes.windll.kernel32
    h = k.GetStdHandle(-10)                         # stdin
    mode = ctypes.c_uint32()
    changed = bool(k.GetConsoleMode(h, ctypes.byref(mode))) and \
        bool(k.SetConsoleMode(h, mode.value & ~0x0001))   # bez ENABLE_PROCESSED_INPUT
    try:
        yield
    finally:
        if changed:
            k.SetConsoleMode(h, mode.value)


# ============================================================
# ODDIL 3  Hledani desek (USB disky, seriove porty)
# ============================================================
def find_drives(label):
    """Najde pripojene disky s danym jmenem (CIRCUITPY nebo RPI-RP2).
    Windows: projde pismena disku. macOS: /Volumes. Linux: /media, /run/media, /mnt."""
    if IS_WIN:
        return _win_drives(label)
    user = os.environ.get("USER", "")
    if sys.platform == "darwin":
        bases = [Path("/Volumes")]
    else:
        bases = [Path("/media") / user, Path("/run/media") / user, Path("/media"), Path("/mnt")]
    found = []
    for base in bases:
        with contextlib.suppress(OSError):
            for p in sorted(base.iterdir()):
                if (p.name == label or p.name.startswith(label + " ")) and p.is_dir() and p not in found:
                    found.append(p)
    return found


def _win_drives(label):
    """Windows: zjisti jmeno svazku u kazdeho mistniho disku. Sitove disky
    se preskakuji (jsou pomale), chybove okno 'vlozte disk' se potlaci."""
    import ctypes
    import string
    k = ctypes.windll.kernel32
    k.SetErrorMode(1)                                   # SEM_FAILCRITICALERRORS
    mask = k.GetLogicalDrives()
    found = []
    for i, letter in enumerate(string.ascii_uppercase):
        if not (mask >> i) & 1:
            continue
        root = f"{letter}:\\"
        if k.GetDriveTypeW(root) not in (2, 3):         # 2 = vymenny, 3 = pevny
            continue
        buf = ctypes.create_unicode_buffer(261)
        if k.GetVolumeInformationW(root, buf, 261, None, None, None, None, 0) \
                and buf.value.upper() == label:
            found.append(Path(root))
    return found


FILE_READ_ONLY_VOLUME = 0x00080000


def drive_read_only(drive):
    """Hlasi system disk jako jen pro cteni (deska ho poslala chraneny proti
    zapisu)? Nic nezapisuje - jen se zepta systemu. None = nejde zjistit.
    Windows: priznak svazku FILE_READ_ONLY_VOLUME, jinde statvfs ST_RDONLY."""
    if IS_WIN:
        import ctypes
        flags = ctypes.c_ulong(0)
        k = ctypes.windll.kernel32
        k.SetErrorMode(1)                               # SEM_FAILCRITICALERRORS
        root = str(drive).rstrip("\\/") + "\\"
        if not k.GetVolumeInformationW(root, None, 0, None, None, ctypes.byref(flags), None, 0):
            return None
        return bool(flags.value & FILE_READ_ONLY_VOLUME)
    try:
        return bool(os.statvfs(drive).f_flag & os.ST_RDONLY)
    except (OSError, AttributeError):
        return None


def find_boot_drives():
    """Disky desek v rezimu bootloaderu (BOOTSEL): RPI-RP2 (RP2040) i RP2350."""
    return [d for label in BOOT_LABELS for d in find_drives(label)]


# Rodiny cipu v souborech UF2 (pole familyID v kazdem bloku). RP2040 bere jen
# bloky RP2040, RP2350 bere bloky RP2350 a "absolute" (univerzalni mazaci
# firmware jich ma vic). Firmware pro jiny cip bootloader TISE ignoruje -
# deska pak "nic neudela" - proto se to kontroluje pred nahranim.
UF2_FAMILIES = {0xE48BFF56: "RP2040", 0xE48BFF57: "absolute", 0xE48BFF58: "data",
                0xE48BFF59: "RP2350", 0xE48BFF5A: "RP2350", 0xE48BFF5B: "RP2350"}


def uf2_chips(path):
    """Pro ktere cipy je soubor UF2: mnozina z {"RP2040", "RP2350"}.
    Neni UF2 -> None. Neznama rodina (jiny cip) -> prazdna mnozina."""
    import struct
    try:
        data = Path(path).read_bytes()
    except OSError:
        return None
    if len(data) < 512 or len(data) % 512:
        return None
    fams = set()
    for off in range(0, len(data), 512):
        m0, m1, flags = struct.unpack_from("<3I", data, off)
        if (m0, m1) != (0x0A324655, 0x9E5D5157) or struct.unpack_from("<I", data, off + 508)[0] != 0x0AB16F30:
            return None
        if flags & 0x2000:                          # blok ma rodinu cipu
            fams.add(UF2_FAMILIES.get(struct.unpack_from("<I", data, off + 28)[0], "?"))
    chips = set()
    if "RP2040" in fams:
        chips.add("RP2040")
    if "RP2350" in fams or "absolute" in fams:
        chips.add("RP2350")
    return chips


def boot_drive_chip(drive):
    """Cip desky v bootloaderu podle INFO_UF2.TXT na jejim disku (RP2040 / RP2350), nebo None."""
    try:
        text = (Path(drive) / "INFO_UF2.TXT").read_text(encoding="ascii", errors="replace")
    except OSError:
        return None
    return "RP2350" if "RP2350" in text else ("RP2040" if "RP2" in text else None)


def board_line_chip(line):
    """Cip podle radku z boot_out.txt ('... with rp2040' / '... with rp2350a'), nebo None."""
    low = (line or "").lower()
    return "RP2350" if "rp2350" in low else ("RP2040" if "rp2040" in low else None)


def check_uf2_for(uf2, chip):
    """Hodi CpyError, kdyz soubor neni UF2 nebo je pro jiny cip nez deska."""
    chips = uf2_chips(uf2)
    if chips is None:
        raise CpyError(f"'{uf2.name}' neni platny soubor UF2 (firmware pro RP2040 / RP2350).")
    if chip and chip not in chips:
        need = " ani ".join(sorted(chips)) or "jiny cip"
        raise CpyError(f"'{uf2.name}' je firmware pro {need}, ale deska ma cip {chip}. "
                       f"Bootloader by ho tise ignoroval.\n"
                       f"       Vyber soubor pro {chip} - prehled je ve firmware/README.md.")


def wait_for(fn, timeout, step=0.5):
    """Opakovane vola fn(), dokud nevrati neco pravdiveho (nebo vyprsi cas)."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        res = fn()
        if res:
            return res
        time.sleep(step)
    return None


def list_ports():
    """Seznam seriovych portu (z knihovny pyserial)."""
    try:
        from serial.tools import list_ports as lp
    except ImportError:
        return []
    return list(lp.comports())


def known_name(port, table):
    """Vrati jmeno desky z tabulky podle VID:PID portu (nebo None)."""
    for vid, pid, name in table:
        if port.vid == vid and port.pid == pid:
            return name
    return None


def is_micropython_port(p):
    if known_name(p, MP_DEVICES):
        return True
    text = f"{p.description or ''} {p.product or ''} {p.manufacturer or ''}".lower()
    return "micropython" in text


def vidpid(p):
    return f"{p.vid:04X}:{p.pid:04X}" if p.vid is not None else "----:----"


def read_boot_out(drive):
    """Precte boot_out.txt z disku CIRCUITPY: verzi firmwaru, ID desky a UID.
    UID je stejne jako seriove cislo USB portu - tak se disk spari s portem."""
    info = {"line": "", "board_id": "", "uid": ""}
    with contextlib.suppress(OSError):
        text = (drive / "boot_out.txt").read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        info["line"] = lines[0].strip() if lines else ""
        m = re.search(r"Board ID:\s*(\S+)", text)
        info["board_id"] = m.group(1) if m else ""
        m = re.search(r"UID:\s*([0-9A-Fa-f]+)", text)
        info["uid"] = m.group(1).upper() if m else ""
    return info


def ports_for_uid(uid, ports=None):
    """Porty, jejichz USB seriove cislo je stejne jako UID z boot_out.txt.
    Prvni z nich je konzole (REPL)."""
    ports = list_ports() if ports is None else ports
    same = [p for p in ports if uid and (p.serial_number or "").upper() == uid]
    same.sort(key=lambda p: (p.location or "", p.device))
    return same


def load_active_raw(platform):
    """Rucne zvolena deska (mpy / cpy) tak, jak je ulozena v .vscode/.active_device.json
    (disk, port nebo jmeno desky)."""
    if not ACTIVE_FILE.is_file():
        return None
    with contextlib.suppress(Exception):
        data = json.loads(ACTIVE_FILE.read_text(encoding="utf-8"))
        key = "mpy" if platform in ("mpy", "micropython") else "cpy"
        return data.get(key) or data.get("micropython" if key == "mpy" else "circuitpython")
    return None


def load_active_target(platform):
    """Rucne zvolena deska (mpy / cpy). Kdyz je ulozene jmeno desky (cpy/mpy name),
    vrati jeji aktualni disk nebo port - deska se najde podle UID, i kdyz
    dostala jine pismeno disku nebo jiny COM port."""
    target = load_active_raw(platform)
    key = "mpy" if platform in ("mpy", "micropython") else "cpy"
    return resolve_board_name(target, key) if target else target


def save_active_target(platform, target):
    """Zapise nebo smaze rucne zvolenou desku v .vscode/.active_device.json."""
    data = {}
    if ACTIVE_FILE.is_file():
        with contextlib.suppress(Exception):
            data = json.loads(ACTIVE_FILE.read_text(encoding="utf-8"))
    key = "mpy" if platform in ("mpy", "micropython") else "cpy"
    other_key = "micropython" if key == "mpy" else "circuitpython"
    if not target or str(target).lower() in ("auto", "none", "clear", "reset"):
        data.pop(key, None)
        data.pop(other_key, None)
    else:
        data[key] = str(target)
    with contextlib.suppress(Exception):
        if data:
            ACTIVE_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        elif ACTIVE_FILE.exists():
            ACTIVE_FILE.unlink()


def load_hw():
    """Vsechny zapamatovane verze hardwaru: {UID: {"board_id", "hw", "date"}}."""
    with contextlib.suppress(Exception):
        data = json.loads(HW_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    return {}


def hw_of(uid):
    """Zapamatovana verze hardwaru desky (napr. 'v2') podle UID, nebo None.
    UID je i seriove cislo USB portu, takze se najde bez otevreni portu -
    a plati i po prehrani desky na MicroPython (stejny cip = stejne UID)."""
    rec = load_hw().get(uid.upper()) if uid else None
    return rec.get("hw") if isinstance(rec, dict) else None


def save_hw(uid, board_id, hw):
    data = load_hw()
    data[uid.upper()] = {"board_id": board_id, "hw": hw, "date": time.strftime("%Y-%m-%d")}
    with contextlib.suppress(OSError):
        HW_FILE.parent.mkdir(parents=True, exist_ok=True)
        HW_FILE.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


# Jmena desek (cpy name / mpy name): {UID: jmeno} v NAMES_FILE u uzivatele
# (vedle HW_FILE). UID cipu je i seriove cislo USB portu, takze jmeno plati
# pro CircuitPython i MicroPython, po wipe i po prehrani firmwaru - ale jen
# na tomto PC. Jmeno se ukazuje v devices / panelu a da se pouzit v select.
NAMES_FILE = HW_FILE.parent / "jmena_desek.json"
BOARD_NAME_MAX = 24
_BOARD_NAME_RE = re.compile(r"^\w[\w .\-]*$")
_NOT_A_NAME_RE = re.compile(r"^(COM\d+|[A-Za-z]:\\?|/dev/.*|auto|none|clear|reset)$", re.IGNORECASE)


def load_names():
    with contextlib.suppress(Exception):
        data = json.loads(NAMES_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {str(k).upper(): str(v) for k, v in data.items() if v}
    return {}


def name_of(uid):
    """Jmeno desky podle UID, nebo None."""
    return load_names().get(uid.upper()) if uid else None


def uid_of_name(name):
    """UID desky s timto jmenem (bez ohledu na velka/mala pismena), nebo None."""
    if not name:
        return None
    want = str(name).strip().casefold()
    for uid, n in load_names().items():
        if n.casefold() == want:
            return uid
    return None


def check_board_name(name):
    """Overi jmeno desky; vrati ho bez okrajovych mezer, jinak CpyError."""
    name = (name or "").strip()
    if not name:
        raise CpyError("Chybi jmeno desky.")
    if len(name) > BOARD_NAME_MAX:
        raise CpyError(f"Jmeno desky muze mit nejvys {BOARD_NAME_MAX} znaku.")
    if not _BOARD_NAME_RE.match(name):
        raise CpyError("Jmeno desky: pismena, cislice, mezera, tecka, '-' a '_' (zacina pismenem nebo cislici).")
    if _NOT_A_NAME_RE.match(name):
        raise CpyError(f"'{name}' nejde pouzit jako jmeno desky - vypada jako port, disk nebo volba select.")
    return name


def save_name(uid, name):
    """Ulozi jmeno desky (None = smaze). Jmeno nesmi mit jina deska."""
    uid = uid.upper()
    data = load_names()
    if name:
        other = uid_of_name(name)
        if other and other != uid:
            raise CpyError(f"Jmeno '{name}' uz ma jina deska (UID {other}). "
                           "Nejdriv ho u ni zrus: name --clear (s vybranou tou deskou).")
        data[uid] = name
    else:
        data.pop(uid, None)
    try:
        NAMES_FILE.parent.mkdir(parents=True, exist_ok=True)
        NAMES_FILE.write_text(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                              encoding="utf-8")
    except OSError as e:
        raise CpyError(f"Jmeno se nepodarilo ulozit do {NAMES_FILE}: {e}")


def resolve_board_name(target, tool):
    """Jmeno desky -> jeji aktualni disk (cpy) nebo port. Neni to jmeno, nebo
    deska neni pripojena -> target beze zmeny (pak nic neodpovida)."""
    uid = uid_of_name(target)
    if not uid:
        return target
    if tool == "cpy":
        for d in find_drives(DRIVE_LABEL):
            if read_boot_out(d)["uid"].upper() == uid:
                return str(d)
    for p in list_ports():
        # jen port te platformy: deska s CircuitPythonem neni vyber pro mpy (a naopak)
        if (p.serial_number or "").upper() == uid and is_micropython_port(p) == (tool == "mpy"):
            return p.device
    return target


def with_board_name(name, uid):
    """Popis desky s jejim jmenem na zacatku: 'Robot1 - ELECFREAKS PICO:ED'."""
    label = name_of(uid)
    return f"{label} - {name}" if label else name


class Board:
    """Jedna deska s CircuitPythonem: jeji disk a seriovy port.
    Obe se hledaji az ve chvili, kdy je potreba (a jen jednou)."""

    def __init__(self, opts):
        self.opts = opts
        self._drive = None
        self._port = None

    # --- disk CIRCUITPY ---
    def drive_or_none(self):
        if self._drive:
            return self._drive
        if self.opts.drive:
            p = Path(self.opts.drive)
            if IS_WIN and re.fullmatch(r"[A-Za-z]:", self.opts.drive):
                p = Path(self.opts.drive + "\\")
            self._drive = p if p.is_dir() else None
            return self._drive
        drives = find_drives(DRIVE_LABEL)
        active = load_active_target("cpy")
        if active and drives:
            matched = [d for d in drives if str(d).rstrip("\\/").lower() == str(active).rstrip("\\/").lower()]
            if not matched:
                # Panel uklada u CircuitPythonu port (COMx): disk k nemu
                # najdeme podle UID z boot_out.txt (= seriove cislo portu)
                ports = list_ports()
                matched = [d for d in drives
                           if any(p.device.upper() == str(active).upper()
                                  for p in ports_for_uid(read_boot_out(d)["uid"], ports))]
            if matched:
                self._drive = matched[0]
                return self._drive
        if len(drives) > 1:
            warn("Pripojeno vic desek CIRCUITPY: " + ", ".join(str(d) for d in drives)
                 + f". Pouzivam {drives[0]} (jinou vyberes: cpy select <disk> nebo volbou --drive).")
        self._drive = drives[0] if drives else None
        return self._drive

    @property
    def drive(self):
        d = self.drive_or_none()
        if d:
            return d
        if self.opts.drive:
            raise CpyError(f"Zadany disk '{self.opts.drive}' neexistuje.")
        raise CpyError("Disk CIRCUITPY nenalezen.\n" + why_no_circuitpy())

    def boot_info(self):
        d = self.drive_or_none()
        return read_boot_out(d) if d else {"line": "", "board_id": "", "uid": ""}

    # --- seriovy port ---
    def port_or_none(self):
        """Najde port v tomto poradi: volba --port, parovani podle UID z
        boot_out.txt, tabulka VID:PID, popis zarizeni obsahujici 'CircuitPython'."""
        if self._port:
            return self._port
        if self.opts.port:
            self._port = self.opts.port
            return self._port
        ports = list_ports()
        active = load_active_target("cpy")
        if active and not self.opts.port:
            matched = [p for p in ports if p.device.upper() == str(active).upper()]
            if matched:
                self._port = matched[0].device
                return self._port
        uid = self.boot_info()["uid"]
        same = ports_for_uid(uid, ports)
        if same:
            self._port = same[0].device
            return self._port
        known = [p for p in ports if known_name(p, CP_DEVICES)]
        if not known:
            known = [p for p in ports if "circuitpython" in (p.description or "").lower()
                     or "circuitpython" in (p.product or "").lower()]
        if len(known) == 1:
            self._port = known[0].device
        elif len(known) > 1 and not uid:
            raise CpyError("Pripojeno vic desek s CircuitPythonem: "
                           + ", ".join(p.device for p in known) + ". Vyber jednu: cpy select <port> nebo volbou --port.")
        return self._port

    @property
    def port(self):
        p = self.port_or_none()
        if not p:
            raise CpyError("Seriovy port desky nenalezen. Je deska pripojena? (port lze zadat: --port COMx)")
        return p


def why_no_circuitpy():
    """Napovi, proc nebyl nalezen disk CIRCUITPY."""
    tips = []
    if find_boot_drives():
        tips.append("Deska je v rezimu bootloaderu (disk RPI-RP2 / RP2350): stiskni RESET, "
                    "nebo nahraj firmware: cpy flash <soubor.uf2>.")
    for p in list_ports():
        if is_micropython_port(p):
            tips.append(f"Na {p.device} je deska s MicroPythonem - na tu pouzij mpy.")
    tips.append("Je deska pripojena DATOVYM kabelem a je na ni CircuitPython?")
    return "\n".join("       - " + t for t in tips)


# ============================================================
# ODDIL 4  Seriova konzole desky (REPL a raw REPL)
# ============================================================
# Jak se s deskou "mluvi" po seriove lince (MicroPython i CircuitPython
# to maji stejne):
#   Ctrl+C (0x03)  prerusi bezici program
#   Ctrl+D (0x04)  v REPL: mekky restart (znovu spusti code.py / main.py)
#   Ctrl+A (0x01)  prepne do "raw REPL" - rezimu pro programy: posle se
#                  kod, Ctrl+D ho spusti, deska odpovi "OK", vystup programu,
#                  znak 0x04, chybovy vystup, znak 0x04 a vyzvu ">"
#   Ctrl+B (0x02)  zpet z raw REPL do normalniho REPL (vyzva ">>> ")
# CircuitPython navic posila sekvence ESC ] 0 ; ... ESC \  - meni jimi
# titulek terminalu. Do vystupu nepatri, proto je filtrujeme.
_OSC_RE = re.compile(rb"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")    # titulek terminalu
_CSI_RE = re.compile(rb"\x1b\[[0-9;?]*[A-Za-z]")              # pohyb kurzoru, mazani radku
# Osirely konec titulku: ESC \ bez ESC ] - zacatek titulku se ztratil (videno
# na Pico:ed s CircuitPython 9.2.7 u prvniho vystupu po otevreni portu, napr.
# "9.2.7 ESC \ #plot: ..." nebo jen "ESC \ #plot: ..."). Vse pred nim na radku
# je zbytek titulku - strip_title_tail to zahodi. _ESC_RE pak smaze jine
# samotne ESC; obe az po _OSC_RE a _CSI_RE, jinak by rozbily cele sekvence.
_ST = b"\x1b\\"
_ESC_RE = re.compile(rb"\x1b[@-Z\\^_]?")


def strip_title_tail(raw):
    """Radek bez zbytku titulku terminalu (vse do posledniho osireleho ESC \\)."""
    return raw.rpartition(_ST)[2] if _ST in raw else raw


def clean_line(raw):
    """Cely radek ze seriove linky (bytes bez \\n, cele titulky uz odfiltrovane
    OscFilter) -> text bez ridicich sekvenci a zbytku titulku, jak ho vidi
    clovek. Pouziva graf i zaznam monitoru."""
    raw = strip_title_tail(_CSI_RE.sub(b"", raw))
    return _ESC_RE.sub(b"", raw).decode("utf-8", "replace").rstrip("\r")


class OscFilter:
    """Odfiltruje sekvence pro titulek terminalu. Data chodi po kouscich,
    proto si nedokoncenou sekvenci podrzi do dalsiho volani."""

    def __init__(self):
        self.buf = b""

    def feed(self, data):
        data = _OSC_RE.sub(b"", self.buf + data)
        self.buf = b""
        i = data.rfind(b"\x1b]")                         # zacatek nedokoncene sekvence
        if i == -1 and data.endswith(b"\x1b"):
            i = len(data) - 1
        if i != -1 and len(data) - i < 256:
            self.buf, data = data[i:], data[:i]
        return data


class Repl:
    """Spojeni se seriovou konzoli desky (pouziva cpy; mpy ma mpremote)."""

    def __init__(self, port):
        try:
            import serial
        except ImportError:
            raise missing_lib("pyserial")
        try:
            self.ser = serial.Serial(port, BAUD, timeout=0.05, write_timeout=2)
        except (serial.SerialException, OSError) as e:
            raise CpyError(f"Port {port} nelze otevrit: {e}\n"
                           "       - neni otevreny REPL / Serial Monitor / graf v jinem okne?")
        self.port = port
        self.rx = bytearray()           # prijata a jeste nezpracovana data

    def close(self):
        with contextlib.suppress(Exception):
            self.ser.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # --- cteni a zapis ---
    def write(self, data):
        if DEBUG:
            sys.stderr.write(f"[tx] {data!r}\n")
        self.ser.write(data)

    def _fill(self):
        chunk = self.ser.read(self.ser.in_waiting or 1)
        if chunk:
            if DEBUG:
                sys.stderr.write(f"[rx] {chunk!r}\n")
            self.rx += chunk
        return chunk

    def _take(self, n=None):
        n = len(self.rx) if n is None else n
        data = bytes(self.rx[:n])
        del self.rx[:n]
        return data

    def read_until(self, marker, timeout):
        """Cte, dokud neprijde text 'marker'. Vraci (nalezeno, data)."""
        end = time.monotonic() + timeout
        while True:
            i = self.rx.find(marker)
            if i >= 0:
                return True, self._take(i + len(marker))
            if time.monotonic() > end:
                return False, self._take()
            self._fill()

    def read_for(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self._fill()
        return self._take()

    # --- stavy desky ---
    def interrupt(self):
        """Zastavi program a dostane desku do REPL (vyzva '>>> ').
        Postup: Ctrl+C (zastavit), Ctrl+B (z raw REPL ven, nebo 'stisk
        libovolne klavesy' po skonceni programu). Zkusi to az 3x."""
        self.ser.reset_input_buffer()
        self.rx.clear()
        got = b""
        for attempt in range(3):
            self.write(b"\r\x03")
            time.sleep(0.1)
            self.write(b"\x03")
            got += self.read_for(0.4)
            self.write(b"\x02")
            ok, data = self.read_until(b">>> ", 2 + attempt)
            got += data
            if ok:
                got += self.read_for(0.15)      # dalsi vyzvy, ktere jeste dobehly
                return got
        raise CpyError("Deska neodpovida v REPL (zkus odpojit a pripojit USB kabel).")

    def soft_reload(self):
        """Z REPL znovu spusti code.py (Ctrl+D)."""
        self.write(b"\x04")
        ok, _ = self.read_until(b"soft reboot", 3)
        return ok

    def enter_raw(self):
        self.write(b"\x01")
        ok, _ = self.read_until(b"raw REPL; CTRL-B to exit\r\n>", 3)
        if not ok:
            raise CpyError("Deska nepresla do raw REPL.")

    def exit_raw(self):
        self.write(b"\x02")
        self.read_until(b">>> ", 2)

    def raw_send(self, code):
        """Posle kod v raw REPL (po 256 bajtech, aby deska stihala) a spusti ho."""
        data = code.encode("utf-8")
        for i in range(0, len(data), 256):
            self.write(data[i:i + 256])
            time.sleep(0.01)
        self.write(b"\x04")
        ok, _ = self.read_until(b"OK", 3)
        if not ok:
            raise CpyError("Deska neprijala kod v raw REPL.")

    def raw_section(self, on_data=None, timeout=10.0):
        """Cte vystup az po znak 0x04 (konec stdout nebo stderr).
        on_data dostava data prubezne (pro zive vypisovani)."""
        out = bytearray()
        end = None if timeout is None else time.monotonic() + timeout
        while True:
            i = self.rx.find(b"\x04")
            part = self._take(i if i >= 0 else None)
            if i >= 0:
                del self.rx[:1]
            if part:
                out += part
                if on_data:
                    on_data(part)
            if i >= 0:
                return bytes(out)
            if end is not None and time.monotonic() > end:
                raise CpyError("Deska neodpovedela vcas.")
            self._fill()

    def raw_collect(self, on_out=None, timeout=10.0):
        out = self.raw_section(on_out, timeout)
        err = self.raw_section(None, 10.0 if timeout is None else timeout)
        self.read_until(b">", 1)
        return out, err

    def run_snippet(self, code, timeout=10.0):
        """Spusti kratky kod v raw REPL a vrati jeho vystup jako text."""
        self.enter_raw()
        try:
            self.raw_send(code)
            out, err = self.raw_collect(None, timeout)
        finally:
            self.exit_raw()
        if err.strip():
            raise CpyError("Chyba na desce:\n" + err.decode("utf-8", "replace").strip())
        return out.decode("utf-8", "replace")

    def fire_and_forget(self, code):
        """Spusti kod, po kterem se deska restartuje (spojeni zanikne)."""
        self.enter_raw()
        self.write(code.encode("utf-8") + b"\x04")
        with contextlib.suppress(Exception):
            self.read_for(0.5)
        self.close()


# Pico:ed v1 a v2 maji stejne USB VID:PID i stejny firmware (Board ID
# elecfreaks_picoed). Lisi se zapojenim pinu GP0 / GP1: v2 na nich ma vnitrni
# sbernici I2C displeje s vnejsimi pull-up rezistory, v1 ma na GP0 bzucak.
# Test: pin jako vstup s vnitrnim pull-down - s vnejsim pull-upem precte 1,
# bez nej 0. Nic se neposila ani nevysila a bzucak mlci. (Overeno na 2x v2
# a 1x v1, shodne se skenem I2C: v2 ma displej 0x74 na GP0/GP1, v1 na P19/P20.)
PICOED_HW_SNIPPET = """
import digitalio, microcontroller, time
def _pu(pin):
    p = digitalio.DigitalInOut(pin)
    p.switch_to_input(pull=digitalio.Pull.DOWN)
    time.sleep(0.001)
    v = p.value
    p.deinit()
    return v
print("PICOED_HW", "v2" if _pu(microcontroller.pin.GPIO0) and _pu(microcontroller.pin.GPIO1) else "v1")
"""


def picoed_hw_learn(repl, info):
    """Zjisti verzi hardwaru Pico:ed, kdyz jeste neni zapamatovana. Deska uz
    musi cekat v REPL (program zastaveny). info = read_boot_out().
    Vraci (verze, "zapamatovana" | "zjistena") nebo (None, None)."""
    if info.get("board_id") != PICOED_BOARD_ID or not info.get("uid"):
        return None, None
    known = hw_of(info["uid"])
    if known:
        return known, "zapamatovana"
    try:
        out = repl.run_snippet(PICOED_HW_SNIPPET)
    except CpyError:
        return None, None
    m = re.search(r"PICOED_HW (v[12])", out)
    if not m:
        return None, None
    save_hw(info["uid"], info["board_id"], m.group(1))
    return m.group(1), "zjistena"


def terminal(ser):
    """Jednoduchy terminal: co prijde z desky, vypise; co napises, posle.
    Konec: Ctrl+].  Ctrl+C se posila do desky (prerusi program)."""
    stop = threading.Event()
    lost = []
    flt = OscFilter()
    WIN_KEYS = {"H": b"\x1b[A", "P": b"\x1b[B", "M": b"\x1b[C", "K": b"\x1b[D",
                "G": b"\x1b[H", "O": b"\x1b[F", "S": b"\x1b[3~"}     # sipky, Home, End, Del

    def reader():
        while not stop.is_set():
            try:
                data = ser.read(ser.in_waiting or 1)
            except Exception as e:              # noqa: BLE001 - odpojena deska
                lost.append(e)
                stop.set()
                break
            write_raw(flt.feed(data))

    t = threading.Thread(target=reader, daemon=True)
    t.start()
    try:
        with ctrl_c_as_key():
            if IS_WIN:
                import msvcrt
                while not stop.is_set():
                    try:
                        if not msvcrt.kbhit():
                            time.sleep(0.01)
                            continue
                        ch = msvcrt.getwch()
                    except KeyboardInterrupt:
                        ser.write(b"\x03")
                        continue
                    if ch == "\x1d":                # Ctrl+]
                        break
                    if ch in ("\x00", "\xe0"):      # specialni klavesa (sipka, ...)
                        seq = WIN_KEYS.get(msvcrt.getwch())
                        if seq:
                            ser.write(seq)
                        continue
                    ser.write(ch.encode("utf-8"))
            else:
                import select
                import termios
                import tty
                fd = sys.stdin.fileno()
                old = termios.tcgetattr(fd)
                tty.setraw(fd)
                try:
                    while not stop.is_set():
                        r, _, _ = select.select([fd], [], [], 0.05)
                        if r:
                            data = os.read(fd, 64)
                            if b"\x1d" in data:
                                break
                            ser.write(data)
                finally:
                    termios.tcsetattr(fd, termios.TCSADRAIN, old)
    finally:
        stop.set()
        t.join(0.5)
    if lost:
        raise CpyError(f"Spojeni s deskou bylo preruseno: {lost[0]}")


# ============================================================
# ODDIL 5  Soubory projektu (pravidla .vscode/upload.toml) a stromovy vypis
# ============================================================
# Co se nahrava na desku, urcuje .vscode/upload.toml (stejne pro cpy upload,
# Run on Save i mpy upload). Soubor se nahraje, kdyz je POVOLENY (sedi na nej
# nektera maska z "enable") a neni ZAKAZANY (nesedi na nej zadna maska
# z "disable"). Zakaz vyhrava vzdy, na poradi radku nezalezi. Ctou se jen
# sekce, ktere plati pro danou desku (RULE_SECTIONS).
# Masky:
#   main.py, *.md   jmeno souboru kdekoliv v projektu (maska bez lomitka)
#   /main.py, /*    od korene projektu - kazda maska s lomitkem se pocita
#   lib/x.py        od korene; /* = soubory v koreni (slozky ne)
#   lib/, docs/     slozka i se vsim uvnitr: slozka je maska s / na konci
#   * a ?           cokoliv / jeden znak v jedne casti cesty, ** = pres slozky
RULE_SECTIONS = {
    "cpy": ("all", "circuitpython"),
    "pico": ("all", "micropython", "micropython.pico"),
    "microbit": ("all", "micropython", "micropython.microbit"),
    "mpy": ("all", "micropython"),              # jina deska s MicroPythonem (ESP32, ...)
}
PROFILE_NAMES = {"cpy": "CircuitPython", "pico": "MicroPython - Raspberry Pi Pico / Pico:ed",
                 "microbit": "MicroPython - BBC micro:bit", "mpy": "MicroPython - jina deska"}
RULE_KEYS = ("enable", "disable")
RULES_HELP = 'masky pis v uvozovkach a oddeluj carkou, napr.: disable = ["docs/", "*.md"]'
_RULES = {}
_MASKS = {}


def rules_rel():
    return UPLOAD_RULES.relative_to(PROJECT).as_posix()


def rule_sections_text(profile):
    return " + ".join(f"[{s}]" for s in RULE_SECTIONS[profile])


def load_upload_rules():
    """Nacte .vscode/upload.toml -> {"all": {"enable": [...], "disable": [...]}, ...}.
    Sekce [micropython.microbit] je v TOML vnorena tabulka, tady ma klic
    "micropython.microbit". Chyby v souboru hlasi srozumitelne."""
    if "rules" in _RULES:
        return _RULES["rules"]
    rel = rules_rel()
    for old in OLD_RULE_FILES:
        if (HERE / old).exists():
            warn(f".vscode/{old} se uz nepouziva - co se nahrava, urcuje {rel}. Soubor muzes smazat.")
    if not UPLOAD_RULES.is_file():
        raise CpyError(f"Chybi soubor s pravidly nahravani {rel}.\n"
                       "       - zkopiruj ho ze sablony projektu (vsc_init_circuitPythonProject)")
    try:
        import tomllib
    except ImportError:                         # Python 3.9 a 3.10
        try:
            import tomli as tomllib
        except ImportError:
            raise missing_lib("tomli", f" (cteni {rel} na Pythonu starsim nez 3.11)") from None
    try:
        data = tomllib.loads(UPLOAD_RULES.read_text(encoding="utf-8-sig"))
    except tomllib.TOMLDecodeError as e:
        raise CpyError(f"{rel}: chyba v zapisu - {e}.\n       - {RULES_HELP}") from None
    known = {s for secs in RULE_SECTIONS.values() for s in secs}
    rules = {}

    def take(name, table):
        if name not in known:
            raise CpyError(f"{rel}: neznama sekce [{name}]. Zname sekce: "
                           + ", ".join(f"[{s}]" for s in sorted(known)) + ".")
        sec = {}
        for key, val in table.items():
            if isinstance(val, dict):
                take(f"{name}.{key}", val)
                continue
            if key not in RULE_KEYS:
                raise CpyError(f"{rel}: v sekci [{name}] je neznamy klic '{key}' (zname: enable, disable).")
            vals = [val] if isinstance(val, str) else val
            if not isinstance(vals, list) or not all(isinstance(v, str) for v in vals):
                raise CpyError(f"{rel}: [{name}] {key} musi byt seznam masek.\n       - {RULES_HELP}")
            sec[key] = [v.strip().replace("\\", "/") for v in vals if v.strip().strip("/")]
        rules[name] = sec

    for name, table in data.items():
        if not isinstance(table, dict):
            raise CpyError(f"{rel}: '{name} = ...' neni v zadne sekci - pravidla patri pod [all], "
                           "[circuitpython], [micropython], ...")
        take(name, table)
    _RULES["rules"] = rules
    return rules


def _mask(mask):
    """Rozebere masku: {file: regex pro cestu souboru, dir: regex pro slozku
    (jen u masky s / na konci), segs: casti cesty, anchored, is_dir}."""
    info = _MASKS.get(mask)
    if info is None:
        is_dir = mask.endswith("/")
        anchored = "/" in mask
        body = mask.strip("/")
        out, i = [], 0
        while i < len(body):
            if body.startswith("**/", i):
                out.append("(?:[^/]+/)*")
                i += 3
            elif body.startswith("**", i):
                out.append(".*")
                i += 2
            elif body[i] == "*":
                out.append("[^/]*")
                i += 1
            elif body[i] == "?":
                out.append("[^/]")
                i += 1
            else:
                out.append(re.escape(body[i]))
                i += 1
        core = ("" if anchored else "(?:[^/]+/)*") + "".join(out)
        info = {"file": re.compile(core + ("/.+" if is_dir else ""), re.IGNORECASE),
                "dir": re.compile(core, re.IGNORECASE) if is_dir else None,
                "segs": body.split("/"), "anchored": anchored, "is_dir": is_dir}
        _MASKS[mask] = info
    return info


def mask_match(mask, rel):
    """Sedi maska na soubor rel (cesta od korene projektu s '/')?"""
    return bool(_mask(mask)["file"].fullmatch(rel))


def _mask_covers_dir(mask, rel_dir):
    """Zakazuje maska celou slozku (maska slozky, ktera na ni sedi)?"""
    rx = _mask(mask)["dir"]
    return bool(rx and rx.fullmatch(rel_dir))


def _mask_may_enable(mask, rel_dir):
    """Muze maska povolit nejaky soubor uvnitr slozky rel_dir? (Kdyz zadna
    maska nemuze, do slozky se vubec nechodi - napr. pc/, docs/.)"""
    m = _mask(mask)
    if not m["anchored"]:
        return True
    segs, dsegs = m["segs"], rel_dir.split("/")
    for i, ds in enumerate(dsegs):
        if i >= len(segs):
            return m["is_dir"]
        if segs[i] == "**" or "**" in segs[i]:
            return True
        if not fnmatch.fnmatchcase(ds.lower(), segs[i].lower()):
            return False
    return len(segs) > len(dsegs) or m["is_dir"]


def mpy_platform(path):
    """Pro koho je predprelozena knihovna .mpy: "cpy" (CircuitPython, soubor
    zacina pismenem C), "mpy" (MicroPython, pismeno M), nebo None."""
    try:
        with open(path, "rb") as f:
            head = f.read(1)
    except OSError:
        return None
    return {b"C": "cpy", b"M": "mpy"}.get(head)


def _always_skip(rel, is_dir=False):
    """Pevne pojistky (plati vzdy, pravidla je neprebiji). Vraci duvod nebo None."""
    parts = rel.split("/")
    for part in parts:
        if part.startswith("."):
            return "vzdy vynechano - skryta polozka"
        if part in SKIP_DIRS:
            return f"vzdy vynechano - {part}"
    if not is_dir and any(fnmatch.fnmatch(parts[-1], s) for s in SKIP_FILES):
        return f"vzdy vynechano - {parts[-1]}"
    return None


def upload_check(rel, profile):
    """Nahraje se soubor rel (cesta od korene projektu s '/') na desku
    s profilem profile? Vraci (True/False, duvod)."""
    why = _always_skip(rel)
    if why:
        return False, why
    if rel.lower().endswith(".mpy"):
        if profile == "microbit":
            return False, "vzdy vynechano - micro:bit predprelozene knihovny .mpy neumi"
        plat = mpy_platform(PROJECT / rel)
        if plat and plat != ("cpy" if profile == "cpy" else "mpy"):
            return False, "vzdy vynechano - .mpy pro " + ("CircuitPython" if plat == "cpy" else "MicroPython")
    rules = load_upload_rules()
    secs = RULE_SECTIONS[profile]
    for sec in secs:
        for m in rules.get(sec, {}).get("disable", []):
            if mask_match(m, rel):
                return False, f'disable "{m}" v [{sec}]'
    for sec in secs:
        for m in rules.get(sec, {}).get("enable", []):
            if mask_match(m, rel):
                return True, f'enable "{m}" v [{sec}]'
    return False, "nepovoleno - nesedi na nej zadna maska enable"


def upload_dir_check(rel_dir, profile):
    """Ma smysl prochazet slozku rel_dir? Vraci (True/False, duvod)."""
    why = _always_skip(rel_dir, is_dir=True)
    if why:
        return False, why
    rules = load_upload_rules()
    secs = RULE_SECTIONS[profile]
    for sec in secs:
        for m in rules.get(sec, {}).get("disable", []):
            if _mask_covers_dir(m, rel_dir):
                return False, f'disable "{m}" v [{sec}]'
    if not any(_mask_may_enable(m, rel_dir) for sec in secs for m in rules.get(sec, {}).get("enable", [])):
        return False, "nepovoleno - slozku nepovoluje zadna maska enable"
    return True, ""


def project_walk(profile):
    """Projde projekt podle pravidel pro desku s profilem profile.
    Vraci (soubory k nahrani, vynechane [(cesta, duvod)]). Cele vynechane
    slozky jsou ve vynechanych jednou (s '/' na konci). Poradi souboru:
    knihovny, ostatni soubory, hlavni program (code.py / main.py) nakonec -
    aby se program spustil az se vsim, co potrebuje."""
    files, skipped = [], []
    for root, dirs, names in os.walk(PROJECT):
        rel_root = Path(root).relative_to(PROJECT).as_posix()
        rel_root = "" if rel_root == "." else rel_root + "/"
        keep = []
        for d in sorted(dirs, key=str.lower):
            ok, why = upload_dir_check(rel_root + d, profile)
            if ok:
                keep.append(d)
            else:
                skipped.append((rel_root + d + "/", why))
        dirs[:] = keep
        for n in sorted(names, key=str.lower):
            ok, why = upload_check(rel_root + n, profile)
            if ok:
                files.append(rel_root + n)
            else:
                skipped.append((rel_root + n, why))
    entry = CP_ENTRY if profile == "cpy" else MP_ENTRY
    files.sort(key=lambda r: (r == entry, r.split("/")[0] not in LIB_DIRS, r.lower()))
    return files, skipped


def project_files(profile="cpy"):
    """Soubory projektu, ktere patri na desku (relativni cesty s '/')."""
    return project_walk(profile)[0]


def board_path(rel):
    """Kam soubor projektu patri na desce: lib_cpy/x.py a lib_mpy/x.py jdou
    do lib/x.py (na desce je jen jedna slozka s knihovnami), ostatni beze zmeny."""
    parts = rel.split("/")
    if len(parts) > 1 and parts[0] in LIB_DIRS:
        return "/".join([BOARD_LIB] + parts[1:])
    return rel


def board_layout(files, profile):
    """Cesty na desce pro soubory projektu a problemy: dva soubory se stejnou
    cestou na desce (lib/x.py a lib_mpy/x.py) a na micro:bitu cokoliv ve
    slozce (micro:bit slozky nema). Vraci ({rel: cesta na desce}, [problemy])."""
    out, by_dst, problems = {}, {}, []
    for rel in files:
        dst = board_path(rel)
        key = dst.lower()
        if key in by_dst:
            problems.append(f"{by_dst[key]} a {rel} by na desce byly pod stejnym jmenem {dst}")
        else:
            by_dst[key] = rel
        out[rel] = dst
    if profile == "microbit":
        for d in sorted({rel.split("/")[0] + "/" for rel, dst in out.items() if "/" in dst}):
            problems.append(f"{d} - micro:bit nema slozky, na desku muzou jen soubory z korene projektu "
                            f"(vyrad ji v {rules_rel()}, sekce [micropython.microbit])")
    return out, problems


def profile_lib_dirs(profile):
    """Slozky s knihovnami, ktere jdou na desku s profilem profile (podle
    upload.toml) - stejne je pouziva simulace na PC (sys.path)."""
    return [d for d in LIB_DIRS if (PROJECT / d).is_dir() and upload_dir_check(d, profile)[0]]


# BOM (Byte Order Mark) jsou 3 neviditelne bajty na zacatku souboru, ktere
# nekdy prida Poznamkovy blok nebo PowerShell ("UTF-8 with BOM"). MicroPython
# ani CircuitPython je neznaji a program spadne hned na 1. radku chybou
#     NameError: name '\ufeff' is not defined
# Ve VS Code se kodovani prepne vpravo dole v liste: klik na "UTF-8 with BOM"
# -> "Save with Encoding" -> "UTF-8".
UTF8_BOM = b"\xef\xbb\xbf"
BOM_HELP = ("ve VS Code klikni vpravo dole na 'UTF-8 with BOM' -> "
            "'Save with Encoding' -> 'UTF-8'")


def has_bom(path):
    try:
        with open(path, "rb") as f:
            return path.suffix.lower() == ".py" and f.read(3) == UTF8_BOM
    except OSError:
        return False


def load_project_settings():
    """Nastaveni projektu z .vscode/deska.json (napr. {"minify": {"mpy": true}})."""
    with contextlib.suppress(Exception):
        data = json.loads(PROJECT_SETTINGS.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict):
            return data
    return {}


def minify_enabled(tool):
    """Uroven zmenseni pro tento nastroj (mpy / cpy): "simple", "full", nebo ""
    (vypnuto). Zapis true nebo "on" znamena "simple"."""
    value = load_project_settings().get("minify", {}).get(tool)
    if value is True or value == "on":
        return "simple"
    return value if value in MINIFY_LEVELS else ""


def minify_keep():
    """Jmena, ktera se pri zmenseni nikdy neprejmenuji (deska.json: minify_keep)."""
    names = load_project_settings().get("minify_keep", [])
    return [n for n in names if isinstance(n, str) and n.isidentifier()] if isinstance(names, list) else []


def minify_exclude():
    """Soubory, ktere se nezmensuji (deska.json: minify_exclude) - napr. knihovna,
    ve ktere prave hledas chybu. Masky jako v upload.toml: 'robot.py' (jmeno
    kdekoliv), 'lib/motor.py' (cesta v projektu), 'lib/*.py', 'lib_mpy/'."""
    pats = load_project_settings().get("minify_exclude", [])
    return [p for p in pats if isinstance(p, str) and p.strip()] if isinstance(pats, list) else []


def minify_excluded(src):
    """Je soubor vyrazeny ze zmenseni (NO_MINIFY nebo minify_exclude)?"""
    if src.name in NO_MINIFY:
        return True
    try:
        rel = src.resolve().relative_to(PROJECT.resolve()).as_posix()
    except ValueError:
        rel = src.name
    masks = [p.replace("\\", "/").removeprefix("./") for p in minify_exclude()]
    return any(mask_match(m, rel) for m in masks if m.strip("/"))


def save_project_settings(data):
    PROJECT_SETTINGS.write_text(json.dumps(data, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")


def save_minify(tool, level):
    data = load_project_settings()
    data.setdefault("minify", {})[tool] = level if level in MINIFY_LEVELS else False
    save_project_settings(data)


def should_minify(src, tool):
    return src.suffix.lower() == ".py" and not minify_excluded(src) and bool(minify_enabled(tool))


_MINIFIED = {}          # vysledky v ramci jednoho spusteni (soubor se porovnava i kopiruje)
_MINIFY_FAILED = set()


# Neukonceny konflikt z gitu (po merge / pull): git do souboru vlozi radky
# '<<<<<<< HEAD', '=======' a '>>>>>>> vetev'. Takovy soubor nejde spustit.
GIT_CONFLICT_RE = re.compile(r"^(<{7}|>{7})(?: |$)", re.M)
GIT_CONFLICT_TIPS = (
    "otevri soubor ve VS Code: nad kazdym konfliktem vyber Accept Current Change (tva verze), "
    "Accept Incoming Change (druha verze) nebo Accept Both Changes",
    "zkontroluj, ze v souboru nezustal zadny radek <<<<<<<, ======= ani >>>>>>>, a uloz ho",
    "pak konflikt dokonci v gitu: Source Control -> + (stage) -> Commit",
)


def git_conflict_line(path):
    """Cislo prvniho radku se znackou konfliktu z gitu, nebo None."""
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return None
    m = GIT_CONFLICT_RE.search(text)
    return text.count("\n", 0, m.start()) + 1 if m else None


def git_conflict_step(st, files):
    """Krok 1 nahravani: soubor .py s neukoncenym konfliktem z gitu nema smysl
    nahravat (na desce skonci chybou) - zastavi s vysvetlenim, co delat."""
    bad = [(f, n) for f in files if f.suffix.lower() == ".py" for n in [git_conflict_line(f)] if n]
    if bad:
        where = ", ".join(f"{f.relative_to(PROJECT).as_posix()} (radek {n})" for f, n in bad)
        st.fail(f"neukonceny konflikt z gitu: {where}.", *GIT_CONFLICT_TIPS)


def py_syntax_text(path, text, e):
    """Srozumitelny popis chyby v syntaxi souboru (SyntaxError e)."""
    rel = path.relative_to(PROJECT).as_posix() if path.is_relative_to(PROJECT) else path.name
    m = GIT_CONFLICT_RE.search(text)
    if m:
        return f"{rel}: na radku {text.count(chr(10), 0, m.start()) + 1} je neukonceny konflikt z gitu."
    return f"{rel}:{e.lineno}: chyba v syntaxi ({e.msg})."


def minify_source(data, name, level="simple"):
    """Zmensi zdrojak Pythonu (MINIFY_LEVELS[level]). Kdyz to nejde (napr.
    chyba v syntaxi), vrati puvodni obsah a jednou na to upozorni."""
    keep = minify_keep()
    key = (name, data, level, tuple(keep))
    if key in _MINIFIED:
        return _MINIFIED[key]
    try:
        import python_minifier
    except ImportError:
        raise missing_lib("python-minifier", " (pro zmenseni souboru, vypnuti: minify off)") from None
    try:
        out = python_minifier.minify(data.decode("utf-8"), filename=name, preserve_locals=keep,
                                     preserve_globals=keep, **MINIFY_LEVELS[level]).encode("utf-8")
    except Exception as e:                      # noqa: BLE001 - chyba v souboru studenta
        if name not in _MINIFY_FAILED:
            _MINIFY_FAILED.add(name)
            warn(f"{name} nejde zmensit ({type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}) "
                 "- nahravam ho beze zmeny.")
        out = data
    _MINIFIED[key] = out
    return out


def board_bytes(src, tool="cpy"):
    """Obsah souboru tak, jak patri na desku: u .py bez BOM, a kdyz je pro
    tento nastroj zapnute zmenseni (minify simple / full), tak zmenseny."""
    data = src.read_bytes()
    if src.suffix.lower() == ".py" and data.startswith(UTF8_BOM):
        data = data[len(UTF8_BOM):]
    if should_minify(src, tool):
        level = minify_enabled(tool)
        # jednotlivy soubor nikdy s prejmenovanim globalnich jmen - to jde
        # jen ve sloucenem main.py (mp_merge_program), jinak by se rozbily importy
        data = minify_source(data, src.name, "full" if level == "max" else level)
    return data


def mp_merge_program(main_file, files):
    """Slouci main_file a mistni moduly, ktere importuje (i neprimo), do
    jednoho zdrojaku (uroven minify max). Mistni modul = soubor <jmeno>.py
    z files (soubory, ktere jdou na desku), ktery je na desce v koreni nebo
    primo v lib/ a neni vyrazeny (minify_exclude). Kdyz je stejne jmeno
    v koreni i v knihovnach, plati koren (jako na desce).
    Vraci (zdrojak, seznam sloucenych souboru). Kdyz slucovat nejde, vyhodi
    CpyError s vysvetlenim (a co s tim)."""
    import ast
    modules = {}
    cands = []
    for f in files:
        rel = f.resolve().relative_to(PROJECT.resolve()).as_posix()
        dst = board_path(rel)
        if f.suffix.lower() == ".py" and (dst.count("/") == 0 or (dst.count("/") == 1
                                                                 and dst.startswith(BOARD_LIB + "/"))):
            cands.append((dst.count("/"), dst.lower(), f))
    for _depth, _dst, f in sorted(cands):
        if f.stem not in modules and f.resolve() != main_file.resolve() and not (
                f.name not in NO_MINIFY and minify_excluded(f)):
            modules[f.stem] = f
    order, state, trees = [], {}, {}
    HINT = " Pouzij 'from modul import jmeno', nebo nizsi uroven: mpy minify full."

    def local(name):
        return (name or "").split(".")[0] in modules

    def visit(key, path, stack):
        if state.get(key) == "hotovo":
            return
        if state.get(key) == "rozpracovano":
            raise CpyError("Slouceni: kruhovy import " + " -> ".join(stack + [key]) + "." + HINT)
        state[key] = "rozpracovano"
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        try:
            tree = ast.parse(text, filename=path.name)
        except SyntaxError as e:
            conflict = GIT_CONFLICT_RE.search(text)
            raise CpyError("Slouceni: " + py_syntax_text(path, text, e)
                           + "".join(f"\n       - {t}" for t in (GIT_CONFLICT_TIPS if conflict else (
                               "oprav chybu v souboru (radek vyse), nebo nahraj bez slouceni: mpy minify full",)))
                           ) from None
        top = set(map(id, tree.body))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level:
                raise CpyError(f"Slouceni: {path.name}:{node.lineno} relativni import nejde sloucit.{HINT}")
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module]
                if any(local(n) for n in names):
                    if id(node) not in top:
                        raise CpyError(f"Slouceni: {path.name}:{node.lineno} import mistniho modulu uvnitr "
                                       f"funkce / podminky nejde sloucit.{HINT}")
                    if isinstance(node, ast.Import):
                        raise CpyError(f"Slouceni: {path.name}:{node.lineno} 'import {names[0]}' nejde "
                                       f"sloucit (pouziti {names[0]}.neco).{HINT}")
                    if any(a.name == "*" for a in node.names):
                        raise CpyError(f"Slouceni: {path.name}:{node.lineno} 'from {node.module} import *' "
                                       f"nejde sloucit.{HINT}")
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and local(node.module):
                visit(node.module, modules[node.module], stack + [key])
        state[key] = "hotovo"
        trees[key] = (path, tree)
        order.append(key)

    visit("__main__", main_file, [])

    def is_main_guard(node):
        return (isinstance(node, ast.If) and isinstance(node.test, ast.Compare)
                and isinstance(node.test.left, ast.Name) and node.test.left.id == "__name__")

    ext, body, defined = [], [], {}
    for key in order:
        path, tree = trees[key]
        part = []
        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                if isinstance(node, ast.ImportFrom) and local(node.module):
                    # 'from m import a as b' -> po slouceni jen b = a
                    part += [ast.parse(f"{a.asname} = {a.name}").body[0]
                             for a in node.names if a.asname and a.asname != a.name]
                    continue
                line = ast.unparse(node)
                if line not in ext:
                    ext.append(line)
                continue
            if key != "__main__" and is_main_guard(node):
                continue                        # vlastni test modulu - po slouceni by se spustil
            names = []
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                names = [node.name]
            elif isinstance(node, ast.Assign):
                names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            for n in names:
                if n in defined and defined[n] != path.name:
                    raise CpyError(f"Slouceni: jmeno '{n}' je v {defined[n]} i v {path.name} - po slouceni "
                                   f"by se prepsalo. Prejmenuj jedno z nich, nebo mpy minify full.")
                defined[n] = path.name
            part.append(node)
        body.append((path, part))
    out = ext + [ast.unparse(ast.Module(body=part, type_ignores=[])) for _p, part in body if part]
    merged = [trees[k][0] for k in order if k != "__main__"]
    return "\n".join(out) + "\n", merged


def py_imports(path):
    """Jmena modulu (prvni cast jmena), ktere soubor importuje - kdekoliv
    v kodu, i ve funkci nebo v try. None = soubor nejde precist."""
    import ast
    try:
        tree = ast.parse(path.read_text(encoding="utf-8-sig", errors="replace"))
    except (SyntaxError, ValueError, OSError):
        return None
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module.split(".")[0])
    return names


MAX_UNUSED_WHY = "uroven max: main.py ho nepouziva"


def mp_max_unused(files, entry=MP_ENTRY):
    """Uroven max: ktere moduly program entry nepouziva - ani primo, ani pres
    jiny modul. Takove se na desku nenahravaji (MicroPython spousti jen
    main.py, setri se misto). Modul = soubor .py v koreni desky nebo primo
    v /lib (jako u slucovani). Zustavaji: balicky ve slozkach, data (.txt,
    .csv - jestli je program cte, z kodu poznat nejde), boot.py, code.py
    a soubory vyrazene ze zmenseni (minify exclude). Import se pocita
    kdekoliv v kodu (i ve funkci). Kdyz nejaky pouzivany soubor nejde
    precist, nic se nevynecha. Vraci seznam souboru projektu."""
    if entry not in files:
        return []
    cands = {}
    for rel in files:
        dst = board_path(rel)
        stem = Path(dst).stem
        if rel == entry or not rel.lower().endswith(".py") or stem in ("boot", "code", "main"):
            continue
        if dst.count("/") == 0 or (dst.count("/") == 1 and dst.startswith(BOARD_LIB + "/")):
            cands.setdefault(stem, []).append(rel)
    used, todo = set(), [entry]
    while todo:
        names = py_imports(PROJECT / todo.pop())
        if names is None:
            return []
        for n in names & set(cands) - used:
            used.add(n)
            todo.extend(cands[n])
    return sorted(rel for stem, rels in cands.items() if stem not in used for rel in rels
                  if not minify_excluded(PROJECT / rel))


def mp_max_files(files):
    """Pri urovni max vynecha nepouzite moduly (mp_max_unused). Vraci (soubory, vynechane)."""
    if minify_enabled("mpy") != "max":
        return files, []
    unused = mp_max_unused(files)
    return [r for r in files if r not in unused], unused


def same_content(src, dst):
    """Ma soubor na desce stejny obsah jako v projektu?"""
    try:
        return board_bytes(src) == dst.read_bytes()
    except OSError:
        return False


def copy_file(src, dst, announce_bom=True):
    """Zkopiruje soubor na desku a pocka, az ho system opravdu zapise (fsync).
    U .py souboru odstrani BOM (viz vyse) a upozorni na to
    (announce_bom=False: upozorneni uz vypsal podrobny vypis Steps)."""
    if announce_bom and has_bom(src):
        warn(f"{src.name} je ulozeny jako 'UTF-8 with BOM' - na desku ho nahravam bez BOM "
             f"({BOM_HELP}).")
    dst.parent.mkdir(parents=True, exist_ok=True)
    with open(dst, "wb") as fo:
        fo.write(board_bytes(src))
        fo.flush()
        os.fsync(fo.fileno())
    with contextlib.suppress(OSError):
        shutil.copystat(src, dst)


# Strom souboru je slovnik {"files": [(jmeno, velikost)], "dirs": [(jmeno, strom)]}.
# Umime ho postavit z disku (CircuitPython) i z vypisu desky (MicroPython)
# a vypsat ho stejne.
def tree_from_disk(path):
    node = {"files": [], "dirs": [], "error": None}
    try:
        entries = [e for e in path.iterdir() if e.name not in SYSTEM_ENTRIES]
    except OSError as e:
        node["error"] = str(e)
        return node
    for e in sorted(entries, key=lambda e: e.name.lower()):
        if e.is_dir():
            node["dirs"].append((e.name, tree_from_disk(e)))
        else:
            node["files"].append((e.name, e.stat().st_size))
    return node


def tree_chars():
    """Znaky pro kresleni stromu (kdyz konzole neumi Unicode, tak ASCII)."""
    try:
        "\u251c\u2500\u2514\u2502".encode(sys.stdout.encoding or "ascii")
        return "\u251c\u2500\u2500 ", "\u2514\u2500\u2500 ", "\u2502   ", "    "
    except (UnicodeEncodeError, LookupError):
        return "|-- ", "`-- ", "|   ", "    "


def print_tree(node):
    """Vypise strom: nejdriv soubory (s velikosti), pak slozky. Vraci statistiku."""
    mid, last, keep, skip = tree_chars()
    stats = {"files": 0, "bytes": 0}

    def walk(n, prefix):
        if n.get("error"):
            say(prefix + col(f"(nelze cist: {n['error']})", "error"))
        files, dirs = n["files"], n["dirs"]
        for i, (name, size) in enumerate(files):
            br = last if (i == len(files) - 1 and not dirs) else mid
            stats["files"] += 1
            stats["bytes"] += size
            gap = " " * max(1, 40 - len(prefix + br + name))
            print(prefix + br + col(name, "file") + gap + "(" + col(f"{size:6d} B", "size") + ")")
        for i, (name, sub) in enumerate(dirs):
            is_last = i == len(dirs) - 1
            print(prefix + (last if is_last else mid) + col(name + "/", "dir"))
            walk(sub, prefix + (skip if is_last else keep))

    walk(node, "")
    return stats


# ============================================================
# ODDIL 6  Spolecne prikazy (devices, vscode, graf)
# ============================================================
def collect_devices():
    """Zjisti vsechny pripojene desky. Nic do nich neposila a seriove porty
    neotevira (programy na deskach bezi dal, REPL v jinem okne nevadi).
    Vraci seznam slovniku - stejna data pouziva vypis pro cloveka
    i vystup --json pro panel ve VS Code."""
    ports = list_ports()
    used = set()
    devices = []
    for d in find_drives(DRIVE_LABEL):
        info = read_boot_out(d)
        same = ports_for_uid(info["uid"], ports)
        used.update(p.device for p in same)
        name = info["line"].split(";")[-1].strip() if ";" in info["line"] else info["board_id"]
        note = None if same else "seriovy port nenalezen"
        # Verze hardwaru Pico:ed jen ze souboru HW_FILE (port se neotevira);
        # zjisti se pri cpy check nebo cpy reset (tlacitko Restart v panelu).
        hw = hw_of(info["uid"]) if info["board_id"] == PICOED_BOARD_ID else None
        if hw:
            name += f" (HW {hw})"
        elif info["board_id"] == PICOED_BOARD_ID and not note:
            note = "verze HW (v1 / v2) zatim nezjistena - zjisti ji Restart programu nebo cpy check"
        devices.append({
            "platform": "circuitpython", "tool": "cpy",
            "port": same[0].device if same else None, "drive": str(d),
            "name": with_board_name(name, info["uid"]),
            "firmware": info["line"].split(";")[0].strip() if info["line"] else None,
            "note": note, "hw": hw, "label": name_of(info["uid"]), "uid": info["uid"].upper() or None,
        })
    for p in ports:
        if p.device not in used and known_name(p, CP_DEVICES):
            used.add(p.device)
            uid = (p.serial_number or "").upper()
            devices.append({
                "platform": "circuitpython", "tool": "cpy", "port": p.device, "drive": None,
                "name": with_board_name(known_name(p, CP_DEVICES), uid), "firmware": None,
                "note": "disk CIRCUITPY nenalezen (vypnuty v boot.py?)",
                "label": name_of(uid), "uid": uid or None,
            })
    for p in ports:
        if p.device not in used and is_micropython_port(p):
            used.add(p.device)
            name = known_name(p, MP_DEVICES) or p.description
            # Deska, ktera uz jednou mela CircuitPython, je zname i po prehrani
            # na MicroPython: seriove cislo portu = UID cipu.
            uid = (p.serial_number or "").upper()
            rec = load_hw().get(uid)
            hw = rec.get("hw") if isinstance(rec, dict) and rec.get("board_id") == PICOED_BOARD_ID else None
            if hw:
                name = f"ELECFREAKS Pico:ed (MicroPython) (HW {hw})"
            devices.append({
                "platform": "micropython", "tool": "mpy", "port": p.device, "drive": None,
                "name": with_board_name(name, uid), "firmware": None,
                "note": None, "usb": vidpid(p), "hw": hw, "label": name_of(uid), "uid": uid or None,
            })
    for d in find_boot_drives():
        devices.append({
            "platform": "bootloader", "tool": "cpy", "port": None, "drive": str(d),
            "name": "deska v rezimu bootloaderu (RPI-RP2 / RP2350)", "firmware": None,
            "note": "nahraj firmware (cpy flash <soubor.uf2>) nebo stiskni RESET",
        })
    for p in ports:
        if p.device not in used and p.vid is not None:
            devices.append({
                "platform": "other", "tool": None, "port": p.device, "drive": None,
                "name": p.description, "firmware": None, "note": None, "usb": vidpid(p),
            })

    # Oznaceni aktivnich a rucne zvolenych desek (mpy/cpy select)
    mpy_active = load_active_target("mpy")
    mpy_devs = [d for d in devices if d["platform"] == "micropython"]
    mpy_matched = [d for d in mpy_devs if mpy_active and d.get("port") and d["port"].upper() == str(mpy_active).upper()]
    for i, d in enumerate(mpy_devs):
        if mpy_matched:
            d["active"] = (d == mpy_matched[0])
            d["selected"] = d["active"]
        else:
            d["active"] = (i == 0)
            d["selected"] = False

    cpy_active = load_active_target("cpy")
    cpy_devs = [d for d in devices if d["platform"] == "circuitpython"]
    cpy_matched = [d for d in cpy_devs if cpy_active and (
        (d.get("drive") and str(d["drive"]).rstrip("\\/").lower() == str(cpy_active).rstrip("\\/").lower()) or
        (d.get("port") and d["port"].upper() == str(cpy_active).upper())
    )]
    for i, d in enumerate(cpy_devs):
        if cpy_matched:
            d["active"] = (d == cpy_matched[0])
            d["selected"] = d["active"]
        else:
            d["active"] = (i == 0)
            d["selected"] = False

    return devices


def cmd_devices(opts):
    """Vypise vsechny pripojene desky a ke kazde rekne, ktery nastroj pouzit.
    S volbou --json vypise totez jako JSON (cte ho panel ve VS Code)."""
    devices = collect_devices()
    if opts.has("json"):
        print(json.dumps({"version": 1, "devices": devices}, ensure_ascii=False))
        return
    sections = [
        ("circuitpython", "CircuitPython  (prikazy cpy)"),
        ("micropython", "MicroPython  (prikazy mpy)"),
        ("bootloader", "Rezim bootloaderu (nahrani firmwaru .uf2)"),
        ("other", "Ostatni USB seriova zarizeni (nejsou desky z kurzu)"),
    ]
    for platform, title in sections:
        items = [d for d in devices if d["platform"] == platform]
        if not items and platform in ("bootloader", "other"):
            continue
        say(title, "info")
        for d in items:
            where = f"{d['port'] or '':<8} " + (f"disk {d['drive']}   " if d["drive"] else "")
            name, label = d["name"], d.get("label")
            if label and name.startswith(label + " - "):
                name = name[len(label) + 3:]            # jmeno desky jde na zacatek radku
            text = d["firmware"] + "; " + name if d["firmware"] else name
            if label:
                text = col(f'"{label}"', "info") + "  " + text
            extra = f"   (USB {d['usb']})" if d.get("usb") else ""
            status = ""
            if d.get("selected"):
                status = "  [vybrana rucne]"
            elif d.get("active") and len(items) > 1:
                status = "  [vychozi aktivni]"
            say(f"   {where}{text}{extra}" + (f"  - {d['note']}" if d["note"] else "") + (col(status, "done") if status else ""))
        if not items:
            say("   zadna")
    line()
    if not any(d["platform"] != "other" for d in devices):
        say("Neni pripojena zadna deska. Pouzij DATOVY USB kabel.", "warn")


# Tlacitka panelu "MicroPython & CircuitPython Panel" a stavoveho radku.
# Panel je RYCHLY PRISTUP k zakladnim akcim, ne kopie vsech prikazu CLI -
# ostatni prikazy jsou v terminalu (mpy help, cpy help).
# Panel jen vlozi text "command" do terminalu, proto staci obycejny
# prikazovy radek. {py} se nahradi za "python" (Windows) nebo "python3".
#   name      text ve stavovem radku; $(ikona) je ikona VS Code (codicon)
#   label     text tlacitka v panelu (blok uz rika, o kterou platformu jde)
#   group     blok v panelu; platform = ktere desky blok ukazuje a kdy se
#             ztlumi (kdyz takova deska neni pripojena). Blok bez platformy
#             (None - simulace a testy na PC) se neztlumi nikdy.
#   statusBar False = tlacitko jen v panelu, ne ve spodnim stavovem radku
#   confirm   (nepovinne, 8. polozka) otazka v dialogu VS Code pred spustenim;
#             pro nevratne akce - prikaz pak ma --yes, terminal se uz nepta
_MPY, _CPY = ("MicroPython", "micropython"), ("CircuitPython", "circuitpython")
_PC = ("Na PC bez desky", None)
_WIPE_MPY = "Smazat V\u0160ECHNY soubory na desce s MicroPythonem? Operace je nevratn\u00e1."
_WIPE_CPY = "Smazat V\u0160ECHNY soubory na disku CIRCUITPY? Operace je nevratn\u00e1."
PANEL_BUTTONS = [
    # id           stavovy radek                  panel                          prikaz        barva        blok  stav.radek
    ("mpy-upload", "$(cloud-upload) MPY Upload",  "\u2b06  Nahr\u00e1t projekt", "mpy upload", "yellow",     _MPY, True),
    ("mpy-run",    "$(play) MPY Run",             "\u25b6  Spustit main.py",     "mpy reset",  "lightgreen", _MPY, False),
    ("mpy-repl",   "$(terminal) MPY REPL",        "\u2328  Konzole (REPL)",      "mpy repl",   "lightblue",  _MPY, True),
    ("mpy-wipe",   "$(trash) MPY Wipe",           "\U0001f5d1  Smazat desku",    "mpy wipe --yes", "red",  _MPY, False, _WIPE_MPY),
    ("cpy-upload", "$(cloud-upload) CPY Upload",  "\u2b06  Nahr\u00e1t projekt", "cpy upload", "yellow",     _CPY, True),
    ("cpy-reset",  "$(debug-restart) CPY Restart", "\u21bb  Restartovat program", "cpy reset", "lightgreen", _CPY, False),
    ("cpy-repl",   "$(terminal) CPY REPL",        "\u2328  Konzole (REPL)",      "cpy repl",   "lightblue",  _CPY, True),
    ("cpy-wipe",   "$(trash) CPY Wipe",           "\U0001f5d1  Smazat desku",    "cpy wipe --yes", "red",  _CPY, False, _WIPE_CPY),
    ("pc-sim",     "$(debug-alt) Sim code.py",    "\u25b6  Simulace code.py",  "cpy sim",    "lightgreen", _PC,  False),
    ("pc-test",    "$(beaker) Testy code.py",     "\u2713  Testy code.py",     "cpy test",   "lightblue",  _PC,  False),
    ("pc-sim-mpy", "$(debug-alt) Sim main.py",    "\u25b6  Simulace main.py",  "mpy sim",    "lightgreen", _PC,  False),
    ("pc-test-mpy", "$(beaker) Testy main.py",    "\u2713  Testy main.py",     "mpy test",   "lightblue",  _PC,  False),
]
# Run on Save: po ulozeni souboru s touto priponou se zavola "cpy save".
# Ktere soubory se opravdu zkopiruji, rozhodne .vscode/upload.toml.
RUN_ON_SAVE_MATCH = r"\.(py|toml|json|txt|csv)$"


def cmd_vscode(opts):
    """Zapise do .vscode/settings.json tlacitka panelu a Run on Save pro
    tento operacni system. Ostatni nastaveni v souboru zustanou."""
    py = "python" if IS_WIN else "python3"
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8-sig")) if SETTINGS_FILE.exists() else {}
    except ValueError as e:
        raise CpyError(f"{SETTINGS_FILE} neni platny JSON: {e}")
    before = json.dumps(data, sort_keys=True)
    data["emeraldwalk.runonsave"] = {"commands": [{
        "match": RUN_ON_SAVE_MATCH,
        "isAsync": True,
        "cmd": py + ' "${workspaceFolder}/.vscode/deska.py" cpy save "${relativeFile}"',
    }]}
    buttons = []
    for bid, name, label, cmd, color, (group, platform), status_bar, *rest in PANEL_BUTTONS:
        b = {"id": bid, "name": name, "label": label, "command": f"{py} .vscode/deska.py {cmd}",
             "color": color, "group": group}
        if platform:
            b["platform"] = platform
        if not status_bar:
            b["statusBar"] = False
        if rest:                                # potvrzeni v dialogu VS Code
            b["confirm"] = rest[0]
            b["confirmButton"] = "Smazat"
        buttons.append(b)
    data["micropython.commands"] = buttons
    # Panel si sam (kdyz je videt) zjistuje pripojene desky timto prikazem.
    data["micropython.devicesCommand"] = f"{py} .vscode/deska.py devices --json"
    data.setdefault("micropython.enableStatusToolbar", True)
    # Na Windows uz settings.json z gitu obsahuje presne tohle (prikazy "python"),
    # takze se nic nemeni a okno neni potreba znovu nacitat. Na Linuxu/macOS se
    # prepise "python" na "python3" - panel pak sam nabidne "Prenacist okno".
    changed = json.dumps(data, sort_keys=True) != before
    if changed:
        SETTINGS_FILE.write_text(json.dumps(data, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")
        say(f"Nastaveni zapsano: {SETTINGS_FILE}", "done")
    else:
        say(f"Nastaveni uz je aktualni: {SETTINGS_FILE}", "done")
    say(f"   Run on Save: soubory {RUN_ON_SAVE_MATCH} -> cpy save (podle upload.toml)")
    say(f"   Panel: bloky MicroPython, CircuitPython a Na PC bez desky, {len(buttons)} tlacitek, z toho "
        f"{sum(1 for b in PANEL_BUTTONS if b[6])} ve stavovem radku ({py} .vscode/deska.py ...)")
    say("   Bloky MicroPython a CircuitPython ukazuji pripojene desky (devices --json).")
    if changed:
        say("   Tlacitka se zmenila. Pokud uz je panel nainstalovany, nabidne 'Prenacist okno'")
        say("   (nebo F1 -> 'Developer: Reload Window'). Panel nainstalovany az potom je nacte sam.")


def parse_tokens(text):
    """Z radku typu '1.5, 20, 30' nebo '(1.5, 20, 30)' udela seznam cisel
    jako textu, tak jak prisla (pro ulozeni do souboru: 200 zustane 200).
    Kdyz radek neni seznam cisel (napr. bezny vypis), vrati None."""
    text = text.strip().strip("()[]")
    if not text:
        return None
    tokens = [v for v in re.split(r"[,;\s]+", text) if v]
    try:
        for v in tokens:
            float(v)
    except ValueError:
        return None
    return tokens


def parse_values(text):
    """Jako parse_tokens, ale cisla jako float: '1.5, 20' -> [1.5, 20.0]."""
    tokens = parse_tokens(text)
    return None if tokens is None else [float(v) for v in tokens]


# Nepovinne pojmenovani hodnot pro graf: program na desce vypise radek
#     #plot: cas [s], PWM, rychlost [m/s]
# a jmena plati podle poradi cisel na radku. Muze prijit kdykoliv (i znovu -
# jmena se prepisou). Prazdne jmeno ("cas, , rychlost") = vychozi "2. cislo".
# Znacka je anglicky jako prikazy a volby (cpy plot).
_PLOT_NAMES_RE = re.compile(r"^\s*#\s*plot\s*:(.*)$", re.IGNORECASE)
PLOT_NAME_MAX = 40          # delsi jmeno se zkrati (legenda by byla pres cely graf)


def parse_names(text):
    """Radek '#plot: a, b, c' -> ['a', 'b', 'c']; jiny radek -> None."""
    m = _PLOT_NAMES_RE.match(text)
    if not m:
        return None
    return [n.strip()[:PLOT_NAME_MAX] for n in re.split(r"[,;]", m.group(1))]


def plot_label(names, col, default):
    """Popisek N. cisla na radku: jmeno z '#plot:', jinak default."""
    return names[col - 1] if 0 < col <= len(names) and names[col - 1] else default


class SeriesBuffer:
    """Posledni hodnoty pro graf. Vychozi: prvni cislo na radku je osa X
    (napr. cas), dalsi cisla jsou krivky; kdyz je na radku jen jedno cislo,
    osa X je poradove cislo mereni (od 1: 1., 2., 3. mereni).
    x_col=N (plot --x=N): osou X je N. cislo na radku (od 1), krivky jsou
    ostatni cisla - napr. "cas, PWM, rychlost" s x_col=2 je rychlost podle PWM.
    Radek s mene nez N cisly se preskoci.
    y_cols=[...] (plot --y=3,4): kreslit jen tato cisla (jinak vsechna krome X).
    cols: kolikate cislo na radku je ktera krivka (pro legendu)."""

    def __init__(self, max_points=500, x_col=None, y_cols=None):
        self.x = deque(maxlen=max_points)
        self.ys = []
        self.cols = []
        self.max_points = max_points
        self.x_col = None if x_col in (None, 1) else int(x_col)
        self.y_cols = set(y_cols) if y_cols else None
        self.count = 0

    def add(self, values):
        """Prida radek hodnot. Vraci False, kdyz se z nej bod udelat neda."""
        if self.x_col is None:
            if len(values) == 1:
                x, curves = float(self.count + 1), [(1, values[0])]     # poradi od 1
            else:
                x, curves = values[0], list(enumerate(values[1:], start=2))
        else:
            if len(values) < self.x_col:
                return False
            x = values[self.x_col - 1]
            curves = [(c, v) for c, v in enumerate(values, start=1) if c != self.x_col]
        if self.y_cols is not None:
            curves = [(c, v) for c, v in curves if c in self.y_cols]
            if not curves:
                return False                            # radek bez vybranych cisel
        self.count += 1
        for c, _ in curves:
            if c not in self.cols:                          # nova krivka
                self.cols.append(c)
                self.ys.append(deque([float("nan")] * len(self.x), maxlen=self.max_points))
        self.x.append(x)
        hodnoty = dict(curves)
        for c, series in zip(self.cols, self.ys):
            series.append(hodnoty.get(c, float("nan")))
        return True


class PlotReader:
    """Data ze seriove linky -> body grafu (bez okna a bez desky - testuje se
    samostatne). Data chodi po kouscich: nedokonceny radek a nedokoncenou
    sekvenci pro titulek terminalu si podrzi do dalsiho volani. Sekvence
    pro kurzor (ESC [ ... ) se mazou az z celych radku, aby nevadilo, ze se
    rozdelila mezi dve cteni.
    Radek '#plot: jmeno, jmeno, ...' nastavi jmena hodnot (names); kazda
    zmena zvysi names_version - graf podle ni prekresli legendu a osu X.
    saver (PlotSaver): kazdy radek cisel se navic ulozi do CSV - vsechna
    cisla, i ta, ktera graf nekresli (--x, --y)."""

    MAX_PENDING = 4096          # radek bez konce (binarni smeti) se zahodi

    def __init__(self, buf=None, saver=None):
        self.buf = buf if buf is not None else SeriesBuffer()
        self.saver = saver
        self.flt = OscFilter()
        self.pending = b""
        self.names = []
        self.names_version = 0

    def feed(self, data):
        """Zpracuje prijata data, vrati pocet novych bodu."""
        rows = (self.pending + self.flt.feed(data)).split(b"\n")
        self.pending = rows.pop()               # posledni radek jeste neni cely
        if len(self.pending) > self.MAX_PENDING:
            self.pending = b""
        nove = 0
        for raw in rows:
            if self.line(clean_line(raw)):
                nove += 1
        if self.saver is not None and rows:
            self.saver.flush()                  # prubezne - data preziji odpojeni desky
        return nove

    def line(self, text):
        """Jeden cely radek textu. Vraci True, kdyz z nej je novy bod grafu."""
        names = parse_names(text)
        if names is not None:
            if names != self.names:
                self.names = names
                self.names_version += 1
            if self.saver is not None:
                self.saver.set_names(names)
            return False
        tokens = parse_tokens(text)
        if not tokens:
            return False
        if self.saver is not None:
            self.saver.row(tokens)
        return self.buf.add([float(v) for v in tokens])

    def label(self, col, default):
        return plot_label(self.names, col, default)


# Ulozene hodnoty grafu: data/graf_<datum>_<cas>.csv v koreni projektu.
# Format: CSV s carkou a desetinnou teckou (jako vypisuje deska) - primo
# ho nacte Python, pandas i plot --file. Pro cesky Excel: cpy excel.
# Slozka data/ se na desku nenahrava (upload.toml nahrava jen soubory v koreni).
PLOT_DATA_DIR = PROJECT / "data"
EXCEL_SUFFIX = "_excel"
_DEFAULT_NAME_RE = re.compile(r"^\d+\. cislo$")


class PlotSaver:
    """Uklada radky cisel z grafu do CSV (carka, desetinna tecka, UTF-8).
    - soubor se zalozi az s prvnim radkem cisel (nic neprislo = zadny soubor)
    - hlavicka = jmena z '#plot:', chybejici jmena '1. cislo', '2. cislo', ...
    - kdyz deska posle jina jmena, dalsi radky jdou do noveho souboru
      (jmeno_2.csv, ...) - v jedne tabulce nejsou sloupce s ruznym vyznamem
    - existujici soubor se neprepise (pouzije se jmeno_2.csv, ...)
    - flush() po kazde davce dat: data preziji odpojeni desky i pad okna."""

    def __init__(self, path):
        self.base = Path(path)
        self.names = []
        self.files = []             # [[cesta, pocet radku], ...]
        self._f = None
        self._w = None

    def set_names(self, names):
        if names != self.names:
            self.names = list(names)
            self.close()            # dalsi radek zacne novy soubor

    def row(self, tokens):
        if self._f is None:
            p = unique_path(self.base, [f for f, _ in self.files])
            p.parent.mkdir(parents=True, exist_ok=True)
            self._f = open(p, "w", newline="", encoding="utf-8")
            self._w = csv.writer(self._f, lineterminator="\n")
            n = max(len(tokens), len(self.names))
            self._w.writerow([plot_label(self.names, c, f"{c}. cislo") for c in range(1, n + 1)])
            self.files.append([p, 0])
        self._w.writerow(tokens)
        self.files[-1][1] += 1

    def flush(self):
        if self._f is not None:
            self._f.flush()

    def close(self):
        if self._f is not None:
            self._f.close()
            self._f = self._w = None


class MonitorLog:
    """Zaznam monitoru: vse, co deska poslala, jako text do souboru (.txt).
    - radky stejne jako na obrazovce: bez ridicich sekvenci a zbytku titulku
      (clean_line), konce radku \\n
    - soubor se zalozi az s prvnimi daty (deska mlci = zadny soubor)
    - existujici soubor se neprepise (jmeno_2.txt, ...)
    - zapisuje se prubezne: traceback pred padem desky v souboru zustane."""

    MAX_PENDING = 4096

    def __init__(self, path):
        self.base = Path(path)
        self.path = None
        self.lines = 0
        self.flt = OscFilter()
        self.pending = b""
        self._f = None

    def feed(self, data):
        rows = (self.pending + self.flt.feed(data)).split(b"\n")
        self.pending = rows.pop()
        if len(self.pending) > self.MAX_PENDING:
            rows.append(self.pending)
            self.pending = b""
        for raw in rows:
            self._write(clean_line(raw))
        if self._f is not None:
            self._f.flush()

    def _write(self, text):
        if self._f is None:
            self.path = unique_path(self.base)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._f = open(self.path, "w", newline="\n", encoding="utf-8")
        self._f.write(text + "\n")
        self.lines += 1

    def close(self):
        if self.pending.strip(b"\r"):                # posledni radek bez konce
            self._write(clean_line(self.pending))
        self.pending = b""
        if self._f is not None:
            self._f.close()
            self._f = None


def unique_path(base, taken=()):
    """base, a kdyz uz existuje (nebo je v taken): jmeno_2.pripona, jmeno_3..."""
    base = Path(base)
    n = 1
    while True:
        p = base.with_name(base.stem + ("" if n == 1 else f"_{n}") + base.suffix)
        if not p.exists() and p not in taken:
            return p
        n += 1


def show_path(p):
    """Cesta pro vypis: vuci koreni projektu, kdyz v nem lezi."""
    try:
        return Path(p).resolve().relative_to(PROJECT.resolve()).as_posix()
    except ValueError:
        return str(p)


def save_path(opts, prefix, suffix):
    """Kam ukladat (plot: prefix 'graf', .csv; monitor: 'monitor', .txt):
    --no-save = nikam (None), --save=jmeno (bez slozky do data/, pripona se
    doplni), jinak data/<prefix>_<datum>_<cas><pripona>."""
    if opts.has("no-save"):
        if opts.has("save"):
            raise CpyError("Volby --save a --no-save nejdou spolu.")
        return None
    v = opts.flags.get("save")
    if v is True:
        raise CpyError(f"Volba --save potrebuje jmeno souboru, napr. --save=rozjezd (ulozi data/rozjezd{suffix}).")
    if not v:
        return PLOT_DATA_DIR / time.strftime(f"{prefix}_%Y-%m-%d_%H-%M-%S{suffix}")
    p = Path(v)
    if p.suffix.lower() != suffix:
        p = p.with_name(p.name + suffix)
    if not p.is_absolute():
        p = PLOT_DATA_DIR / p if len(p.parts) == 1 else PROJECT / p
    return p


def plot_save_path(opts):
    """Kam ulozit hodnoty grafu: data/graf_<datum>_<cas>.csv (--save, --no-save)."""
    return save_path(opts, "graf", ".csv")


def monitor_save_path(opts):
    """Kam ulozit zaznam monitoru: data/monitor_<datum>_<cas>.txt (--save, --no-save)."""
    return save_path(opts, "monitor", ".txt")


PLOT_FILE_KINDS = (".csv", ".txt")      # mereni grafu, zaznam monitoru


def find_plot_file(name=None, kinds=PLOT_FILE_KINDS):
    """Ulozene mereni: jmeno, cesta (vuci aktualni slozce, koreni projektu
    nebo data/; pripona se muze vynechat), bez jmena nejnovejsi soubor
    v data/ (s priponou z kinds, bez souboru pro Excel)."""
    if not name:
        files = [p for k in kinds for p in PLOT_DATA_DIR.glob("*" + k) if not p.stem.endswith(EXCEL_SUFFIX)]
        if not files:
            co = "mereni grafu (.csv) ani zaznam monitoru (.txt)" if ".txt" in kinds else "mereni grafu (.csv)"
            raise CpyError(f"Ve slozce {show_path(PLOT_DATA_DIR)}/ neni zadne {co} "
                           "- uklada je plot" + (" a monitor." if ".txt" in kinds else "."))
        return max(files, key=lambda p: p.stat().st_mtime)
    p = Path(name)
    names = [p] if p.suffix.lower() in kinds else [p.with_name(p.name + k) for k in kinds] + [p]
    for n in names:
        for c in ([n] if n.is_absolute() else [Path.cwd() / n, PROJECT / n, PLOT_DATA_DIR / n]):
            if c.is_file():
                return c
    raise CpyError(f"Soubor {name} nenalezen (hledano v aktualni slozce, v projektu a v "
                   f"{show_path(PLOT_DATA_DIR)}/).")


def load_plot_file(reader, path):
    """Nacte ulozene mereni do PlotReader. Vraci pocet radku cisel.
    - .csv (z plot): prvni radek je hlavicka se jmeny, kdyz to nejsou cisla
    - jinak (zaznam monitoru .txt, i jiny textovy vypis): kazdy radek stejne
      jako ze seriove linky - text se preskoci, '#plot:' nastavi jmena."""
    if Path(path).suffix.lower() != ".csv":
        data = _OSC_RE.sub(b"", Path(path).read_bytes())
        if data.startswith(b"\xef\xbb\xbf"):
            data = data[3:]
        count = 0
        for raw in data.split(b"\n"):
            text = clean_line(raw)
            if parse_tokens(text):
                count += 1
            reader.line(text)
        return count
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.reader(f) if any(c.strip() for c in r)]
    if rows and len(rows[0]) == 1 and ";" in rows[0][0]:
        raise CpyError(f"{show_path(path)} je soubor pro Excel (strednik, desetinna carka). "
                       f"Graf kresli puvodni soubor (bez {EXCEL_SUFFIX}).")
    if rows and parse_tokens(", ".join(rows[0])) is None:
        names = ["" if _DEFAULT_NAME_RE.match(n.strip()) else n.strip() for n in rows.pop(0)]
        if any(names):
            reader.line("#plot: " + ", ".join(names))
    count = 0
    for r in rows:
        if parse_tokens(", ".join(r)):
            reader.line(", ".join(r))
            count += 1
    return count


def csv_to_excel(src):
    """CSV z plot (carka, desetinna tecka) -> <jmeno>_excel.csv pro cesky
    Excel: strednik, desetinna carka, UTF-8 s BOM (Excel pak spravne ukaze
    diakritiku v hlavicce). Text v hlavicce zustane, jak byl.
    Vraci (cil, pocet radku cisel)."""
    src = Path(src)
    if src.stem.endswith(EXCEL_SUFFIX):
        raise CpyError(f"{show_path(src)} uz je soubor pro Excel.")
    dst = src.with_name(src.stem + EXCEL_SUFFIX + ".csv")
    with open(src, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if rows and len(rows[0]) == 1 and ";" in rows[0][0]:
        raise CpyError(f"{show_path(src)} uz pouziva strednik - asi je to soubor pro Excel.")

    def cell(c):
        c = c.strip()
        try:
            float(c)
        except ValueError:
            return c
        return c.replace(".", ",")

    count = 0
    with open(dst, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\r\n")
        for r in rows:
            out = [cell(c) for c in r]
            w.writerow(out)
            if parse_tokens(", ".join(r)):
                count += 1
    return dst, count


def plot_excel(opts):
    """cpy/mpy excel [soubor]: ulozene mereni pro cesky Excel (bez desky)."""
    src = find_plot_file(opts.args[0] if opts.args else None, kinds=(".csv",))
    if src.suffix.lower() != ".csv":
        raise CpyError(f"{show_path(src)}: excel prevadi jen mereni grafu (.csv). Zaznam monitoru (.txt) "
                       "nakreslis prikazem plot --file=... (tabulku pro Excel ulozi plot behem mereni).")
    dst, count = csv_to_excel(src)
    say(f"Mereni:  {show_path(src)}")
    say(f"Excel:   {show_path(dst)}  ({count} radku, strednik, desetinna carka)", "done")
    say("Otevri ho dvojklikem v Excelu. Puvodni soubor zustava (cte ho plot --file, Python).", "info")


def plot_file_option(opts):
    """Volba --file=jmeno u plot: kreslit ulozene mereni misto desky (None = deska)."""
    if not opts.has("file"):
        return None
    if opts.flags["file"] is True:
        raise CpyError("Volba --file potrebuje jmeno souboru, napr. --file=data/graf_2026-11-30_12-00-00.csv "
                       "nebo zaznam monitoru --file=data/monitor_2026-11-30_12-00-00.txt "
                       "(--file=last = nejnovejsi soubor v data/).")
    if opts.has("save") or opts.has("no-save"):
        raise CpyError("Volba --file jen kresli ulozene mereni, nic neuklada - --save / --no-save nepatri k ni.")
    v = opts.flags["file"]
    return find_plot_file(None if v.lower() == "last" else v)


def plot_x_col(opts):
    """Volba --x=N u plot: kolikate cislo na radku je osa X (None = prvni)."""
    if not opts.has("x"):
        return None
    n = opts.number("x") if opts.flags["x"] is not True else None
    if n is None or n < 1 or n != int(n):
        raise CpyError("Volba --x potrebuje poradi cisla na radku od 1, napr. --x=2 "
                       "(osa X = 2. cislo: z radku 'cas, PWM, rychlost' graf rychlosti podle PWM).")
    return int(n)


PLOT_COLS_HINT = {
    "y": "Volba --y potrebuje poradi cisel na radku od 1, napr. --y=3 nebo --y=2,3 "
         "(z radku 'cas, PWM, rychlost' s --x=2 --y=3 jen rychlost podle PWM).",
    "y2": "Volba --y2 potrebuje poradi cisel na radku od 1, napr. --y2=3 "
          "(z radku 'cas, PWM, rychlost' s --y2=3 je rychlost na prave ose Y s vlastnim meritkem).",
}


def _plot_cols(opts, flag, x_col=None):
    """Seznam poradi cisel z volby --y / --y2 (napr. '3' nebo '2,3')."""
    if not opts.has(flag):
        return None
    v = opts.flags[flag]
    if v is True:
        raise CpyError(PLOT_COLS_HINT[flag])
    try:
        cols = [int(c) for c in str(v).split(",") if c.strip()]
    except ValueError:
        raise CpyError(PLOT_COLS_HINT[flag]) from None
    if not cols or any(c < 1 for c in cols):
        raise CpyError(PLOT_COLS_HINT[flag])
    if (x_col or 1) in cols:
        raise CpyError(f"Volba --{flag}={v}: {x_col or 1}. cislo je osa X, krivkou byt nemuze.")
    return cols


def plot_y_cols(opts, x_col=None):
    """Volba --y=N nebo --y=N,M u plot: ktera cisla na radku kreslit (None = vsechna krome X)."""
    return _plot_cols(opts, "y", x_col)


def plot_options(opts):
    """Volby grafu --x, --y, --y2, --split -> (x_col, y_cols, y2_cols, split).
    --y2: tato cisla na prave ose Y s vlastnim meritkem (napr. PWM 0-255
    vlevo, rychlost 0-0.23 m/s vpravo). --split: kazda krivka ve vlastnim
    panelu pod sebou (vlastni meritko, spolecna osa X)."""
    x_col = plot_x_col(opts)
    y_cols = _plot_cols(opts, "y", x_col)
    y2_cols = _plot_cols(opts, "y2", x_col)
    split = opts.has("split")
    if y2_cols and split:
        raise CpyError("Volby --y2 a --split nejdou spolu: --split da kazde krivce vlastni panel "
                       "s vlastnim meritkem, druha osa Y uz neni potreba.")
    if y_cols and y2_cols and set(y_cols) & set(y2_cols):
        raise CpyError(f"Cislo {sorted(set(y_cols) & set(y2_cols))[0]} je v --y i v --y2 - "
                       "krivka muze byt jen na jedne ose.")
    return x_col, y_cols, y2_cols, split


class PlotView:
    """Kresleni grafu z PlotReader do okna matplotlib (bez seriove linky -
    testuje se samostatne). refresh() vola animace grafu 20x za sekundu.
    - vychozi: jedna osa Y, cary (prubeh v case) nebo tecky (zavislost --x)
    - y2_cols: tyto krivky na prave ose Y (vlastni meritko, carkovane)
    - split: kazda krivka ve vlastnim panelu pod sebou, spolecna osa X
    Krivky pribyvaji, jak prichazeji data; barva podle poradi (C0, C1, ...),
    stejna na obou osach i v panelech."""

    def __init__(self, fig, reader, x_col=None, y2_cols=None, split=False):
        self.fig, self.reader, self.buf = fig, reader, reader.buf
        self.zavislost = x_col not in (None, 1)
        self.osa_x = x_col if self.zavislost else 1
        self.vychozi_x = f"{x_col}. cislo na radku" if self.zavislost else "1. cislo na radku (napr. cas)"
        self.y2 = set(y2_cols or ())
        self.split = split
        self.styl = {"ls": "none", "marker": "o", "ms": 3} if self.zavislost else {"lw": 2}
        self.lines, self.panels, self.ax2 = [], [], None
        self.names_version = -1
        self._layout()

    def name(self, c):
        return self.reader.label(c, f"{c}. cislo")

    def _layout(self):
        """Osy a cary pro aktualni pocet krivek (znovu, kdyz krivka pribude)."""
        n = len(self.buf.ys)
        self.fig.clear()
        self.ax2 = None
        if self.split:
            self.panels = list(self.fig.subplots(max(n, 1), 1, sharex=True, squeeze=False)[:, 0])
        else:
            self.panels = [self.fig.add_subplot(111)]
            if self.y2:
                self.ax2 = self.panels[0].twinx()
        for p in self.panels:
            p.grid(True)
        self.lines = []
        for i, c in enumerate(self.buf.cols):
            styl = dict(self.styl, color=f"C{i}")
            if c in self.y2:
                styl.update({"marker": "s"} if self.zavislost else {"ls": "--"})
            self.lines.append(self.axis(i).plot([], [], **styl)[0])
        self.names_version = -1                 # popisky znovu

    def axis(self, i):
        """Osa, do ktere patri i. krivka."""
        if self.split:
            return self.panels[i]
        return self.ax2 if self.buf.cols[i] in self.y2 else self.panels[0]

    def _labels(self):
        cols = self.buf.cols
        for i, (ln, c) in enumerate(zip(self.lines, cols)):
            prava = c in self.y2 and not self.split
            ln.set_label(self.name(c) + (" (prava osa)" if prava else ""))
            if self.split:
                self.panels[i].set_ylabel(self.name(c))
        if not self.split and self.reader.names:   # popisky os Y jen se jmeny (jinak "2. cislo" 2x)
            self.panels[0].set_ylabel(", ".join(self.name(c) for c in cols if c not in self.y2))
            if self.ax2 is not None:
                self.ax2.set_ylabel(", ".join(self.name(c) for c in cols if c in self.y2))
        if not self.zavislost and 1 in cols:    # jedno cislo na radku: osa X = poradi mereni
            xlabel = "poradi mereni"
        else:
            xlabel = self.reader.label(self.osa_x, self.vychozi_x)
        self.panels[-1].set_xlabel(xlabel)
        if self.lines and not self.split:
            self.panels[0].legend(handles=self.lines, loc="upper left")

    def refresh(self):
        """Prekresli data; vraci cary (pro animaci)."""
        if len(self.lines) != len(self.buf.ys):
            self._layout()
        if self.names_version != self.reader.names_version:
            self.names_version = self.reader.names_version
            self._labels()
        x = list(self.buf.x)
        for ln, series in zip(self.lines, self.buf.ys):
            ln.set_data(x, list(series))
        if x:
            for ax in self.panels + ([self.ax2] if self.ax2 is not None else []):
                ax.relim()
                ax.autoscale_view()
        return self.lines


def run_plotter(port, title, seconds=None, x_col=None, y_cols=None, y2_cols=None, split=False,
                save=None, file=None, tool="cpy"):
    """Zivy graf hodnot, ktere program na desce vypisuje pres print().
    Na desce staci treba:   print(time.monotonic(), vzdalenost, rychlost)
    seconds: graf se po zadane dobe sam zavre (pouziva se pri testech).
    x_col: osou X je x_col. cislo na radku (plot --x=N); body se pak kresli
    jako tecky bez spojovani - poradi bodu nema vyznam (zavislost, ne prubeh).
    y_cols: kreslit jen tato cisla na radku (plot --y=N,M).
    y2_cols: tato cisla na prave ose Y (plot --y2=N); split: panely pod sebou.
    save: cesta CSV pro prijate radky (PlotSaver), None = neukladat.
    file: misto desky nakreslit ulozene mereni (port se nepouziva)."""
    try:
        import matplotlib.pyplot as plt
        from matplotlib.animation import FuncAnimation
    except ImportError:
        raise missing_lib("matplotlib", " (graf)")
    ser = None
    if file is None:
        try:
            import serial
            ser = serial.Serial(port, BAUD, timeout=0)
        except ImportError:
            raise missing_lib("pyserial")
        except (serial.SerialException, OSError) as e:
            raise CpyError(f"Port {port} nelze otevrit: {e}\n"
                           "       - neni otevreny REPL / Serial Monitor v jinem okne?")
        say(f"Graf z portu {port}. Na desce vypisuj cisla oddelena carkou, napr. print(t, a, b).", "info")
    zavislost = x_col not in (None, 1)
    vsechny = (y_cols or []) + (y2_cols or []) if y_cols else None
    krivky = ", ".join(f"{c}." for c in vsechny) + " cislo" if vsechny else "ostatni cisla"
    if zavislost:
        say(f"Osa X = {x_col}. cislo na radku, krivky = {krivky} (tecky bez spojovani).", "info")
    elif vsechny:
        say(f"Krivky = {krivky} na radku.", "info")
    if y2_cols:
        say(f"Prava osa Y (vlastni meritko): {', '.join(f'{c}.' for c in y2_cols)} cislo.", "info")
    if split:
        say("Kazda krivka ve vlastnim panelu (vlastni meritko).", "info")
    if file is None:
        say("Jmena hodnot (nepovinne): na desce print(\"#plot: cas, PWM, rychlost\").", "info")
    saver = PlotSaver(save) if save is not None and file is None else None
    if saver is not None:
        say(f"Ukladam prijate hodnoty do {show_path(saver.base)} "
            "(jine jmeno: --save=jmeno, neukladat: --no-save).", "info")
    say("Zavreni: zavri okno grafu.", "info")
    # zavislost: vic bodu - tecky z vice mereni se prekryvaji a tvori krivku;
    # ulozene mereni se kresli cele
    max_points = None if file is not None else (2000 if zavislost else 500)
    reader = PlotReader(SeriesBuffer(max_points=max_points, x_col=x_col, y_cols=vsechny), saver=saver)
    buf = reader.buf
    if file is not None:
        count = load_plot_file(reader, file)
        say(f"Graf ze souboru {show_path(file)}: {count} radku cisel.", "info")
    fig = plt.figure()
    with contextlib.suppress(Exception):
        fig.canvas.manager.set_window_title(title)
    view = PlotView(fig, reader, x_col=x_col, y2_cols=y2_cols, split=split)

    def update(_frame):
        if ser is None:
            return view.refresh()
        try:
            waiting = ser.in_waiting
            data = ser.read(waiting) if waiting else b""
        except Exception:                       # noqa: BLE001 - deska odpojena
            plt.close(fig)
            return view.lines
        reader.feed(data)
        return view.refresh()

    anim = FuncAnimation(fig, update, interval=50, cache_frame_data=False)  # noqa: F841 - musi zit
    if seconds:
        timer = fig.canvas.new_timer(interval=int(seconds * 1000))
        timer.add_callback(plt.close, fig)
        timer.start()
    try:
        plt.show()
    finally:
        if ser is not None:
            ser.close()
        if saver is not None:
            saver.close()
    if file is not None:
        say(f"Graf zavren. Nakresleno mereni: {buf.count}", "done")
        return buf
    say(f"Graf zavren. Prijato mereni: {buf.count}", "done")
    if saver is not None:
        for p, n in saver.files:
            say(f"Ulozeno: {show_path(p)} ({n} radku). Pro cesky Excel: .\\{tool} excel {show_path(p)}", "done")
        if not saver.files:
            say("Nic se neulozilo - neprisel zadny radek s cisly.", "info")
    return buf


# ============================================================
# ODDIL 7  CircuitPython - prikazy cpy
# ============================================================
# Jak CircuitPython spousti program:
#   - po startu nebo restartu spusti code.py (kdyz chybi, tak main.py)
#   - kdyz se na disk CIRCUITPY neco zapise, pocka, az zapisy na chvili
#     ustanou (asi 0,5 s), a program jednou restartuje (autoreload).
#     Proto se vic souboru zkopirovanych rychle za sebou nahraje s jedinym
#     restartem a program nikdy nebezi s napul nahranymi soubory.
_START_RE = re.compile(rb"(\w+\.py) output:")
_STATUS_LINES = ("Code done running.", "Press any key to enter the REPL", "Auto-reload is on",
                 "Code stopped by auto-reload")


class RestartWatcher:
    """Pasivne posloucha seriovou linku (nic neposila) a po zapisu na disk
    overi, ze autoreload program znovu spustil, a ukaze jeho prvni vystup.
    Kdyz je port obsazeny (napr. otevreny Serial Monitor), nevadi to -
    soubory se nahraji a jen se neoveri spusteni."""

    def __init__(self, board):
        self.repl = None
        self.note = ""
        self.buf = bytearray()
        self.lock = threading.Lock()
        self.stop = threading.Event()
        try:
            port = board.port_or_none()
        except CpyError:
            port = None
        if not port:
            self.note = "seriovy port desky nenalezen"
            return
        try:
            self.repl = Repl(port)
        except CpyError:
            self.note = f"port {port} je obsazeny (Serial Monitor / REPL / graf?)"
            return
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        while not self.stop.is_set():
            try:
                data = self.repl.ser.read(self.repl.ser.in_waiting or 1)
            except Exception:                   # noqa: BLE001 - port zmizel
                break
            if data:
                with self.lock:
                    self.buf += data

    def _data(self):
        """Prijata data bez terminalovych escape sekvenci."""
        with self.lock:
            data = bytes(self.buf)
        return _CSI_RE.sub(b"", _OSC_RE.sub(b"", data))

    def _wait(self, cond, timeout):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if cond(self._data()):
                return True
            time.sleep(0.1)
        return cond(self._data())

    def close(self):
        self.stop.set()
        if self.repl:
            self.thread.join(0.5)
            self.repl.close()

    def report(self, expect_code=True, timeout=8.0, collect=1.5):
        if not self.repl:
            say(f"Spusteni neoveruji: {self.note}. Vystup programu uvidis v Serial Monitoru.", "info")
            return
        if not self._wait(lambda d: b"soft reboot" in d or _START_RE.search(d), timeout):
            warn("Deska se po zapisu nerestartovala - neni vypnuty autoreload? Spust program: cpy reset")
            return
        if not expect_code:
            say("Deska se restartovala.", "done")
            return
        if not self._wait(lambda d: _START_RE.search(d), 3):
            warn(f"Deska se restartovala, ale nespustila zadny program (chybi {CP_ENTRY}?).")
            return
        self._wait(lambda d: b"Code done running" in d[_START_RE.search(d).end():], collect)
        data = self._data()
        m = _START_RE.search(data)
        text = data[m.end():].decode("utf-8", "replace")
        rows = [r.rstrip() for r in text.splitlines()
                if r.strip() and not r.strip().startswith(_STATUS_LINES)][:12]
        failed = "Traceback" in text
        if failed:
            warn(f"Deska spustila {m.group(1).decode()}, ale program skoncil chybou:")
        else:
            say(f"Deska spustila {m.group(1).decode()}." + (" Prvni vystup:" if rows else ""), "done")
        for r in rows:
            say("   " + r, "error" if failed else None)


@contextlib.contextmanager
def write_session(board, opts, expect_code=True):
    """Zapis na disk desky.

    Vychozi: JEN zapis na disk, seriovy port se vubec nepouziva. Prikazy pro
    praci se soubory (upload, main, save, wipe, setup) tak funguji i s
    otevrenym Serial Monitorem nebo REPL v jinem okne. Novy kod spusti
    CircuitPython sam (autoreload), jeho vystup uvidis v Serial Monitoru
    nebo v 'cpy monitor'.

    Port se pouzije jen na vyslovne prani:
      --watch  port se jen poslouchaji (nic se neposila) a overi se, ze se
               program po zapisu spustil; ukaze se jeho prvni vystup
      --stop   program se pred zapisem zastavi a pak jednou spusti
               (pro velka nahravani nebo kdyz je autoreload vypnuty)"""
    if opts.has("stop"):
        with board_paused(board):
            yield
        return
    if not opts.has("watch"):
        yield                                   # zaverecnou vetu pise kazdy prikaz sam
        return
    watcher = RestartWatcher(board)
    try:
        yield
        watcher.report(expect_code)
    finally:
        watcher.close()


@contextlib.contextmanager
def board_paused(board, reload_after=True):
    """Zastavi program na desce (deska ceka v REPL - zapis na disk ji v tu
    chvili nerestartuje). Na konci spusti code.py jednou znovu (Ctrl+D)."""
    repl = None
    port = board.port_or_none()
    if port:
        try:
            repl = Repl(port)
            repl.interrupt()
            say("Program na desce zastaven (deska ceka v REPL).", "info")
            hw, how = picoed_hw_learn(repl, board.boot_info())
            if how == "zjistena":
                say(f"Verze HW: Pico:ed {hw} (zjistena a zapamatovana k UID desky).", "info")
        except CpyError as e:
            if repl:
                repl.close()
            repl = None
            warn(str(e).splitlines()[0] + " - deska se muze behem kopirovani restartovat.")
    else:
        warn("Seriovy port desky nenalezen - deska se muze behem kopirovani nekolikrat restartovat.")
    try:
        yield repl
    finally:
        if repl:
            try:
                if reload_after:
                    time.sleep(0.5)             # at system dopise data na disk
                    repl.ser.reset_input_buffer()
                    repl.rx.clear()
                    if repl.soft_reload():
                        say("Deska znovu spustila code.py.", "done")
                    else:
                        warn("Restart programu se nepodarilo overit (cpy reset).")
            except Exception as e:              # noqa: BLE001 - port mohl zmizet
                warn(f"Restart programu selhal: {e}")
            repl.close()


def plan_upload(drive, rels, force=False):
    """Ktere soubory se opravdu musi kopirovat (lisi se od desky)
    a kolik mista na disku navic zaberou. Cil na desce: board_path()."""
    plan, needed = [], 0
    for rel in rels:
        src, dst = PROJECT / rel, drive / board_path(rel)
        if not force and same_content(src, dst):
            continue
        old = dst.stat().st_size if dst.is_file() else 0
        needed += len(board_bytes(src)) - old
        plan.append(rel)
    return plan, needed


def check_space(drive, needed):
    free = shutil.disk_usage(drive).free
    if needed > free - 4096:
        raise CpyError(f"Na desce neni dost mista: potreba {needed} B, volno {free} B.")


# Zapis na disk CIRCUITPY selhal (casto 'Permission denied' / Errno 13): deska
# obcas hlasi disk jako chraneny proti zapisu. Overeno 2026-11-28: pomohl
# restart cele desky pres seriovy port - deska se znovu pripoji a disk je
# zase zapisovatelny. Teprve kdyz to nepomuze, je potreba odpojit napajeni.
CP_WRITE_TIPS = ("disk muze byt jen pro cteni - restartuj desku: .\\cpy reset --hard "
                 "(odpoji se z USB a znovu pripoji) a nahraj znovu",
                 "kdyz to nepomuze: odpoj USB kabel, vypni napajeni robota, zapni ho a kabel zapoj zpet",
                 "boot.py se storage.remount() dela disk pro PC jen pro cteni natrvalo - zkontroluj ho",
                 "nebyla deska behem zapisu odpojena?")

# Automaticky restart pri disku jen pro cteni (cpy save, upload, main, setup):
# misto rady "restartuj desku" to deska.py zkusi samo - jednou za prikaz.
# Pojistky (jinak se restart nezkousi a vypisou se rady CP_WRITE_TIPS):
#   - jen pri chybe ochrany proti zapisu (write_protected), ne pri jine chybe
#   - ne kdyz disk zamyka boot.py (storage.remount) - restart by nepomohl
#   - ne znovu do AUTO_RESTART_PAUSE s (Run on Save bezi pri kazdem Ctrl+S,
#     pri trvale chybe by se deska jinak restartovala dokola); cas posledniho
#     pokusu je u uzivatele v AUTO_RESTART_FILE (podle UID desky)
#   - ne kdyz je seriovy port obsazeny (Serial Monitor, REPL, --watch, --stop)
AUTO_RESTART_FILE = HW_FILE.parent / "auto_restart.json"
AUTO_RESTART_PAUSE = float(os.environ.get("DESKA_AUTO_RESTART_PAUSE") or 180)   # promenna jen pro testy
_AUTO_RESTART = {"tried": False, "restarted": False}


def write_protected(e):
    """Je chyba zapisu ochrana proti zapisu (disk jen pro cteni)?
    Errno 13 (Windows: Permission denied), Errno 30 (Linux/macOS: read-only
    file system), WinError 19 (write protect). Soubor otevreny jinym programem
    (WinError 32) to neni."""
    if not isinstance(e, OSError) or getattr(e, "winerror", None) == 32:
        return False
    return e.errno in (13, 30) or getattr(e, "winerror", None) in (5, 19)


def cp_auto_restart(board, drive, report):
    """Disk CIRCUITPY je jen pro cteni: zkusi jednou restartovat celou desku
    (microcontroller.reset pres seriovy port). Deska se odpoji z USB a znovu
    pripoji a disk byva zase zapisovatelny (overeno 2026-11-28). report(text,
    kind) vypisuje prubeh. Vraci disk po restartu (pismeno se muze zmenit),
    nebo None, kdyz se restart nezkousel nebo nepovedl."""
    if _AUTO_RESTART["tried"]:
        return None
    _AUTO_RESTART["tried"] = True
    with contextlib.suppress(OSError):
        if "remount" in (drive / "boot.py").read_text(encoding="utf-8", errors="replace"):
            report("disk zamyka boot.py (storage.remount) - restart desky by nepomohl", "warn")
            return None
    uid = board.boot_info()["uid"]
    key = uid or str(drive)
    state = {}
    with contextlib.suppress(Exception):
        state = json.loads(AUTO_RESTART_FILE.read_text(encoding="utf-8"))
    ago = time.time() - float(state.get(key, 0))
    if ago < AUTO_RESTART_PAUSE:
        report(f"desku jsem automaticky restartoval pred {int(ago)} s - znovu to nezkousim", "warn")
        return None
    port = board.port_or_none()
    if not port:
        report("seriovy port desky nenalezen - automaticky restart nejde", "warn")
        return None
    try:
        repl = Repl(port)
    except CpyError:
        report(f"disk {drive} je jen pro cteni; automaticky restart desky nejde - port {port} "
               "je obsazeny (Serial Monitor, REPL?)", "warn")
        return None
    report(f"disk {drive} je jen pro cteni - restartuji celou desku (port {port}) a zapis zopakuji", "warn")
    with repl:
        repl.interrupt()
        repl.fire_and_forget("import microcontroller\nmicrocontroller.reset()\n")
    state[key] = time.time()
    with contextlib.suppress(Exception):
        AUTO_RESTART_FILE.parent.mkdir(parents=True, exist_ok=True)
        AUTO_RESTART_FILE.write_text(json.dumps(state), encoding="utf-8")
    _AUTO_RESTART["restarted"] = True

    def port_back():
        return any(p.device == port or (uid and (p.serial_number or "").upper() == uid) for p in list_ports())

    def drive_back():
        for d in find_drives(DRIVE_LABEL):
            if (uid and read_boot_out(d)["uid"] == uid) or (not uid and str(d) == str(drive)):
                return d
        return None
    wait_for(lambda: not port_back(), 5, 0.1)  # port nejdriv zmizi ...
    if not wait_for(port_back, 20):              # ... a pak se vrati
        report("deska se po restartu neozvala", "error")
        return None
    new = wait_for(drive_back, 20)
    if not new:
        report("disk CIRCUITPY se po restartu neobjevil", "error")
        return None
    time.sleep(1)                               # disk se jeste dopripojuje
    board._drive, board._port = new, None
    report(f"deska restartovana, disk {new} je zpet - zkousim zapis znovu", "info")
    return new


def cp_write_tips():
    """Rady pri chybe zapisu - po neuspesnem automatickem restartu bez rady 'restartuj'."""
    if _AUTO_RESTART["restarted"]:
        return ("automaticky restart desky nepomohl", *CP_WRITE_TIPS[1:])
    return CP_WRITE_TIPS


def cp_write(board, drive, src, dst_rel, report, announce_bom=False):
    """Zapise soubor src na disk desky jako dst_rel. Kdyz je disk jen pro
    cteni, zkusi jednou automaticky restart desky (cp_auto_restart) a zapis
    zopakuje. Vraci disk (po restartu muze byt jiny), chybu zapisu vyhodi."""
    try:
        copy_file(src, drive / dst_rel, announce_bom=announce_bom)
        return drive
    except OSError as e:
        if not write_protected(e):
            raise
        new = cp_auto_restart(board, drive, report)
        if not new:
            raise
    copy_file(src, new / dst_rel, announce_bom=announce_bom)
    return new


def do_upload(drive, plan, board=None):
    """Zkopiruje soubory rychle za sebou (autoreload pak restartuje jen jednou).
    Vraci (pocet, disk) - disk se po automatickem restartu muze zmenit."""
    for rel in plan:
        dst = board_path(rel)
        say("Nahravam: " + col(rel, "dir" if "/" in rel else "file") + (f" -> {dst}" if dst != rel else ""))
        try:
            if board:
                drive = cp_write(board, drive, PROJECT / rel, dst, lambda t, k: say("   " + t, k),
                                 announce_bom=True)
            else:
                copy_file(PROJECT / rel, drive / dst)
        except OSError as e:
            raise CpyError(f"Kopirovani '{rel}' selhalo: {e}"
                           + "".join(f"\n       - {t}" for t in cp_write_tips()))
    return len(plan), drive


def board_entries(drive):
    return sorted((e for e in drive.iterdir() if e.name not in SYSTEM_ENTRIES), key=lambda e: e.name.lower())


def do_wipe(drive):
    errors = 0
    for e in board_entries(drive):
        try:
            if e.is_dir():
                shutil.rmtree(e)
                say("Smazano: " + col(e.name + "/", "dir"))
            else:
                e.unlink()
                say("Smazano: " + col(e.name, "file"))
        except OSError as ex:
            say(col("ERROR", "error") + f": {e.name}: {ex}")
            errors += 1
    if errors:
        raise CpyError(f"Nepodarilo se smazat polozek: {errors}")


# --- Spolecne kroky podrobneho vypisu (Steps) pro CircuitPython ---
def cp_step_drive(st, board):
    """Krok 'Disk desky CIRCUITPY': najde disk a vypise o nem udaje."""
    st.head("Disk desky CIRCUITPY")
    drive = board.drive_or_none()
    if not drive:
        st.fail("disk CIRCUITPY nenalezen.",
                *(["deska je v rezimu bootloaderu (disk RPI-RP2 / RP2350) - stiskni RESET"]
                  if find_boot_drives() else []),
                "je deska pripojena DATOVYM kabelem?",
                "je na desce CircuitPython (ne MicroPython)? Over: .\\cpy devices")
    boot = read_boot_out(drive)
    du = shutil.disk_usage(drive)
    st.info("disk:", f"{drive}  (volno {fmt_size(du.free)} z {fmt_size(du.total)})")
    st.info("firmware:", boot["line"] or "(boot_out.txt chybi)")
    return drive


def cp_step_port(st, board):
    """Krok 'Seriovy port desky': najde port a rekne, jak ho nasel."""
    st.head("Seriovy port desky")
    try:
        port = board.port_or_none()
    except CpyError as e:
        st.fail(str(e))
    if not port:
        st.fail("seriovy port desky s CircuitPythonem nenalezen.",
                "je deska pripojena? Over: .\\cpy devices",
                "port lze zadat rucne: --port COMx")
    uid = board.boot_info()["uid"]
    if board.opts.port:
        how = "zadan volbou --port / CIRCUITPY_PORT"
    elif uid and any(p.device == port for p in ports_for_uid(uid)):
        how = f"sparovan s diskem {board.drive_or_none()} podle UID {uid}"
    else:
        how = "podle USB VID:PID (disk CIRCUITPY nenalezen)"
    st.info("port:", port)
    st.info("nalezen:", how)
    return port


def open_repl_step(st, port):
    """Otevre seriovy port; kdyz nejde, ukonci krok srozumitelnou chybou."""
    try:
        return Repl(port)
    except CpyError as e:
        reason = str(e).splitlines()[0].split(": ", 1)[-1]
        st.fail(f"port {port} nelze otevrit.",
                f"duvod: {reason}",
                "neni otevreny Serial Monitor (odpoj ho: Stop Monitoring), REPL, graf "
                "nebo Thonny v jinem okne?")


def interrupt_step(st, repl, board=None):
    """Ctrl+C: zastavi program a dostane desku do REPL. S board navic
    zjisti verzi hardwaru Pico:ed, pokud jeste neni zapamatovana
    (program uz stoji, takze to nic dalsiho neprerusi)."""
    try:
        banner = repl.interrupt()
    except CpyError as e:
        st.fail(str(e), "odpoj a pripoj USB kabel a zkus to znovu")
    st.info("Ctrl+C:", "program zastaven, deska ceka v REPL")
    if b"safe mode" in banner.lower():
        st.info("pozor:", "deska je v NOUZOVEM REZIMU (safe mode) - viz .\\cpy check", "warn")
    elif board:
        hw, how = picoed_hw_learn(repl, board.boot_info())
        if how == "zjistena":
            st.info("verze HW:", f"Pico:ed {hw} (zjistena a zapamatovana k UID desky)", "done")
    return banner


def step_program_output(st, repl, seconds=2.5):
    """Krok 'Prvni vystup programu': par sekund cte, co program vypisuje
    (po restartu), a ukaze to. Vraci True, kdyz program skoncil chybou."""
    st.head(f"Prvni vystup programu ({seconds:g} s)")
    data = repl.read_for(seconds)
    text = _CSI_RE.sub(b"", _OSC_RE.sub(b"", data)).decode("utf-8", "replace")
    m = re.search(r"(\w+\.py) output:", text)       # CircuitPython ohlasi spusteny soubor
    if m:
        st.info("program:", m.group(1))
        text = text[m.end():]
    skip = _STATUS_LINES + ("MPY: soft reboot", "soft reboot")
    rows = [r.rstrip() for r in text.splitlines() if r.strip() and not r.strip().startswith(skip)]
    failed = "Traceback" in text
    if not rows:
        st.info("vystup:", "zatim nic (program nic nevypsal)")
    for r in rows[:15]:
        say("   | " + r, "error" if failed else None)
    if len(rows) > 15:
        st.info("", f"... a dalsich {len(rows) - 15} radku")
    return failed


def cp_upload_files(board, opts, rels, title, rules_info=True, skipped=()):
    """Spolecny postup pro 'cpy upload' a 'cpy main' s podrobnym vypisem."""
    st = Steps(title)

    # 1) Co se nahrava
    st.head("Co se nahrava")
    if rules_info:
        st.info("pravidla:", f"{rules_rel()} - {rule_sections_text('cpy')}")
        if skipped:
            st.info("vynechano:", f"{len(skipped)} polozek (co a proc: .\\cpy files)")
        if (PROJECT / CP_ENTRY).is_file() and CP_ENTRY not in rels:
            st.info("pozor:", f"{CP_ENTRY} pravidla vylucuji - nenahraje se", "warn")
    problems = board_layout(rels, "cpy")[1]
    if problems:
        st.fail("soubory by se na desce prepsaly.", *problems,
                "prejmenuj jeden z nich (na desce jsou lib/, lib_cpy/ i lib_mpy/ v jedne slozce lib)")
    git_conflict_step(st, [PROJECT / r for r in rels if (PROJECT / r).is_file()])
    minify_report(st, "cpy", [PROJECT / r for r in rels])
    for rel in rels:
        if not (PROJECT / rel).is_file():
            st.fail(f"soubor '{rel}' v projektu neexistuje.")
        st.info("soubor:", f"{rel} ({(PROJECT / rel).stat().st_size} B)")
        if has_bom(PROJECT / rel):
            st.info("pozor:", f"{rel} ma BOM - na desku pujde bez nej", "warn")
    if not rels:
        st.done(f"Konec: v projektu neni nic k nahrani (vse vylucuji pravidla v {rules_rel()}).")
        return

    # 2) Disk
    drive = cp_step_drive(st, board)

    # 3) Porovnani s deskou
    st.head("Porovnani s deskou")
    plan, needed = plan_upload(drive, rels, opts.has("all"))
    if opts.has("all"):
        st.info("volba --all:", "nahraji vsechno bez porovnani")
    st.info("zmenene:", f"{len(plan)}  " + ", ".join(plan) if plan else "0")
    st.info("beze zmeny:", len(rels) - len(plan))
    if not plan:
        st.done("Konec: na desce je vse aktualni, neni co nahravat. (Znovu spustit program: .\\cpy reset)")
        return
    free = shutil.disk_usage(drive).free
    if needed > free - 4096:
        st.fail(f"na desce neni dost mista (potreba {needed} B, volno {free} B).",
                "smaz z desky nepotrebne soubory: .\\cpy list, .\\cpy wipe")

    # 4) Nahravani
    st.head("Nahravani")
    if opts.has("stop"):
        st.info("zpusob:", "--stop: program se pres seriovy port zastavi a po zapisu jednou spusti")
    elif opts.has("watch"):
        st.info("zpusob:", "primo na disk, pak --watch: posloucham seriovy port")
    else:
        st.info("zpusob:", "primo na disk (seriovy port se nepouziva)")
    t0 = time.monotonic()
    with write_session(board, opts):
        for rel in plan:
            try:
                drive = cp_write(board, drive, PROJECT / rel, board_path(rel),
                                 lambda t, k: st.info("restart:", t, k))
            except OSError as e:
                st.fail(f"zapis '{rel}' na disk {drive} selhal: {e}", *cp_write_tips())
            dst = board_path(rel)
            st.info("nahrano:", f"{rel}" + (f" -> {dst}" if dst != rel else "")
                    + f" ({(drive / dst).stat().st_size} B)")
    if (drive / "main.py").exists() and (drive / CP_ENTRY).exists():
        st.info("pozor:", "na desce je i main.py - CircuitPython ho ignoruje (spousti code.py)", "warn")
    st.done(f"Hotovo: nahrano {len(plan)} souboru za {time.monotonic() - t0:.1f} s. "
            "CircuitPython program sam restartuje (autoreload).")


def cp_upload(board, opts):
    """cpy upload: nahraje projekt (jen zmenene soubory) podle .vscode/upload.toml."""
    files, skipped = project_walk("cpy")
    cp_upload_files(board, opts, files, "Nahrani projektu na desku s CircuitPythonem", skipped=skipped)


def cp_main(board, opts):
    """cpy main: nahraje jen code.py."""
    cp_upload_files(board, opts, [CP_ENTRY], f"Nahrani {CP_ENTRY} na desku s CircuitPythonem",
                    rules_info=False)


def _fmt_mtime(path):
    with contextlib.suppress(OSError):
        return time.strftime("%d.%m.%Y %H:%M:%S", time.localtime(path.stat().st_mtime))
    return "?"


def cp_save(board, opts):
    """cpy save <soubor>: vola Run on Save po Ctrl+S. Zkopiruje JEDEN soubor,
    pokud ho pravidla (upload.toml) povoluji a lisi se od desky. Seriovou linku
    nepouziva (studenti mivaji otevreny Serial Monitor).

    Vypis je zamerne podrobny a po krocich (jako puvodni copy.ps1), aby se
    v panelu Output -> Run On Save dalo poznat, kde presne je problem:
      1) ulozeny soubor   2) pravidla upload.toml   3) disk CIRCUITPY
      4) cil na desce a porovnani obsahu   5) kopirovani
    Chyba se vzdy ohlasi jako 'ERROR: v kroku N - ...' s radou, co s ni delat."""
    if not opts.args:
        raise CpyError("Pouziti: cpy save <soubor>")
    raw = opts.args[0]
    st = Steps("Run on Save: kopirovani ulozeneho souboru na desku CIRCUITPY")

    # 1) Ulozeny soubor
    st.head("Ulozeny soubor")
    src = Path(raw) if Path(raw).is_absolute() else PROJECT / raw
    st.info("zadano:", raw)
    st.info("projekt:", PROJECT)
    try:
        rel = src.resolve().relative_to(PROJECT.resolve()).as_posix()
    except ValueError:
        st.info("vysledek:", "soubor neni soucasti projektu -> nekopiruji")
        st.done("Konec: soubor mimo projekt se na desku nekopiruje.")
        return 0
    st.info("v projektu:", rel)
    if not src.is_file():
        st.fail(f"soubor '{src}' neexistuje.", "byl mezitim prejmenovan nebo smazan?")
    st.info("velikost:", f"{src.stat().st_size} B, ulozen {_fmt_mtime(src)}")
    if src.suffix.lower() == ".py" and minify_enabled("cpy"):
        st.info("zmenseni:", minify_info("cpy"))
        st.info("", ("tento soubor se NEZMENSI (" + ("vychozi - ladis ho" if src.name in NO_MINIFY
                     else "minify exclude") + ")") if minify_excluded(src)
                else f"tento soubor se zmensi: na desku jde {len(board_bytes(src))} B")

    # 2) Pravidla upload.toml
    st.head("Pravidla (co se na desku kopiruje)")
    st.info("soubor:", f"{rules_rel()} - {rule_sections_text('cpy')}")
    ok, reason = upload_check(rel, "cpy")
    if ok:
        parent = rel.rsplit("/", 1)[0] if "/" in rel else ""
        while ok and parent:                    # soubor ve vynechane slozce (napr. pc/x/y.py)
            ok, why = upload_dir_check(parent, "cpy")
            reason = reason if ok else f"slozka {parent}/: {why}"
            parent = parent.rsplit("/", 1)[0] if "/" in parent else ""
    if not ok:
        st.info("vysledek:", f"NEKOPIRUJE SE ({reason})")
        st.done(f"Konec: '{rel}' se na desku nekopiruje. Jestli tam patri, uprav {rules_rel()}.")
        return 0
    st.info("vysledek:", f"kopiruje se ({reason})")

    # 3) Disk CIRCUITPY
    drive = cp_step_drive(st, board)
    free = shutil.disk_usage(drive).free

    # 4) Cil na desce a porovnani
    st.head("Cil na desce")
    dst = drive / board_path(rel)
    st.info("cil:", dst)
    if dst.is_file():
        st.info("na desce:", f"{dst.stat().st_size} B, zmenen {_fmt_mtime(dst)}")
    else:
        st.info("na desce:", "zatim neni (novy soubor)")
    if has_bom(src):
        st.info("pozor:", "soubor je ulozeny jako 'UTF-8 with BOM' - na desku pujde bez BOM", "warn")
    if same_content(src, dst):
        st.info("porovnani:", "obsah je stejny -> nekopiruji (program se zbytecne nerestartuje)")
        st.done(f"Konec: '{rel}' je na desce aktualni.")
        return 0
    st.info("porovnani:", "obsah se lisi -> kopiruji")
    needed = len(board_bytes(src)) - (dst.stat().st_size if dst.is_file() else 0)
    if needed > free - 4096:
        st.fail(f"na desce neni dost mista (potreba {needed} B, volno {free} B).",
                "smaz z desky nepotrebne soubory: .\\cpy list, .\\cpy wipe")

    # 5) Kopirovani
    st.head("Kopirovani")
    t0 = time.monotonic()
    try:
        drive = cp_write(board, drive, src, board_path(rel), lambda t, k: st.info("restart:", t, k))
        dst = drive / board_path(rel)
    except OSError as e:
        st.fail(f"zapis na disk {drive} selhal: {e}", *cp_write_tips())
    st.info("vysledek:", f"OK, zapsano {dst.stat().st_size} B za {time.monotonic() - t0:.2f} s")
    st.done(f"Hotovo: {rel} -> {dst}. CircuitPython program sam restartuje (autoreload).")
    return 0


def cp_runmain(board, opts):
    """cpy runmain [soubor]: posle program do RAM desky a spusti ho (raw REPL).
    Na disk se nic nezapisuje. Moduly, ktere program importuje, se ale
    nacitaji Z DESKY - proto upozorni na zastarale soubory."""
    rel = opts.args[0] if opts.args else CP_ENTRY
    src = Path(rel) if Path(rel).is_absolute() else (Path.cwd() / rel)
    if not src.is_file():
        src = PROJECT / rel
    if not src.is_file():
        raise CpyError(f"Soubor '{rel}' nenalezen.")
    drive = board.drive_or_none()
    if drive:
        others = [r for r in project_files() if r.endswith((".py", ".mpy"))
                  and not (src.parent == PROJECT and r == src.name)]
        stale = plan_upload(drive, others)[0]
        if stale:
            warn("Importy se nacitaji z desky a tyto soubory tam maji starsi verzi: "
                 + ", ".join(stale) + " (nahraj je: cpy upload)")
    code = src.read_text(encoding="utf-8-sig")
    with Repl(board.port) as repl:
        repl.interrupt()
        say(f"Spoustim {src.name} z RAM (bez zapisu na disk). Preruseni: Ctrl+C", "info")
        line()
        repl.enter_raw()
        repl.raw_send(code)
        flt = OscFilter()
        err = b""
        try:
            _, err = repl.raw_collect(lambda d: write_raw(flt.feed(d)), timeout=None)
        except KeyboardInterrupt:
            repl.write(b"\x03")
            with contextlib.suppress(CpyError):
                _, err = repl.raw_collect(lambda d: write_raw(flt.feed(d)), timeout=5)
            say()
            say("Program prerusen (Ctrl+C).", "warn")
        repl.exit_raw()
        failed = err.strip() and b"KeyboardInterrupt" not in err
        if failed:
            say(err.decode("utf-8", "replace").rstrip(), "error")
        line()
        say("Deska ceka v REPL. Spustit code.py z disku: cpy reset", "info")
        if failed:
            raise CpyError(f"{src.name} skoncil chybou.")


def cp_repl(board, opts):
    """cpy repl: zastavi program a otevre interaktivni konzoli Pythonu."""
    if not stdin_is_console():
        raise CpyError("REPL potrebuje interaktivni terminal.")
    st = Steps("Konzole (REPL) desky s CircuitPythonem")
    port = cp_step_port(st, board)
    st.head("Zastaveni programu")
    with open_repl_step(st, port) as repl:
        banner = interrupt_step(st, repl, board)
        st.head("Konzole")
        st.info("konec:", "Ctrl+]  (program na desce pak stoji)")
        st.info("Ctrl+D:", "restart code.py")
        st.info("Ctrl+C:", "preruseni prikazu / programu")
        line()
        write_raw(OscFilter().feed(banner.rstrip(b"> ").rstrip() + b"\r\n>>> "))
        terminal(repl.ser)
        say()
    st.done("REPL ukoncen. Pokud program na desce stoji, spustis ho: tlacitko Restartovat program "
            "nebo .\\cpy reset")


def cp_monitor(board, opts):
    """cpy monitor: jen cte a vypisuje vystup desky (nic neposila)."""
    save = monitor_save_path(opts)                 # chybna volba driv, nez se hleda deska
    monitor_port(board.port, opts.has("restart"), save, tool="cpy")


def monitor_port(port, restart=False, save=None, tool="cpy"):
    """cpy/mpy monitor: jen cte a vypisuje vystup desky (nic neposila).
    restart: nejdriv Ctrl+C a mekky restart Ctrl+D - program bezi od zacatku
    (CircuitPython spusti code.py, MicroPython main.py).
    save: cesta zaznamu (MonitorLog, .txt), None = neukladat."""
    log = MonitorLog(save) if save is not None else None
    try:
        with Repl(port) as repl:
            say(f"Pouzivam port: {col(repl.port, 'info')}")
            if restart:
                repl.interrupt()
                repl.soft_reload()
                say("Program na desce spusten znovu.", "info")
            if log is not None:
                say(f"Ukladam vystup do {show_path(log.base)} "
                    "(jine jmeno: --save=jmeno, neukladat: --no-save).", "info")
            say("Sleduji vystup desky (nic neposilam). Konec: Ctrl+C", "info")
            line()
            flt = OscFilter()

            def show(data):
                write_raw(flt.feed(data))
                if log is not None:
                    log.feed(data)

            show(repl._take())
            # Ctrl+C jako klavesa (jako u REPL): signal by dostal i cmd.exe, ve kterem
            # bezi cpy.cmd / mpy.cmd, a po konci by se ptal 'Terminate batch job (Y/N)?'
            try:
                with ctrl_c_as_key():
                    while not monitor_stop_key():
                        try:
                            data = repl.ser.read(repl.ser.in_waiting or 1)      # timeout 0.05 s
                        except Exception as e:          # noqa: BLE001
                            raise CpyError(f"Spojeni s deskou bylo preruseno: {e}")
                        show(data)
            except KeyboardInterrupt:                   # Linux, macOS (a Windows bez konzole)
                pass
            say()
            line()
            say("Sledovani ukonceno.", "done")
    finally:                                            # i pri odpojeni desky - zaznam zustane
        if log is not None:
            log.close()
            if log.path is not None:
                say(f"Ulozeno: {show_path(log.path)} ({log.lines} radku). "
                    f"Graf z nej: .\\{tool} plot --file={show_path(log.path)}", "done")
            else:
                say("Nic se neulozilo - deska nic neposlala.", "info")


def monitor_stop_key():
    """Windows: byl stisknut Ctrl+C (nebo Ctrl+] jako v REPL)? Jine klavesy se
    zahodi - monitor do desky nic neposila. Jinde konci signal (KeyboardInterrupt)."""
    if not IS_WIN:
        return False
    import msvcrt
    while msvcrt.kbhit():
        if msvcrt.getwch() in ("\x03", "\x1d"):
            return True
    return False


def cp_list(board, opts):
    """cpy list: stromovy vypis disku CIRCUITPY (cte se primo z disku)."""
    drive = board.drive
    say(f"Disk desky: {col(drive, 'info')}")
    say("Obsah zarizeni:", "info")
    line()
    stats = print_tree(tree_from_disk(drive))
    du = shutil.disk_usage(drive)
    line()
    say(f"Souboru: {stats['files']}, velikost {fmt_size(stats['bytes'])}  |  "
        f"disk {fmt_size(du.total)}, volno {fmt_size(du.free)}")


CP_CHECK_SNIPPET = """
import sys, gc, supervisor, microcontroller
gc.collect()
print("verze   :", ".".join(str(v) for v in sys.implementation.version[:3]))
try:
    print("cpu     :", microcontroller.cpu.frequency // 1000000, "MHz, %.1f C" % microcontroller.cpu.temperature)
except Exception:
    pass
print("ram     :", gc.mem_free(), "B volno")
print("reload  :", "automaticky" if supervisor.runtime.autoreload else "VYPNUTY")
try:
    print("safe    :", supervisor.runtime.safe_mode_reason)
except AttributeError:
    pass
"""


def cp_check_writable(board, drive):
    """cpy check: je disk CIRCUITPY zapisovatelny? Zjistuje se bez zapisu
    (drive_read_only). Jen pro cteni -> jednou automaticky restart desky jako
    pri nahravani (cp_auto_restart, se stejnymi pojistkami). Vraci (disk, ok);
    disk se po restartu muze zmenit."""
    if not drive_read_only(drive):              # False = zapisovatelny, None = nejde zjistit
        return drive, True
    warn(f"Disk {drive} je jen pro cteni (deska ho hlasi chraneny proti zapisu) - nahrat program nepujde.")
    new = cp_auto_restart(board, drive, lambda t, k: say("   " + t, k))
    if new and not drive_read_only(new):
        say(f"   zapis   : po restartu desky je disk {new} zase zapisovatelny", "done")
        return new, True
    tips = cp_write_tips()
    with contextlib.suppress(OSError):
        if "remount" in ((new or drive) / "boot.py").read_text(encoding="utf-8", errors="replace"):
            tips = ("boot.py se storage.remount() zamyka disk pro PC - smaz ho z programu na desce: "
                    "v .\\cpy repl napis  import os; os.remove('/boot.py')  a pak .\\cpy reset --hard",)
    say(col("ERROR", "error") + f": Disk {new or drive} zustava jen pro cteni."
        + "".join(f"\n       - {t}" for t in tips))
    return new or drive, False


def cp_check(board, opts):
    """cpy check: diagnostika - disk (i zda je zapisovatelny), firmware, port, test REPL."""
    problems = 0
    say("1) Disk CIRCUITPY", "info")
    drive = board.drive_or_none()
    if not drive:
        say(col("ERROR", "error") + ": Disk CIRCUITPY nenalezen.\n" + why_no_circuitpy())
        problems += 1
    else:
        drive, ok = cp_check_writable(board, drive)
        if not ok:
            problems += 1
        du = shutil.disk_usage(drive)
        boot = read_boot_out(drive)
        say(f"   disk    : {drive}  ({fmt_size(du.total)}, volno {fmt_size(du.free)})")
        say(f"   firmware: {boot['line'] or '(boot_out.txt chybi)'}")
        if boot["board_id"]:
            say(f"   deska   : {boot['board_id']}   UID {boot['uid']}")
        if boot["board_id"] == PICOED_BOARD_ID:
            hw = hw_of(boot["uid"])
            say(f"   verze HW: Pico:ed {hw} (zapamatovana, {HW_FILE})" if hw
                else "   verze HW: zatim nezjistena - zjisti se v kroku 3 (test REPL)")
        if (drive / CP_ENTRY).is_file():
            say(f"   {CP_ENTRY:<8}: OK ({(drive / CP_ENTRY).stat().st_size} B)")
        elif (drive / "main.py").is_file():
            warn(f"Chybi {CP_ENTRY}, CircuitPython spusti main.py (MicroPython program?).")
        else:
            warn(f"Na desce chybi {CP_ENTRY} - deska nic nespusti (cpy main).")
        if (drive / CP_ENTRY).is_file() and (drive / "main.py").is_file():
            warn("Na desce je code.py i main.py - main.py se nespousti, lze ho smazat.")
        boot_py = drive / "boot.py"
        if boot_py.is_file():
            text = boot_py.read_text(encoding="utf-8", errors="replace")
            say("   boot.py : je na desce" + (" (meni pristup k disku - storage.remount!)"
                                             if "remount" in text or "disable_usb_drive" in text else ""))
        if du.free < 20 * 1024:
            warn("Na desce zbyva malo mista.")
    line()

    say("2) Seriovy port", "info")
    port = None
    try:
        port = board.port_or_none()
    except CpyError as e:
        say(col("ERROR", "error") + ": " + str(e))
        problems += 1
    for p in list_ports():
        if p.device == port:
            say(f"   {p.device}: deska s CircuitPythonem  (USB {vidpid(p)})", "done")
        elif is_micropython_port(p):
            say(f"   {p.device}: {known_name(p, MP_DEVICES) or 'MicroPython'} - neni CircuitPython, pouzij mpy")
    if not port and not opts.port:
        say(col("ERROR", "error") + ": Seriovy port desky nenalezen.")
        problems += 1
    if find_boot_drives():
        warn("Je pripojena deska v rezimu bootloaderu (disk RPI-RP2 / RP2350).")
    line()

    if port and not opts.has("no-repl"):
        say("3) Test REPL (program na desce se zastavi a pak znovu spusti)", "info")
        try:
            with Repl(port) as repl:
                banner = repl.interrupt()
                if b"safe mode" in banner.lower():
                    warn("Deska je v NOUZOVEM REZIMU (safe mode) - viz cpy monitor / boot_out.txt.")
                    problems += 1
                out = repl.run_snippet(CP_CHECK_SNIPPET)
                for row in out.splitlines():
                    if row.strip():
                        say("   " + row.rstrip())
                say("   REPL OK", "done")
                hw, how = picoed_hw_learn(repl, board.boot_info())
                if how == "zjistena":
                    say(f"   verze HW: Pico:ed {hw} (zjistena podle pull-up rezistoru na GP0/GP1, "
                        "zapamatovana k UID desky)", "done")
                if "VYPNUTY" in out:
                    warn("Autoreload je vypnuty - zapis na disk novy kod nespusti "
                         "(pouzij cpy upload --stop nebo cpy reset).")
                if repl.soft_reload():
                    say("   code.py znovu spusten.")
        except CpyError as e:
            say(col("ERROR", "error") + ": " + str(e))
            problems += 1
        line()

    if problems:
        raise CpyError(f"Diagnostika nasla problemy: {problems}")
    say("Diagnostika bez problemu.", "done")


def step_confirm(st, question, opts):
    """Krok 'Potvrzeni': --yes (napr. dialog v panelu) nebo otazka v terminalu."""
    st.head("Potvrzeni")
    if opts.has("yes"):
        st.info("potvrzeno:", "predem (volba --yes, napr. dialog v panelu VS Code)")
        return
    if not confirm(question, opts):
        st.done("Zruseno - nic se nesmazalo.", "warn")
        raise CpyError("Zruseno.")
    st.info("potvrzeno:", "v terminalu")


def cp_wipe(board, opts):
    """cpy wipe: smaze obsah disku (boot_out.txt zustane). --format preformatuje."""
    st = Steps("Smazani desky s CircuitPythonem" + (" (preformatovani)" if opts.has("format") else ""))
    drive = cp_step_drive(st, board)

    if opts.has("format"):
        step_confirm(st, f"Preformatovat disk {drive}? VSECHNA data na desce zmizi.", opts)
        st.head("Preformatovani (storage.erase_filesystem)")
        port = cp_step_port(st, board)
        with open_repl_step(st, port) as repl:
            interrupt_step(st, repl)
            repl.fire_and_forget("import storage\nstorage.erase_filesystem()\n")
        st.info("formatuji:", "deska se po naformatovani sama restartuje")
        board._drive = None
        time.sleep(2)
        drive = wait_for(lambda: board.drive_or_none(), 30)
        if not drive:
            st.fail("disk CIRCUITPY se po formatovani neobjevil.", "odpoj a pripoj USB kabel")
        st.info("disk:", f"{drive} znovu pripojen (obsahuje vychozi code.py)")
        st.done("Hotovo: disk desky je preformatovany.")
        return

    # 2) Obsah desky
    st.head("Obsah desky")
    entries = board_entries(drive)
    files = sum(1 for e in entries for f in ([e] if e.is_file() else e.rglob("*")) if f.is_file())
    st.info("polozek:", f"{len(entries)} v koreni, celkem {files} souboru")
    if entries:
        st.info("", ", ".join(e.name + ("/" if e.is_dir() else "") for e in entries[:10])
                + (", ..." if len(entries) > 10 else ""))
    if not entries:
        st.done("Konec: deska je uz prazdna, neni co mazat.")
        return

    # 3) Potvrzeni
    step_confirm(st, f"Smazat obsah disku {drive}? Operace je NEVRATNA.", opts)

    # 4) Mazani
    st.head("Mazani")
    errors = []
    with write_session(board, opts, expect_code=False):
        for e in entries:
            is_dir = e.is_dir()
            try:
                if is_dir:
                    shutil.rmtree(e)
                else:
                    e.unlink()
                st.info("smazano:", e.name + ("/" if is_dir else ""))
            except OSError as ex:
                errors.append(e.name)
                st.info("NELZE:", f"{e.name}: {ex}", "error")

    # 5) Kontrola
    st.head("Kontrola")
    left = board_entries(drive)
    if left:
        st.fail(f"na desce zustalo {len(left)} polozek: " + ", ".join(e.name for e in left[:10]),
                "nejsou soubory jen pro cteni nebo otevrene v jinem programu?",
                "uplne smazani: .\\cpy wipe --format")
    st.info("vysledek:", "deska je prazdna (boot_out.txt a systemove polozky zustavaji)")
    st.done("Hotovo: deska vymazana. Novy program nahrajes tlacitkem Nahrat projekt (.\\cpy upload).")


def cp_setup(board, opts):
    """cpy setup: smaze desku, nahraje cely projekt a vypise obsah."""
    drive = board.drive
    if not confirm(f"Smazat obsah {drive} a nahrat projekt?", opts):
        raise CpyError("Zruseno.")
    with write_session(board, opts):
        say("")
        say("KROK 1/3: mazani desky", "info")
        line()
        do_wipe(drive)
        say("")
        say("KROK 2/3: nahravani projektu", "info")
        line()
        plan, needed = plan_upload(drive, project_files(), True)
        check_space(drive, needed)
        _count, drive = do_upload(drive, plan, board)
    say("")
    say("KROK 3/3: obsah desky", "info")
    line()
    print_tree(tree_from_disk(drive))
    line("=")
    say("Deska je pripravena.", "done")


def cp_stop(board, opts):
    """cpy stop: zastavi program (Ctrl+C). S --wait nejdriv pocka, az se
    deska pripoji - tak jde zastavit i program, ktery desku hned po
    startu zahlti (nahrada puvodniho comStop.py)."""
    if opts.has("wait") and not board.port_or_none():
        say("Cekam na pripojeni desky... (preruseni: Ctrl+C)", "info")
        while not board.port_or_none():
            board._drive = None
            time.sleep(0.1)
    with Repl(board.port) as repl:
        banner = repl.interrupt()
    if b"safe mode" in banner.lower():
        warn("Deska je v nouzovem rezimu (safe mode).")
    say("Program zastaven, deska ceka v REPL. Znovu spustit: cpy reset", "done")


def cp_reset(board, opts):
    """cpy reset: znovu spusti code.py a ukaze jeho prvni vystup.
    --hard restartuje celou desku (jako tlacitko RESET)."""
    hard = opts.has("hard")
    st = Steps("Restart " + ("cele desky" if hard else "programu na desce") + " s CircuitPythonem")
    port = cp_step_port(st, board)
    drive = board.drive_or_none()
    if drive:
        st.info("code.py:", "na desce je" if (drive / CP_ENTRY).is_file()
                else "NA DESCE CHYBI - deska nema co spustit (nahraj projekt)",
                None if (drive / CP_ENTRY).is_file() else "warn")

    if hard:
        uid = board.boot_info()["uid"]
        st.head("Restart cele desky (microcontroller.reset)")
        with open_repl_step(st, port) as repl:
            interrupt_step(st, repl, board)
            repl.fire_and_forget("import microcontroller\nmicrocontroller.reset()\n")

        def back():
            return any(p.device == port or (uid and (p.serial_number or "").upper() == uid)
                       for p in list_ports())
        wait_for(lambda: not back(), 5, 0.1)    # port nejdriv zmizi ...
        st.info("port:", "odpojen, cekam na znovupripojeni")
        if not wait_for(back, 20):              # ... a pak se vrati
            st.fail("deska se po restartu neozvala.", "odpoj a pripoj USB kabel")
        st.info("port:", "znovu pripojen")
        st.done("Hotovo: deska restartovana, code.py se spousti. Vystup: Serial Monitor nebo .\\cpy monitor")
        return

    st.head("Restart programu")
    with open_repl_step(st, port) as repl:
        interrupt_step(st, repl, board)
        if not repl.soft_reload():
            st.fail("deska na Ctrl+D neodpovedela.", "zkus .\\cpy reset --hard nebo tlacitko RESET na desce")
        st.info("Ctrl+D:", "mekky restart - CircuitPython spousti code.py")
        failed = step_program_output(st, repl)
    if failed:
        st.done("Program skoncil chybou - viz vystup vyse (radek a typ chyby).", "warn")
    else:
        st.done("Hotovo: program bezi. Dalsi vystup: Serial Monitor nebo .\\cpy monitor")


def cp_plot(board, opts):
    """cpy plot: zivy graf hodnot ze seriove linky."""
    x_col, y_cols, y2_cols, split = plot_options(opts)
    file = plot_file_option(opts)
    if file is not None:                        # ulozene mereni - deska neni potreba
        run_plotter(None, f"Graf - {file.name}", opts.number("seconds"), x_col, y_cols, y2_cols, split,
                    file=file, tool="cpy")
        return
    save = plot_save_path(opts)
    run_plotter(board.port, "Graf - CircuitPython", opts.number("seconds"), x_col, y_cols, y2_cols, split,
                save=save, tool="cpy")


def cp_excel(board, opts):
    """cpy excel [soubor]: ulozene mereni pro cesky Excel (deska neni potreba)."""
    plot_excel(opts)


def cp_lib(board, opts):
    """cpy lib ...: knihovny Adafruit pres nastroj circup (zapisuje na disk)."""
    chk = subprocess.run([TOOL_PY, "-m", "circup", "--version"], capture_output=True)
    if chk.returncode != 0:
        raise CpyError(f"Chybi nastroj circup: {pip_cmd('circup')}")
    drive = board.drive
    args = opts.args or ["freeze"]
    say("circup " + " ".join(args), "info")
    line()
    return subprocess.call([TOOL_PY, "-m", "circup", "--path", str(drive)] + args)


def cp_open(board, opts):
    """cpy open: otevre disk CIRCUITPY ve spravci souboru."""
    drive = board.drive
    if IS_WIN:
        os.startfile(str(drive))
    elif sys.platform == "darwin":
        subprocess.call(["open", str(drive)])
    else:
        subprocess.call(["xdg-open", str(drive)])
    say(f"Otevren disk {drive}", "done")


def to_bootloader(board):
    with Repl(board.port) as repl:
        repl.interrupt()
        say("Prepinam desku do bootloaderu...", "info")
        repl.fire_and_forget("import microcontroller\n"
                             "microcontroller.on_next_reset(microcontroller.RunMode.BOOTLOADER)\n"
                             "microcontroller.reset()\n")
    drive = wait_for(lambda: (find_boot_drives() or [None])[0], 20)
    if not drive:
        raise CpyError("Disk RPI-RP2 / RP2350 se neobjevil. Drz tlacitko BOOTSEL a stiskni RESET.")
    say(f"Deska je v bootloaderu: disk {drive}", "done")
    return drive


def cp_bootloader(board, opts):
    """cpy bootloader: prepne desku do rezimu BOOTSEL (disk RPI-RP2 / RP2350)."""
    to_bootloader(board)
    say("Ven z bootloaderu: stiskni RESET, nebo nahraj firmware: cpy flash <soubor.uf2>", "info")


def cp_flash(board, opts):
    """cpy flash <soubor.uf2>: nahraje firmware (zkopiruje .uf2 na disk RPI-RP2 / RP2350).
    Soubor pro jiny cip nez deska odmitne (bootloader by ho tise ignoroval):
    deska s CircuitPythonem - cip z boot_out.txt jeste pred prepnutim do bootloaderu,
    deska v bootloaderu - cip z INFO_UF2.TXT."""
    if not opts.args:
        raise CpyError("Zadej soubor s firmwarem: cpy flash <soubor.uf2>   (firmware pro desky kurzu: firmware/)")
    uf2 = Path(opts.args[0])
    if not uf2.is_file() or uf2.suffix.lower() != ".uf2":
        raise CpyError(f"'{uf2}' neni soubor .uf2")
    boot = find_boot_drives()
    if boot:
        target = boot[0]
        check_uf2_for(uf2, boot_drive_chip(target))
    else:
        if not board.drive_or_none():
            raise CpyError("Deska neni v bootloaderu ani nema disk CIRCUITPY.\n"
                           "       Drz tlacitko BOOTSEL a stiskni RESET (objevi se disk RPI-RP2 nebo RP2350).")
        check_uf2_for(uf2, board_line_chip(board.boot_info()["line"]))
        if not confirm(f"Prepnout desku do bootloaderu a nahrat {uf2.name}?", opts):
            raise CpyError("Zruseno.")
        target = to_bootloader(board)
        check_uf2_for(uf2, boot_drive_chip(target))
    # Co je pripojene uz ted (jine desky) - po nahrani se ceka na NOVY disk nebo port
    others = {str(d) for d in find_drives(DRIVE_LABEL)}
    other_ports = {p.device for p in list_ports()}
    say(f"Nahravam {uf2.name} ({fmt_size(uf2.stat().st_size)}) na {target} ...", "info")
    with contextlib.suppress(OSError):          # deska se po zapisu sama odpoji
        shutil.copyfile(uf2, target / uf2.name)
    board._drive = None
    if not wait_for(lambda: not Path(target).exists(), 60):
        raise CpyError(f"Deska zustala v bootloaderu (disk {target}) - je soubor .uf2 urceny pro tuto desku?")
    drive, port = flash_wait_back(others, other_ports, 30)
    if drive:
        say(f"Firmware nahran: {read_boot_out(drive)['line']} (disk {drive})", "done")
    elif port and is_micropython_port(port):
        say(f"Firmware nahran: deska se ozvala jako MicroPython na {port.device} - ovladej ji prikazy mpy.", "done")
    elif port:
        say(f"Firmware nahran: deska se ozvala na {port.device} ({port.description}).", "done")
    else:
        say("Firmware nahran. Deska se zatim neozvala (disk CIRCUITPY ani seriovy port) - over .\\cpy devices.", "done")


def flash_wait_back(others, other_ports, timeout):
    """Po nahrani firmwaru: novy disk CIRCUITPY (CircuitPython) nebo novy seriovy
    port (MicroPython, jiny firmware), ktery pred nahranim nebyl - ne disk jine
    pripojene desky. Disk ma prednost: u CircuitPythonu se port objevi driv nez disk.
    Vraci (disk | None, port | None)."""
    end = time.monotonic() + timeout
    port = None
    while time.monotonic() < end:
        new = [d for d in find_drives(DRIVE_LABEL) if str(d) not in others]
        if new:
            return new[0], None
        ports = [p for p in list_ports() if p.device not in other_ports]
        if ports:
            port = ports[0]
            if is_micropython_port(port):           # jinak (CircuitPython) pockat jeste na disk
                return None, port
        time.sleep(0.5)
    return None, port


def cp_select(board, opts):
    """cpy select [disk|port|jmeno|auto]: vybere aktivni desku pro CircuitPython."""
    target = " ".join(opts.args) if opts.args else None
    drives = find_drives(DRIVE_LABEL)
    if target:
        if target.lower() in ("auto", "none", "clear", "reset"):
            save_active_target("cpy", None)
            say("Aktivni CircuitPython deska: automaticky vyber (prvni nalezena).", "done")
            return 0
        if select_by_name("cpy", target):
            return 0
        save_active_target("cpy", target)
        say(f"Aktivni CircuitPython deska nastavena na: {target}", "done")
        return 0

    say("Vyber aktivni desky pro CircuitPython:", "info")
    line()
    if not drives:
        say("Zadny disk CIRCUITPY neni pripojen.", "warn")
        curr = load_active_target("cpy")
        if curr:
            say(f"Aktualne ulozena volba: {curr}")
            say("Pro zruseni napis: .\\cpy select auto")
        return 1

    curr = load_active_target("cpy")
    for i, d in enumerate(drives, 1):
        is_active = (str(d).rstrip("\\/").lower() == str(curr).rstrip("\\/").lower()) if curr else (i == 1)
        tag = " (aktivni)" if is_active else ""
        boot = read_boot_out(d)
        name = boot["line"].split(";")[-1].strip() if ";" in boot["line"] else boot["board_id"]
        say(f"  [{i}] {str(d):<6} {with_board_name(name, boot['uid'])}{tag}")
    say("  [a] Automaticky vyber (vychozi deska)")

    if not stdin_is_console():
        return 0
    try:
        ans = input(f"\nZvol desku [1-{len(drives)} nebo a]: ").strip().lower()
    except EOFError:
        return 0
    if not ans:
        return 0
    if ans in ("a", "auto", "0"):
        save_active_target("cpy", None)
        say("Nastaven automaticky vyber.", "done")
        return 0
    try:
        idx = int(ans) - 1
        if 0 <= idx < len(drives):
            chosen = drives[idx]
            save_active_target("cpy", str(chosen))
            say(f"Vybran disk: {chosen}", "done")
        else:
            say("Neplatna volba.", "error")
    except ValueError:
        say("Neplatna volba.", "error")
    return 0


# --- Simulace a testy na PC (cpy/mpy sim, cpy/mpy test) -----
# Bez desky: misto modulu desky (board, digitalio, picoed, machine, time, ...)
# se nactou falesne verze z pc/_fake. Stejny model hardwaru slouzi dvema
# rezimum (pc/_fake/_rezim.py):
#   test - cas sam neplyne (time.sleep ho jen posune), nic se nevypisuje,
#          test na konci kontroluje ulozeny stav (napr. led.state_history)
#   sim  - cas bezi skutecne a pc/simulace/konzole.py vypisuje zmeny
#          (LED, displej, bzucak) a cte klavesy (tlacitka A/B)
# CircuitPython a MicroPython maji kazdy svou sadu modulu (napr. time ma
# v MicroPythonu sleep_ms a ticks_ms, v CircuitPythonu ne). Nacte se vzdy
# jen jedna sada, a proto jsou i testy ve dvou slozkach: pc/tests
# (testy code.py) a pc/tests_mpy (testy main.py).
PC_DIR = PROJECT / "pc"
FAKE_MODULES = {
    # Poradi je dulezite: falesny time potrebuje adafruit_ticks,
    # picoed potrebuje board, digitalio a busio.
    "cpy": ["adafruit_ticks", "time", "board", "digitalio", "analogio",
            "busio", "pwmio", "neopixel", "picoed"],
    # utime = time MicroPythonu (sleep_ms, ticks_ms, ...). Moduly desky (machine
    # na Picu; microbit, music, neopixel, radio na micro:bitu) vybira pc/_fake/_desky.py.
    "mpy": ["adafruit_ticks", "utime", "micropython"],
}
# MicroPython zna nektere moduly i pod jmenem s "u" (utime, ujson, ...)
MPY_ALIASES = {"time": "utime", "uasyncio": "asyncio", "ujson": "json", "ure": "re",
               "ustruct": "struct", "ucollections": "collections", "uerrno": "errno",
               "uio": "io", "ubinascii": "binascii", "uhashlib": "hashlib",
               "urandom": "random", "uselect": "select", "uos": "os", "usys": "sys"}
PC_PLATFORMS = {"cpy": ("CircuitPython", CP_ENTRY, "tests"), "mpy": ("MicroPython", MP_ENTRY, "tests_mpy")}
PC_BOARDS = {"picoed": "ELECFREAKS Pico:ed v2", "pico": "Raspberry Pi Pico", "microbit": "BBC micro:bit v2"}
PC_BOARD_PROFILE = {"picoed": "pico", "pico": "pico", "microbit": "microbit"}     # sekce upload.toml


def pc_hardware(rezim, platforma="cpy", deska="picoed"):
    """Pripravi falesny hardware z pc/_fake a vrati modul _rezim."""
    import importlib
    # Driv nez falesny time: tyto moduly si berou skutecny time
    import asyncio, threading, unittest     # noqa: E401,F401
    if not (PC_DIR / "_fake").is_dir():
        raise CpyError(f"Chybi slozka {PC_DIR / '_fake'} s falesnym hardwarem.")
    # Hledani modulu: program studenta a jeho moduly (koren projektu),
    # knihovny (jako /lib na desce: slozky z LIB_DIRS, ktere podle upload.toml
    # jdou na tuto desku - napr. lib/ a lib_mpy/), pc/ (_fake, tests, simulace).
    # U MicroPythonu knihovny prida _desky.py podle simulovane desky.
    libs = [PROJECT / d for d in profile_lib_dirs("cpy")] if platforma == "cpy" else []
    for p in (PC_DIR, *reversed(libs), PROJECT):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    rezim_modul = importlib.import_module("_fake._rezim")
    rezim_modul.nastav(rezim)
    for name in FAKE_MODULES[platforma]:
        sys.modules[name] = importlib.import_module("_fake." + name)
    if platforma == "mpy":
        for alias, name in MPY_ALIASES.items():
            sys.modules[alias] = sys.modules.get(name) or importlib.import_module(name)
        knihovny = {d: [PROJECT / x for x in profile_lib_dirs(prof)] for d, prof in PC_BOARD_PROFILE.items()}
        importlib.import_module("_fake._desky").priprav(PROJECT, knihovny, deska)
    return rezim_modul


def pc_sim_board(opts):
    """Simulovana deska MicroPythonu a proc: volba --picoed / --pico / --microbit,
    jinak podle pripojene (vybrane) desky - micro:bit -> micro:bit, jinak Pico:ed.
    Port se neotevira (jen seznam USB zarizeni)."""
    for deska in PC_BOARDS:
        if opts.has(deska):
            return deska, f"volba --{deska}"
    if mp_guess_profile(opts) == "microbit":
        return "microbit", "podle pripojene desky"
    return "picoed", "vychozi"


def pc_sim(platforma, opts):
    """Simulace programu (code.py / main.py) na PC s falesnym hardwarem."""
    import runpy
    import traceback
    jmeno, entry, _ = PC_PLATFORMS[platforma]
    rel = opts.args[0] if opts.args else entry
    program = PROJECT / rel
    if not program.is_file():
        raise CpyError(f"Soubor {rel} nenalezen.")
    deska, proc = pc_sim_board(opts) if platforma == "mpy" else ("picoed", "")
    rezim = pc_hardware("sim", platforma, deska)
    from simulace import konzole
    klavesy = konzole.spust(rezim)
    say(f"Simulace {rel} na PC ({jmeno}, falesny hardware z pc/_fake, deska se nepouziva).", "info")
    if platforma == "mpy":
        jine = ", ".join("--" + d for d in PC_BOARDS if d != deska)
        say(f"   Simulovana deska: {PC_BOARDS[deska]} ({proc}; jina: {jine})")
    logo = ", l = dotyk loga" if deska == "microbit" and platforma == "mpy" else ""
    say(f"   Klavesy: a / b = tlacitko A / B{logo}, q nebo Ctrl+C = konec." if klavesy
        else "   Konec: Ctrl+C. (Klavesy a/b nefunguji - vstup neni terminal.)")
    line()
    try:
        runpy.run_path(str(program), run_name="__main__")
        say("Program skoncil.", "done")
        return 0
    except KeyboardInterrupt:
        say()
        say("Simulace ukoncena.", "done")
        return 0
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 0
    except Exception:
        say()
        say(col("ERROR", "error") + f": chyba v programu {rel}:")
        # Jen radky z programu studenta, ne z deska.py
        tb = traceback.extract_tb(sys.exc_info()[2])
        tb = [f for f in tb if Path(f.filename).resolve() != Path(__file__).resolve()
              and "runpy" not in Path(f.filename).name]
        print("".join(traceback.format_list(tb)), end="")
        print(traceback.format_exc().strip().splitlines()[-1])
        return 1
    finally:
        konzole.zastav()


def pc_coverage_files(platforma):
    """Soubory .py, jejichz pokryti meri test --coverage: to, co jde podle
    upload.toml na desku (program, moduly v koreni, knihovny) - ne pc/.
    MicroPython: soubory pro Pico i pro micro:bit (testy bezi na obou)."""
    profily = ("cpy",) if platforma == "cpy" else ("pico", "microbit")
    return sorted({rel for p in profily for rel in project_files(p) if rel.lower().endswith(".py")},
                  key=str.lower)


def pc_coverage_start(platforma):
    """Zacne merit pokryti kodu (knihovna coverage). Musi bezet PRED
    pc_hardware: coverage si tak vezme skutecny modul time, ne falesny."""
    try:
        import coverage
    except ImportError:
        raise missing_lib("coverage", " (pokryti kodu testy: test --coverage)") from None
    soubory = pc_coverage_files(platforma)
    if not soubory:
        raise CpyError("Neni co merit: na desku nejde zadny soubor .py (viz .\\cpy files).")
    # data_file=None: vysledek jen v pameti, v projektu nevznikne soubor .coverage
    cov = coverage.Coverage(data_file=None, include=[str(PROJECT / rel) for rel in soubory])
    cov.start()
    cov.deska_soubory = soubory
    return cov


def pc_coverage_report(cov, cas, html):
    """Ukonci mereni a vypise pokryti po souborech (+ HTML do htmlcov/)."""
    cov.stop()
    sys.modules["time"] = cas           # report uz se skutecnym casem
    # Soubory, ktere zadny test ani nenacetl, by coverage vynechal - pridaji
    # se s 0 %, aby bylo videt, ze k nim test chybi (napr. code.py bez testu).
    data = cov.get_data()
    zmerene = {os.path.normcase(f) for f in data.measured_files()}
    nenactene = [str(PROJECT / rel) for rel in cov.deska_soubory
                 if os.path.normcase(str(PROJECT / rel)) not in zmerene]
    if nenactene and zmerene:
        data.touch_files(nenactene)
    line()
    say("Pokryti kodu testy (kolik radku programu a knihoven testy spustily):", "info")
    puvodni = os.getcwd()
    os.chdir(PROJECT)                   # cesty v tabulce od korene projektu
    try:
        try:
            celkem = cov.report(file=sys.stdout, show_missing=True, skip_empty=True)
        except Exception as e:          # coverage.exceptions.NoDataError: testy nic nespustily
            warn(f"pokryti nejde zmerit: {e}")
            return
        say(f"Celkem {celkem:.0f} % (Missing = radky, ktere zadny test nespustil).", "done")
        if html:
            cil = PROJECT / "htmlcov"
            cov.html_report(directory=str(cil), title=f"Pokryti kodu testy - {PROJECT.name}")
            uri = (cil / "index.html").as_uri()
            say(f"Prehled s obarvenym kodem: {uri}", "done")
            if pc_open_browser(uri):
                say("   (otevren v prohlizeci; cervene radky zadny test nespustil)")
            else:
                say("   (otevri v prohlizeci; cervene radky zadny test nespustil)")
    finally:
        os.chdir(puvodni)


def pc_open_browser(uri):
    """Otevre stranku ve vychozim prohlizeci - jen kdyz prikaz spustil clovek
    v terminalu (ne testy, ne presmerovany vystup). Na Linuxu jen v grafickem
    prostredi: bez nej by webbrowser mohl spustit textovy prohlizec v terminalu."""
    if not sys.stdout.isatty():
        return False
    if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return False
    import webbrowser
    try:
        return webbrowser.open(uri)
    except Exception:       # zadny prohlizec, chyba systemu - stranka se otevre rucne
        return False


def pc_test(platforma, opts):
    """Unit testy z pc/tests (cpy) nebo pc/tests_mpy (mpy) na PC s falesnym hardwarem.
    --coverage navic zmeri pokryti kodu testy, --html i s prehledem v htmlcov/."""
    jmeno, entry, slozka = PC_PLATFORMS[platforma]
    tests_dir = PC_DIR / slozka
    if not tests_dir.is_dir():
        raise CpyError(f"Chybi slozka {tests_dir} s testy.")
    pattern = opts.args[0] if opts.args else "test*.py"
    if not pattern.endswith(".py"):
        pattern += "*.py" if not pattern.endswith("*") else ".py"
    html = opts.has("html")
    cov = pc_coverage_start(platforma) if opts.has("coverage") or html else None
    import time as cas                  # skutecny time - pc_hardware ho nahradi falesnym
    rezim = pc_hardware("test", platforma)
    import unittest
    ticks = sys.modules["adafruit_ticks"]
    desky = sys.modules.get("_fake._desky")     # jen MicroPython

    class Vysledek(unittest.TextTestResult):
        def startTest(self, test):
            if desky:
                desky.nastav(desky.vychozi)     # test si mohl vybrat jinou desku (micro:bit)
            rezim.resetuj()             # hardware do vychoziho stavu (machine: piny, casovace)
            ticks.set_ticks_ms(0)       # kazdy test zacina v case 0
            super().startTest(test)

    suite = unittest.TestLoader().discover(str(tests_dir), pattern=pattern, top_level_dir=str(PC_DIR))
    if suite.countTestCases() == 0:
        raise CpyError(f"V {tests_dir} nejsou zadne testy odpovidajici vzoru {pattern}.")
    say(f"Testy {entry} ({jmeno}) z pc/{slozka} (vzor {pattern}) na PC s falesnym hardwarem:", "info")
    line()
    vysledek = unittest.TextTestRunner(verbosity=2, resultclass=Vysledek, stream=sys.stdout).run(suite)
    if cov:
        pc_coverage_report(cov, cas, html)
    line()
    if vysledek.wasSuccessful():
        say(f"Vsechny testy prosly ({vysledek.testsRun}).", "done")
        return 0
    say(col("ERROR", "error") + f": neproslo {len(vysledek.failures) + len(vysledek.errors)} "
        f"z {vysledek.testsRun} testu.")
    return 1


def cp_sim(board, opts):
    return pc_sim("cpy", opts)


def cp_test(board, opts):
    return pc_test("cpy", opts)


def mp_sim(opts):
    return pc_sim("mpy", opts)


def mp_test(opts):
    return pc_test("mpy", opts)


# ============================================================
# ODDIL 8  MicroPython - prikazy mpy
# ============================================================
# MicroPython deska nema USB disk. Vsechno jde pres seriovou linku
# nastrojem mpremote (python -m mpremote), ktery umi:
#   connect PORT   pripojit se k desce
#   cp A :B        kopirovat soubor na desku (':' = deska), cp -r = slozku
#   exec "kod"     spustit kratky kod na desce
#   run soubor.py  poslat soubor do RAM a spustit ho (bez zapisu na desku)
#   repl           interaktivni konzole
#   soft-reset / reset   mekky / tvrdy restart
# Vic prikazu jde spojit znakem '+' do jednoho spojeni (je to rychlejsi).
def mpremote_cmd(port, *args):
    return [TOOL_PY, "-m", "mpremote", "connect", port, *args]


# Kdyz mpremote selze, z jeho vystupu se pozna proc (mp_failure). Nektere
# chyby ma smysl zopakovat - hlavne na micro:bitu mpremote obcas skonci
# chybou "SyntaxError: invalid syntax" v kodu, ktery SAM posila na desku
# (kod dorazi poskozeny, nejspis rizeni toku pri prenosu; namereno asi u 3 %
# prikazu) a tentyz prikaz napodruhe projde. Opakuji se jen nase vlastni
# prikazy (exec nasich kodu, cp, ls, rm). 'run' (program studenta) ne -
# tam muze byt SyntaxError opravdova chyba v programu.
MP_RETRY_CMDS = {"exec", "cp", "fs", "ls", "rm"}
MP_RETRIES = 2
# Nahravani na micro:bit: soubor jde po kouscich 256 B a poskozeny muze dorazit
# kterykoliv z nich - u velkeho souboru je chyba castejsi (2026-11-28: 17 kB soubor
# selhal 2x za sebou, prosel az 3. pokus). Opakuje se jen soubor, ktery selhal
# (nezmenene soubory mpremote preskoci), proto si muzeme dovolit vic pokusu.
MP_RETRIES_FLAT = 5


def mpremote(port, *args, capture=False, timeout=None):
    """Spusti mpremote. capture=True: vystup se vrati misto vypsani; chyba,
    ktera jde zopakovat (viz mp_failure), se pred opakovanim vypise."""
    try:
        if capture:
            for attempt in range(MP_RETRIES + 1):
                r = subprocess.run(mpremote_cmd(port, *args), capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=timeout)
                if r.returncode == 0 or not args or args[0] not in MP_RETRY_CMDS:
                    break
                fail = mp_failure(r.stdout + r.stderr)
                if not fail["retry"] or attempt == MP_RETRIES:
                    break
                warn(f"{fail['text']} - opakuji ({attempt + 1}/{MP_RETRIES})")
            return r
        return subprocess.run(mpremote_cmd(port, *args), timeout=timeout)
    except subprocess.TimeoutExpired:
        raise CpyError("Deska neodpovedela vcas (mpremote).")


def mp_require():
    import importlib.util
    if importlib.util.find_spec("mpremote") is None:
        raise missing_lib("mpremote")


def mp_locate(opts):
    """Najde MicroPython desku. Vraci (port, popis, rady) - port je None,
    kdyz deska neni; rady rikaji proc. Nic nevypisuje."""
    if opts.port:
        return opts.port, "zadana volbou --port / MICROPYTHON_PORT", []
    found = [p for p in list_ports() if is_micropython_port(p)]
    if not found:
        tips = []
        if find_drives(DRIVE_LABEL):
            tips.append("je pripojena deska s CircuitPythonem (disk CIRCUITPY) - na tu pouzij cpy")
        if find_boot_drives():
            tips.append("deska je v rezimu bootloaderu (disk RPI-RP2 / RP2350) - stiskni RESET")
        tips.append("je deska pripojena DATOVYM kabelem a je na ni MicroPython? Over: .\\mpy devices")
        return None, "", tips

    active = load_active_target("mpy")
    active_port = None
    if active:
        matched = [p for p in found if p.device.upper() == str(active).upper()]
        if matched:
            active_port = matched[0]

    p = active_port or found[0]
    desc = f"{known_name(p, MP_DEVICES) or p.description} (USB {vidpid(p)})"
    if active_port:
        desc += " (vybrana prikazem select)"
    elif len(found) > 1:
        desc += f"; pripojeno vic desek: {', '.join(q.device for q in found)} - jinou vyberes: mpy select"
    return p.device, desc, []


def mp_find_port(opts):
    """Najde port MicroPython desky (strucny vypis)."""
    port, desc, tips = mp_locate(opts)
    if not port:
        raise CpyError("MicroPython deska nenalezena.\n" + "\n".join("       - " + t for t in tips))
    say(f"Deska: {desc} na {col(port, 'info')}")
    return port


def mp_responds(port):
    return mpremote(port, "exec", "pass", capture=True, timeout=20).returncode == 0


MP_BUSY_TIPS = ("neni otevreny REPL v jinem okne?",
                "neni spusteny Thonny / Mu / jiny editor?",
                "neni port obsazeny jinym programem (Serial Monitor, graf)?")


def mp_ready_port(opts, st=None):
    """Najde desku a overi, ze odpovida. Kdyz ne, zkusi ji restartovat.
    (Stejny postup jako puvodni Get-ReadyPort v utils.ps1.)
    S parametrem st (Steps) vypisuje vse jako krok 'Deska s MicroPythonem'."""
    mp_require()
    if st is None:
        port = mp_find_port(opts)
        if mp_responds(port):
            return port
        say("Deska neodpovida, zkousim restart...", "info")
        mpremote(port, "reset", capture=True, timeout=20)
        time.sleep(1.5)
        if mp_responds(port):
            return port
        raise CpyError("Zarizeni nereaguje ani po restartu.\n"
                       + "\n".join("       - " + t for t in MP_BUSY_TIPS))

    st.head("Deska s MicroPythonem")
    port, desc, tips = mp_locate(opts)
    if not port:
        st.fail("MicroPython deska nenalezena.", *tips)
    st.info("port:", port)
    st.info("deska:", desc)
    t0 = time.monotonic()
    r = mpremote(port, "exec", "pass", capture=True, timeout=20)
    if r.returncode == 0:
        st.info("odpoved:", f"OK ({time.monotonic() - t0:.1f} s)")
        return port
    err = (r.stderr or "") + (r.stdout or "")
    if "in use" in err or "failed to access" in err:    # port drzi jiny program
        st.fail(f"port {port} je obsazeny jinym programem.", *MP_BUSY_TIPS)
    st.info("odpoved:", "zadna - zkousim restart desky", "warn")
    mpremote(port, "reset", capture=True, timeout=20)
    time.sleep(1.5)
    if mp_responds(port):
        st.info("po restartu:", "OK")
        return port
    st.fail("deska neodpovida ani po restartu.", *MP_BUSY_TIPS)


# BBC micro:bit (i Calliope mini) ma ploche uloziste: zadne slozky, chybi
# os.mkdir i modul json. Pozna se podle USB VID:PID (rozhrani DAPLink).
MP_FLAT_USB = {(0x0D28, 0x0204)}
RPI_VID = 0x2E8A                # Raspberry Pi (Pico, Pico W, Pico:ed)


def mp_profile(port):
    """Ktera pravidla upload.toml plati pro MicroPython desku na portu:
    "microbit", "pico" (RP2040 / RP2350), nebo "mpy" (jina deska).
    Pozna se podle USB VID:PID - port se neotevira."""
    for p in list_ports():
        if port and p.device.upper() == str(port).upper():
            if (p.vid, p.pid) in MP_FLAT_USB:
                return "microbit"
            if p.vid == RPI_VID:
                return "pico"
    return "mpy"


def mp_guess_profile(opts):
    """Profil pravidel bez otevreni portu: podle pripojene (vybrane) desky,
    bez desky "mpy" (jen [all] + [micropython])."""
    with contextlib.suppress(Exception):
        port = mp_locate(opts)[0]
        if port:
            return mp_profile(port)
    return "mpy"


def mp_cp_plan(files, flat):
    """Argumenty pro mpremote (vsechno jednim spojenim, prikazy spojene '+').
    files = cesty NA DESCE (v docasne slozce z mp_stage jsou soubory presne
    tak, jak maji byt na desce, nic jineho tam neni).
    - Soubor se kopiruje pod svym jmenem (cil ':main.py', ne jen ':'):
      micro:bit by ho jinak ulozil pod prazdne jmeno.
    - Slozka (lib): 'cp -r' - mpremote si ji na desce sam vytvori.
    - micro:bit (flat) slozky nema - tam jdou jen soubory z korene."""
    args = []

    def add(*a):
        if args:
            args.append("+")
        args.extend(a)

    dirs = sorted({f.split("/")[0] for f in files if "/" in f}, key=str.lower)
    for d in dirs:
        add("cp", "-r", d, ":")
    for f in files:
        if "/" not in f:
            add("cp", f, ":" + f)
    return args


@contextlib.contextmanager
def mp_stage(files):
    """Pripravi do docasne slozky presne to, co ma byt na desce: soubory
    projektu files (podle upload.toml) pod jejich cestou na desce
    (board_path: lib_mpy/x.py -> lib/x.py), .py bez BOM a pri zapnutem
    zmenseni (mpy minify) zmensene. mpremote pak nahrava jen z ni - nic
    jineho (napr. __pycache__) se na desku nedostane - a porovnava se
    zmensenym obsahem, takze nezmenene soubory porad preskoci. U urovne "max"
    je v ni misto main.py slouceny a zmenseny program a sloucene moduly v ni
    nejsou. Vraci (koren, cesty na desce, pocet zmensenych, puvodni velikost,
    nova velikost, sloucene soubory)."""
    import tempfile
    level = minify_enabled("mpy")
    tmp = Path(tempfile.mkdtemp(prefix="deska_mpy_"))
    n, before, after = 0, 0, 0
    merged_src, merged = None, []
    main = PROJECT / MP_ENTRY
    if level == "max" and MP_ENTRY in files and main.is_file():
        merged_src, merged = mp_merge_program(main, [PROJECT / r for r in files])
    skip = {f.resolve() for f in merged}
    staged = []
    try:
        for rel in files:
            f = PROJECT / rel
            if f.resolve() in skip:
                continue                        # je soucasti slouceneho main.py
            if merged_src is not None and f.resolve() == main.resolve():
                data = minify_source(merged_src.encode("utf-8"), MP_ENTRY, "max")
                n += 1 + len(merged)
                before += f.stat().st_size + sum(m.stat().st_size for m in merged)
                after += len(data)
            else:
                data = board_bytes(f, "mpy")
                if should_minify(f, "mpy"):
                    n += 1
                    before += f.stat().st_size
                    after += len(data)
            dst = board_path(rel)
            (tmp / dst).parent.mkdir(parents=True, exist_ok=True)
            (tmp / dst).write_bytes(data)
            staged.append(dst)
        yield tmp, staged, n, before, after, merged
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def mp_run_cp(port, args, root, on_row, on_retry=None, retries=MP_RETRIES):
    """Spusti mpremote s prikazy cp a vystup posila po radcich do on_row.
    Chybu, kterou ma smysl opakovat (viz mp_failure), zopakuje (nejvys
    retries krat) - nezmenene soubory se napodruhe preskoci. Pred opakovanim
    zavola on_retry(pokus, chyba). Vraci (navratovy kod, posledni radky,
    chyba nebo None)."""
    for attempt in range(retries + 1):
        rows = []
        proc = subprocess.Popen(mpremote_cmd(port, *args), cwd=str(root), stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        for row in proc.stdout:                 # prubezne, at je videt kazdy soubor
            row = row.rstrip()
            if row:
                rows.append(row)
                on_row(row)
        rc = proc.wait()
        if rc == 0:
            return rc, rows[-4:], None
        fail = mp_failure("\n".join(rows))
        if not fail["retry"] or attempt == retries:
            return rc, rows[-4:], fail
        if on_retry:
            on_retry(attempt + 1, fail)
    return rc, rows[-4:], fail


# micro:bit v2: uloziste ma 160 bloku po 128 B, z kazdeho bloku je 126 B dat
# (= 20 160 B dat). Soubor zabere ceil((velikost + delka jmena + 3) / 126) bloku.
# Namereno zapisem do plna (MicroPython 2.0.0 i 2.1.1, 2026-11-27 a 2026-12-01):
# prazdna deska pojme 20 155 B (soubor '_f' = 20 160 - 2 - 3), soubor 'a.py'
# o 119 B zabere 1 blok, o 120 B 2 bloky, 245 / 246 B 2 / 3 bloky, 371 / 372 B
# 3 / 4 bloky; main.py o 3 174 B zabere 26 bloku (3 276 B). Vse v datovych
# bajtech (126 na blok), stejne jako kapacita. micro:bit v1 zatim nezmereny.
MICROBIT_FS_BLOCK = 128
MICROBIT_FS_DATA = 126
MICROBIT_FS_FILE_OVERHEAD = 3           # + delka jmena (v prvnim bloku souboru)
MICROBIT_V2_FS_SIZE = 160 * MICROBIT_FS_DATA


def microbit_blocks(name, size):
    """Kolik bloku zabere soubor na micro:bitu."""
    return -(-(size + len(name) + MICROBIT_FS_FILE_OVERHEAD) // MICROBIT_FS_DATA)


def microbit_used(files):
    """Odhad obsazeneho mista na micro:bitu: [(jmeno, velikost)] -> bajty dat (126 na blok)."""
    return sum(microbit_blocks(name, size) * MICROBIT_FS_DATA for name, size in files)


def microbit_space_text(files, machine=""):
    used = microbit_used(files)
    if "nRF52" in machine or not machine:      # v2 (nRF52833); bez udaje predpokladame v2
        free = max(0, MICROBIT_V2_FS_SIZE - used)
        return (f"obsazeno asi {fmt_size(used)} z asi {fmt_size(MICROBIT_V2_FS_SIZE)} "
                f"(volno asi {fmt_size(free)}, {used * 100 // MICROBIT_V2_FS_SIZE} %)")
    return f"obsazeno asi {fmt_size(used)} (kapacita micro:bitu v1 zatim nezmerena)"


MP_NOSPACE_TIPS = ("co na desce je a kolik mista zabira: .\\mpy list (micro:bit ma jen asi 20 kB)",
                   "zapni zmenseni souboru: .\\mpy minify simple (bez komentaru a dokumentace), nebo full (jeste mensi)",
                   "smaz z desky, co nepotrebujes: .\\mpy wipe, a nahraj znovu")

# Proc mpremote selhal - podle textu v jeho vystupu. Poradi je dulezite
# (napr. MemoryError i "No space" prijdou i s Tracebackem). Polozky:
# (hledane texty, druh, popis pro studenta, ma smysl opakovat, rady).
MP_FAILURES = [
    (("No space left", "ENOSPC", "Errno 28"), "misto",
     "na desce doslo misto v ulozisti", False, MP_NOSPACE_TIPS),
    (("MemoryError",), "ram",
     "na desce dosla pamet RAM (MemoryError)", False,
     ("program na desce mohl pamet zabrat: .\\mpy reset --hard a nahraj znovu",
      "u velkeho souboru pomuze zmenseni: .\\mpy minify simple")),
    (("failed to access", "in use", "Access is denied", "PermissionError", "could not open port",
      "Resource busy", "Errno 13", "Errno 16"), "port",
     "port je obsazeny jinym programem", False, MP_BUSY_TIPS),
    (("could not enter raw repl",), "repl",
     "deska neprijala prikaz (bezici program ji blokuje?)", True,
     ("zkus .\\mpy reset --hard nebo tlacitko RESET na desce",)),
    (("SyntaxError",), "prenos",
     "chyba prenosu: kod, ktery mpremote poslal na desku, dorazil poskozeny (SyntaxError)", True,
     ("opakuje se to? zkus jiny USB kabel nebo port",)),
    (("TransportError", "SerialException", "disconnected", "timed out", "timeout",
      "ClearCommError", "device reports readiness", "Errno 5"), "spojeni",
     "spojeni s deskou se prerusilo", True,
     ("je USB kabel dobre zapojeny? Neodpojila se deska?",)),
]


def mp_failure(text):
    """Rozpozna z vystupu mpremote, proc prikaz selhal. Vraci slovnik
    {kind, text, retry, tips, detail} - detail je posledni radek vystupu."""
    rows = [r.strip() for r in (text or "").splitlines() if r.strip()]
    detail = rows[-1] if rows else ""
    for needles, kind, desc, retry, tips in MP_FAILURES:
        if any(n.lower() in (text or "").lower() for n in needles):
            return {"kind": kind, "text": desc, "retry": retry, "tips": tips, "detail": detail}
    return {"kind": "jine", "text": "mpremote skoncil chybou", "retry": False,
            "tips": MP_BUSY_TIPS, "detail": detail}


def mp_layout_tips(profile):
    return ("co a proc se nahrava: .\\mpy files" +(" microbit" if profile == "microbit" else ""),
            f"pravidla jsou v {rules_rel()}")


def mp_copy(port, files):
    """Nahraje soubory projektu (cesty od korene) jednim spojenim mpremote
    (prikazy spojene '+'). Pouziva mpy setup."""
    profile = mp_profile(port)
    flat = profile == "microbit"
    say(f"Pravidla: {rules_rel()} - {rule_sections_text(profile)}", "info")
    files, unused = mp_max_files(files)
    if unused:
        warn("Nenahraje se " + ", ".join(unused) + f" - {MP_ENTRY} je nepouziva (mpy minify max).")
    for rel in files:
        if has_bom(PROJECT / rel):
            warn(f"{rel} je ulozeny jako 'UTF-8 with BOM' - na desku pujde bez BOM ({BOM_HELP}).")
    problems = board_layout(files, profile)[1]
    if problems:
        raise CpyError("Soubory nejde nahrat:" + "".join("\n       - " + p for p in problems + list(mp_layout_tips(profile))))
    with mp_stage(files) as (root, staged, n_min, before, after, merged):
        if merged:
            say(f"Slouceno do {MP_ENTRY}: " + ", ".join(m.name for m in merged) + " (mpy minify max)", "info")
        if n_min:
            say(f"Zmenseno {n_min} souboru: {fmt_size(before)} -> {fmt_size(after)} "
                f"(mpy minify {minify_enabled('mpy')})", "info")
        if not staged:
            raise CpyError("Neni co nahrat - pravidla vse vylucuji.\n       - " + mp_layout_tips(profile)[0])
        say(f"Nahravam {len(staged)} souboru" + (" (micro:bit: vse do korene desky)" if flat else ""), "info")
        args = mp_cp_plan(staged, flat)
        line()
        retries = MP_RETRIES_FLAT if flat else MP_RETRIES
        rc, last, fail = mp_run_cp(port, args, root, print,
                                   lambda n, f: warn(f"Pokus {n} selhal: {f['text']} - opakuji ({n}/{retries})"),
                                   retries)
    if rc != 0:
        raise CpyError(f"Nahravani selhalo: {fail['text']}." + "".join("\n       - " + t for t in fail["tips"]))


def mp_upload_files(opts, title, only=None):
    """Spolecny postup pro 'mpy upload' a 'mpy main' s podrobnym vypisem.
    only = jen tyto soubory (mpy main), jinak cely projekt podle upload.toml.
    Deska se hleda jako prvni - podle ni se vyberou pravidla (micro:bit, Pico)."""
    st = Steps(title)

    # 1) Deska (podle ni se vyberou pravidla)
    port = mp_ready_port(opts, st)
    profile = mp_profile(port)
    flat = profile == "microbit"

    # 2) Co se nahrava
    st.head("Co se nahrava")
    if only:
        files = [r for r in only if (PROJECT / r).is_file()]
        st.info("seznam:", "jen " + ", ".join(only))
        if not files:
            st.fail(f"{only[0]} v projektu neexistuje.")
    else:
        files, skipped = project_walk(profile)
        st.info("pravidla:", f"{rules_rel()} - {rule_sections_text(profile)}")
        if skipped:
            st.info("vynechano:", f"{len(skipped)} polozek (co a proc: .\\mpy files"
                    + (" microbit" if flat else "") + ")")
        if (PROJECT / MP_ENTRY).is_file() and MP_ENTRY not in files:
            st.info("pozor:", f"{MP_ENTRY} pravidla vylucuji - nenahraje se", "warn")
    if not only:
        files, unused = mp_max_files(files)
        if unused:
            st.info("nenahraje se:", ", ".join(unused) + f" - {MP_ENTRY} je nepouziva (uroven max)", "warn")
            st.info("", "jiny program pres .\\mpy runmain je potrebuje na desce - pak pouzij .\\mpy minify full")
    paths = [PROJECT / r for r in files]
    git_conflict_step(st, paths)
    minify_report(st, "mpy", paths)
    groups = {}
    for rel in files:
        if "/" in rel:
            groups.setdefault(rel.split("/")[0], []).append(PROJECT / rel)
    for d, fs in sorted(groups.items()):
        target = board_path(d + "/x").rsplit("/", 1)[0]
        st.info("slozka:", f"{d}/ ({len(fs)} souboru, {fmt_size(sum(f.stat().st_size for f in fs))})"
                + (f" -> na desce {target}/" if target != d else ""))
    for rel in files:
        if "/" not in rel:
            st.info("soubor:", f"{rel} ({(PROJECT / rel).stat().st_size} B)")
    for f in paths:
        if has_bom(f):
            st.info("pozor:", f"{f.relative_to(PROJECT).as_posix()} ma BOM - na desku pujde bez nej", "warn")
    if not files:
        st.fail("neni co nahrat - pravidla vse vylucuji.", *mp_layout_tips(profile))
    problems = board_layout(files, profile)[1]
    if problems:
        st.fail("tyto soubory nejde na desku nahrat.", *problems, *mp_layout_tips(profile))

    # 3) Nahravani pres mpremote (vsechno jednim spojenim, prikazy spojene '+')
    st.head("Nahravani (mpremote)")
    if flat:
        st.info("micro:bit:", "nema slozky - soubory jdou primo do korene desky")
    t0 = time.monotonic()
    counts = {"up": 0}

    def on_row(row):
        if row.startswith("Up to date:"):
            counts["up"] += 1
            st.info("beze zmeny:", row[len("Up to date:"):].strip().lstrip("./"))
        elif row.startswith("cp "):
            st.info("mpremote:", row)
        else:
            say("   | " + row)

    retries = MP_RETRIES_FLAT if flat else MP_RETRIES

    def on_retry(n, fail):
        counts["up"] = 0                        # pocita se jen posledni pokus
        st.info("chyba:", f"pokus {n}: {fail['text']}", "warn")
        if fail["detail"]:
            st.info("", fail["detail"], "warn")
        st.info("opakuji:", f"pokus {n + 1} z {retries + 1} (nezmenene soubory se preskoci)", "warn")

    with mp_stage(files) as (root, staged, n_min, before, after, merged):
        if merged:
            st.info("slouceni:", f"do {MP_ENTRY}: " + ", ".join(m.name for m in merged)
                    + " - na desku jde jen sloucene main.py (chyby ukazi zmenena jmena a radky)", "warn")
        elif minify_enabled("mpy") == "max" and MP_ENTRY in files:
            st.info("slouceni:", f"{MP_ENTRY} neimportuje zadny mistni modul (from modul import ...) - "
                    "neni co sloucit; ostatni .py jdou zvlast, zmensene jako full", "warn")
        if n_min:
            st.info("zmenseno:", f"{n_min} souboru {fmt_size(before)} -> {fmt_size(after)} "
                    f"(usetreno {fmt_size(before - after)})")
        if flat:
            used = microbit_used([(f, (root / f).stat().st_size) for f in staged])
            st.info("misto:", f"projekt zabere asi {fmt_size(used)} z asi {fmt_size(MICROBIT_V2_FS_SIZE)} "
                    "(micro:bit v2)")
            if used > MICROBIT_V2_FS_SIZE:
                st.fail("projekt se na micro:bit nevejde.", *MP_NOSPACE_TIPS)
        args = mp_cp_plan(staged, flat)
        st.info("prikaz:", "mpremote connect " + port + " " + " ".join(args))
        rc, last, fail = mp_run_cp(port, args, root, on_row, on_retry, retries)
    if rc != 0:
        st.fail(f"{fail['text']} (mpremote, kod {rc}).", *last, *fail["tips"])
    copied = max(0, len(staged) - counts["up"])
    st.info("vysledek:", f"OK za {time.monotonic() - t0:.1f} s - nahrano {copied}, beze zmeny {counts['up']}")
    st.done("Hotovo. MicroPython program po nahrani SAM NESPUSTI - spust ho tlacitkem "
            "'Spustit main.py' nebo .\\mpy reset.")


def mp_upload(opts):
    """mpy upload: nahraje projekt podle .vscode/upload.toml."""
    mp_upload_files(opts, "Nahrani projektu na desku s MicroPythonem")


def mp_main(opts):
    """mpy main: nahraje jen main.py."""
    mp_upload_files(opts, f"Nahrani {MP_ENTRY} na desku s MicroPythonem", only=[MP_ENTRY])


def mp_runmain(opts):
    """mpy runmain [soubor]: spusti main.py (nebo jiny soubor) z RAM bez zapisu."""
    rel = opts.args[0] if opts.args else MP_ENTRY
    src = Path(rel) if Path(rel).is_absolute() else (Path.cwd() / rel)
    if not src.is_file():
        src = PROJECT / rel
    if not src.is_file():
        raise CpyError(f"Soubor '{rel}' nenalezen.")
    port = mp_ready_port(opts)
    if minify_enabled("mpy") == "max" and src.name != MP_ENTRY:
        unused = {Path(board_path(r)).stem: r for r in mp_max_unused(project_files(mp_profile(port)))}
        need = sorted(unused[n] for n in (py_imports(src) or set()) & set(unused))
        if need:
            warn(f"{src.name} importuje " + ", ".join(need) + f" - pri urovni max se na desku nenahravaji "
                 f"(nepouziva je {MP_ENTRY}), program asi skonci chybou ImportError. "
                 "Pro tento zpusob prace: .\\mpy minify full a .\\mpy upload")
    say(f"Spoustim {src.name} z RAM (bez zapisu na desku). Preruseni: Ctrl+C", "info")
    line()
    run_file = src
    if has_bom(src):                            # mpremote by poslal i BOM -> NameError
        import tempfile
        tmp = tempfile.NamedTemporaryFile("wb", suffix=".py", delete=False)
        tmp.write(board_bytes(src, "mpy"))
        tmp.close()
        run_file = Path(tmp.name)
    try:
        with ctrl_c_to_child():
            r = subprocess.run(mpremote_cmd(port, "run", str(run_file)))
    finally:
        if run_file != src:
            run_file.unlink()
    line()
    if r.returncode != 0:
        raise CpyError(f"{src.name} skoncil chybou.")
    say(f"{src.name} dokoncen.", "done")


def mp_leave_raw_repl(port):
    """Vrati desku z raw REPL do bezne konzole (Ctrl+B).
    mpremote po kazdem prikazu raw REPL opousti, ale micro:bit (DAPLink)
    tento posledni znak casto nedostane - port se zavre driv, nez ho prevodnik
    preda (namereno asi 4 ze 6 pokusu). Konzole by pak ukazala 'OK>' misto
    '>>>' a nereagovala by. V bezne konzoli Ctrl+B jen vypise uvodni text."""
    with contextlib.suppress(Exception):
        import serial
        with serial.Serial(port, 115200, timeout=0.3) as ser:
            ser.write(b"\x02")
            time.sleep(0.3)                     # cas, aby znak dorazil
            ser.read(ser.in_waiting or 1)


def mp_repl(opts):
    """mpy repl: interaktivni konzole (konec Ctrl+])."""
    st = Steps("Konzole (REPL) desky s MicroPythonem")
    port = mp_ready_port(opts, st)
    st.head("Konzole (mpremote repl)")
    st.info("konec:", "Ctrl+]")
    st.info("Ctrl+C:", "preruseni prikazu / programu")
    st.info("Ctrl+D:", "restart - spusti main.py")
    line()
    mp_leave_raw_repl(port)
    with ctrl_c_to_child(), ctrl_c_as_key():
        r = subprocess.run(mpremote_cmd(port, "repl"))
    if r.returncode != 0:
        st.fail(f"REPL skoncil chybou (kod {r.returncode}).", *MP_BUSY_TIPS)
    st.done("REPL ukoncen.")


# Kod, ktery se spusti NA DESCE: projde soubory a vypise je jako JSON.
# (mode & 0x4000 znamena "slozka", st[6] je velikost souboru)
# Vystup je zapis Pythonu (repr), ne JSON: micro:bit modul json nema.
# micro:bit nema slozky (chybi os.mkdir) a os.listdir() u nej nebere cestu.
MP_WALK_CODE = """
import os
def walk(p):
    res = []
    try:
        items = os.listdir(p)
    except:
        return res
    dirs, files = [], []
    for n in items:
        full = p + '/' + n if p != '/' else '/' + n
        try:
            st = os.stat(full)
        except:
            continue
        if st[0] & 0x4000:
            dirs.append(n)
        else:
            files.append((n, st[6]))
    res.append((p, dirs, files))
    for d in dirs:
        res.extend(walk(p + '/' + d if p != '/' else '/' + d))
    return res
if hasattr(os, 'mkdir'):
    tree = walk('/')
else:
    tree = [('/', [], [(n, os.stat(n)[6]) for n in os.listdir()])]
    print('@@FLAT', os.uname().machine)
print('@@TREE', repr(tree))
"""


def mp_tree(port):
    """Nacte z desky seznam souboru a postavi z nej strom pro print_tree.
    U micro:bitu (ploche uloziste) ma koren navic "flat" a "machine"."""
    import ast
    r = mpremote(port, "exec", MP_WALK_CODE, capture=True, timeout=30)
    out = r.stdout or ""
    start = out.find("@@TREE")
    try:
        if r.returncode != 0 or start < 0:
            raise ValueError
        data = ast.literal_eval(out[start + len("@@TREE"):].strip())
    except (ValueError, SyntaxError):
        fail = mp_failure((r.stderr or "") + out)
        raise CpyError(f"Vypis souboru z desky se nepodaril: {fail['text']}.\n"
                       + ((r.stderr or "") + out).strip()) from None
    # soubor s prazdnym jmenem vznika na micro:bitu po 'cp soubor :' starsich verzi
    nodes = {path: {"files": sorted((f[0] or "(soubor bez jmena)", f[1]) for f in files), "dirs": [], "error": None}
             for path, _dirs, files in data}
    for path, dirs, _files in data:
        for d in sorted(dirs):
            child = (path.rstrip("/") + "/" + d) if path != "/" else "/" + d
            if child in nodes:
                nodes[path]["dirs"].append((d, nodes[child]))
    root = nodes.get("/", {"files": [], "dirs": [], "error": None})
    m = re.search(r"@@FLAT (.*)", out)
    if m:
        root["flat"], root["machine"] = True, m.group(1).strip()
        # jmena, jak jsou opravdu na desce (vcetne prazdneho) - pro odhad mista
        root["raw_files"] = [tuple(f) for _p, _d, files in data for f in files]
    return root


def say_microbit_space(tree, prefix=""):
    """U micro:bitu vypise zaplneni uloziste (odhad podle bloku po 128 B)."""
    if tree.get("flat"):
        say(f"{prefix}Uloziste micro:bitu: {microbit_space_text(tree['raw_files'], tree.get('machine', ''))}")


def mp_list(opts):
    """mpy list: stromovy vypis souboru na desce s velikostmi."""
    port = mp_ready_port(opts)
    say("Obsah zarizeni:", "info")
    line()
    tree = mp_tree(port)
    stats = print_tree(tree)
    line()
    say(f"Souboru: {stats['files']}, velikost {fmt_size(stats['bytes'])}")
    say_microbit_space(tree)


# Kod pro desku: rekurzivne smaze vsechny soubory a slozky.
MP_WIPE_CODE = """
import os
FLAT = not hasattr(os, 'mkdir')     # micro:bit: bez slozek, listdir() bez cesty
def wipe(path=''):
    for name in (os.listdir() if FLAT else os.listdir(path if path else '/')):
        full = name if path == '' else path + '/' + name
        try:
            if not FLAT and os.stat(full)[0] & 0x4000:
                wipe(full)
                os.rmdir(full)
            else:
                os.remove(full)
            print('Smazano:', full)
        except Exception as e:
            print('ERR:', full, e)
wipe()
"""


def mp_do_wipe(port, st=None):
    """Smaze vsechno na desce (kod MP_WIPE_CODE bezi primo na desce).
    S parametrem st (Steps) vypisuje smazane polozky jako udaje kroku."""
    r = mpremote(port, "exec", MP_WIPE_CODE, capture=True, timeout=60)
    out = (r.stdout or "").strip()
    errors = 0
    for row in out.splitlines():
        row = row.strip()
        if row.startswith("ERR:"):
            errors += 1
            if st:
                st.info("NELZE:", row[4:].strip(), "error")
            else:
                say(col("ERROR", "error") + ": " + row[4:].strip())
        elif row.startswith("Smazano:"):
            name = row[8:].strip() or "(soubor bez jmena)"
            if st:
                st.info("smazano:", name)
            else:
                say("Smazano: " + col(name, "file"))
    if r.returncode != 0:
        detail = (r.stderr or "").strip()
        if st:
            st.fail("mazani na desce selhalo.", *(detail.splitlines()[-2:] if detail else []), *MP_BUSY_TIPS)
        raise CpyError("Mazani selhalo.\n" + detail)
    if errors and not st:
        raise CpyError(f"Nepodarilo se smazat polozek: {errors}")
    return errors


def mp_count_files(node):
    """Pocet souboru a celkova velikost ve stromu z mp_tree()."""
    files = sum(1 for _ in node["files"]) + sum(mp_count_files(d)[0] for _, d in node["dirs"])
    size = sum(s for _, s in node["files"]) + sum(mp_count_files(d)[1] for _, d in node["dirs"])
    return files, size


def mp_wipe(opts):
    """mpy wipe: smaze vsechny soubory na desce (s potvrzenim)."""
    st = Steps("Smazani desky s MicroPythonem")
    port = mp_ready_port(opts, st)

    # 2) Obsah desky
    st.head("Obsah desky")
    try:
        tree = mp_tree(port)
    except CpyError as e:
        st.fail("obsah desky se nepodarilo nacist.", str(e).splitlines()[0], *MP_BUSY_TIPS)
    files, size = mp_count_files(tree)
    names = [n for n, _ in tree["files"]] + [n + "/" for n, _ in tree["dirs"]]
    st.info("souboru:", f"{files} ({fmt_size(size)})")
    if names:
        st.info("v koreni:", ", ".join(names[:10]) + (", ..." if len(names) > 10 else ""))
    if not names:
        st.done("Konec: deska je uz prazdna, neni co mazat.")
        return

    # 3) Potvrzeni
    step_confirm(st, "Smazat VSECHNY soubory na desce? Operace je NEVRATNA.", opts)

    # 4) Mazani
    st.head("Mazani")
    errors = mp_do_wipe(port, st)

    # 5) Kontrola
    st.head("Kontrola")
    left, _ = mp_count_files(mp_tree(port))
    if left or errors:
        st.fail(f"na desce zustalo {left} souboru (chyb pri mazani: {errors}).",
                "neni nektery soubor prave pouzivany? Zkus .\\mpy reset a smazat znovu")
    st.info("vysledek:", "deska je prazdna")
    st.done("Hotovo: deska vymazana. Novy program nahrajes tlacitkem Nahrat projekt (.\\mpy upload).")


def mp_setup(opts):
    """mpy setup: wipe + upload + list."""
    port = mp_ready_port(opts)
    if not confirm("Smazat desku a nahrat projekt?", opts):
        raise CpyError("Zruseno.")
    say("")
    say("KROK 1/3: mazani desky", "info")
    line()
    mp_do_wipe(port)
    say("")
    say("KROK 2/3: nahravani projektu", "info")
    line()
    mp_copy(port, project_files(mp_profile(port)))
    say("")
    say("KROK 3/3: obsah desky", "info")
    line()
    tree = mp_tree(port)
    print_tree(tree)
    say_microbit_space(tree)
    line("=")
    say("Deska je pripravena. Spustit program: mpy reset", "done")


MP_INFO_CODE = """
import os, gc
u = os.uname()
print("firmware:", u.version)
print("deska   :", u.machine)
try:
    s = os.statvfs("/")
    print("disk    :", s[0] * s[2], "B, volno", s[0] * s[3], "B")
except Exception:
    pass
gc.collect()
print("ram     :", gc.mem_free(), "B volno")
"""


def mp_check(opts):
    """mpy check: diagnostika - port, odpoved REPL, informace, soubory."""
    say("1) Port a odpoved desky", "info")
    port = mp_ready_port(opts)
    say("   REPL OK", "done")
    line()
    say("2) Informace o desce", "info")
    r = mpremote(port, "exec", MP_INFO_CODE, capture=True, timeout=20)
    for row in (r.stdout or "").splitlines():
        if row.strip():
            say("   " + row.rstrip())
    if r.returncode != 0:
        warn("Informace se nepodarilo nacist: " + (r.stderr or "").strip())
    line()
    say("3) Obsah zarizeni", "info")
    tree = mp_tree(port)
    print_tree(tree)
    say_microbit_space(tree, "   ")
    lv = minify_enabled('mpy')
    say(f"   zmenseni souboru: {('ZAPNUTE - ' + MINIFY_NAMES[lv]) if lv else 'vypnute'} (prikaz mpy minify)")
    line()
    say("Diagnostika dokoncena.", "done")


def mp_reset(opts):
    """mpy reset: mekky restart, po kterem deska spusti main.py.
    --hard = restart cele desky (machine.reset), jako stisk tlacitka RESET.

    Pozor na past: 'mpremote soft-reset' restartuje desku z raw REPL a
    MicroPython v tom rezimu main.py NESPUSTI. Proto se mekky restart
    posila z normalniho REPL (Ctrl+C, Ctrl+B, Ctrl+D) - stejne jako u cpy."""
    hard = opts.has("hard")
    st = Steps("Spusteni main.py na desce s MicroPythonem" + (" (restart cele desky)" if hard else ""))
    port = mp_ready_port(opts, st)

    if hard:
        st.head("Restart cele desky (machine.reset)")
        r = mpremote(port, "reset", capture=True, timeout=20)
        if r.returncode != 0:
            st.fail("restart selhal.", *((r.stderr or "").strip().splitlines()[-2:]), *MP_BUSY_TIPS)
        st.info("vysledek:", "deska se restartuje jako po stisku tlacitka RESET")
        st.done("Hotovo: main.py se spousti. Vystup programu uvidis v Konzoli (REPL): .\\mpy repl")
        return

    st.head("Restart programu")
    with open_repl_step(st, port) as repl:
        interrupt_step(st, repl)
        try:
            has_main = repl.run_snippet("import os\ntry:\n    n = os.listdir('/')\nexcept TypeError:\n"
                                        "    n = os.listdir()\nprint('main.py' in n)").strip()
        except CpyError:
            has_main = "?"
        if has_main == "False":
            st.fail(f"na desce neni {MP_ENTRY} - neni co spustit.",
                    "nahraj ho tlacitkem Nahrat projekt (.\\mpy upload)")
        st.info(f"{MP_ENTRY}:", "na desce je" if has_main == "True" else "nepodarilo se overit")
        if not repl.soft_reload():
            st.fail("deska na Ctrl+D neodpovedela.", "zkus .\\mpy reset --hard nebo tlacitko RESET na desce")
        st.info("Ctrl+D:", f"mekky restart - MicroPython spousti {MP_ENTRY}")
        failed = step_program_output(st, repl)
    if failed:
        st.done("Program skoncil chybou - viz vystup vyse (radek a typ chyby).", "warn")
    else:
        st.done("Hotovo: main.py bezi. Dalsi vystup uvidis v Konzoli (REPL): .\\mpy repl")


def mp_plot(opts):
    """mpy plot: zivy graf hodnot ze seriove linky."""
    x_col, y_cols, y2_cols, split = plot_options(opts)     # chybna volba driv, nez se hleda deska
    file = plot_file_option(opts)
    if file is not None:                        # ulozene mereni - deska neni potreba
        run_plotter(None, f"Graf - {file.name}", opts.number("seconds"), x_col, y_cols, y2_cols, split,
                    file=file, tool="mpy")
        return
    save = plot_save_path(opts)
    mp_require()
    run_plotter(mp_find_port(opts), "Graf - MicroPython", opts.number("seconds"), x_col, y_cols, y2_cols, split,
                save=save, tool="mpy")


def mp_excel(opts):
    """mpy excel [soubor]: ulozene mereni pro cesky Excel (deska neni potreba)."""
    plot_excel(opts)


def mp_monitor(opts):
    """mpy monitor [--restart]: jen cte a vypisuje vystup desky (nic neposila).
    Stejne jako cpy monitor - cte port pres pyserial (mpremote takovy rezim nema)."""
    save = monitor_save_path(opts)                 # chybna volba driv, nez se hleda deska
    monitor_port(mp_find_port(opts), opts.has("restart"), save, tool="mpy")


def mp_select(opts):
    """mpy select [port|jmeno|auto]: vybere aktivni desku pro MicroPython."""
    target = " ".join(opts.args) if opts.args else None
    found = [p for p in list_ports() if is_micropython_port(p)]

    if target:
        if target.lower() in ("auto", "none", "clear", "reset"):
            save_active_target("mpy", None)
            say("Aktivni MicroPython deska: automaticky vyber (prvni nalezena).", "done")
            return 0
        if select_by_name("mpy", target):
            return 0
        matched = [p for p in found if p.device.upper() == target.upper()]
        save_active_target("mpy", target.upper())
        if matched:
            p = matched[0]
            say(f"Aktivni MicroPython deska nastavena: {p.device} ({known_name(p, MP_DEVICES) or p.description})", "done")
        else:
            say(f"Aktivni MicroPython deska nastavena na {target.upper()} (aktualne neni pripojena).", "warn")
        return 0

    say("Vyber aktivni desky pro MicroPython:", "info")
    line()
    if not found:
        say("Zadna MicroPython deska neni pripojena.", "warn")
        curr = load_active_target("mpy")
        if curr:
            say(f"Aktualne ulozena volba: {curr}")
            say("Pro zruseni napis: .\\mpy select auto")
        return 1

    curr = load_active_target("mpy")
    for i, p in enumerate(found, 1):
        is_active = (p.device.upper() == str(curr).upper()) if curr else (i == 1)
        tag = " (aktivni)" if is_active else ""
        name = with_board_name(known_name(p, MP_DEVICES) or p.description, p.serial_number or "")
        say(f"  [{i}] {p.device:<7} {name}{tag}")
    say("  [a] Automaticky vyber (vychozi deska)")

    if not stdin_is_console():
        return 0

    try:
        ans = input(f"\nZvol desku [1-{len(found)} nebo a]: ").strip().lower()
    except EOFError:
        return 0
    if not ans:
        return 0
    if ans in ("a", "auto", "0"):
        save_active_target("mpy", None)
        say("Nastaven automaticky vyber.", "done")
        return 0
    try:
        idx = int(ans) - 1
        if 0 <= idx < len(found):
            chosen = found[idx]
            save_active_target("mpy", chosen.device)
            say(f"Vybrana deska: {chosen.device} ({known_name(chosen, MP_DEVICES) or chosen.description})", "done")
        else:
            say("Neplatna volba.", "error")
    except ValueError:
        say("Neplatna volba.", "error")
    return 0


# --- Jmena desek (cpy name / mpy name) -----
def select_by_name(tool, target):
    """cpy/mpy select <jmeno>: ulozi jmeno (ne disk/port) - deska se pak najde
    podle UID, i kdyz dostane jine pismeno disku nebo COM port. False = target
    neni jmeno zadne desky."""
    uid = uid_of_name(target)
    if not uid:
        return False
    name = load_names()[uid]
    plat = "CircuitPython" if tool == "cpy" else "MicroPython"
    dev = next((d for d in collect_devices() if d.get("uid") == uid), None)
    if dev and dev["platform"] in ("circuitpython", "micropython") and dev["tool"] != tool:
        other = "MicroPython" if dev["tool"] == "mpy" else "CircuitPython"
        raise CpyError(f"Deska '{name}' ma {other}, ne {plat} - vyber ji prikazem: .\\{dev['tool']} select {name}")
    save_active_target(tool, name)
    where = resolve_board_name(name, tool)
    if where != name:
        say(f"Aktivni {plat} deska: '{name}' ({where}). Najde se podle UID i po zmene disku nebo portu.", "done")
    else:
        say(f"Aktivni {plat} deska nastavena na '{name}' (aktualne neni pripojena).", "warn")
    return True


def board_name_cmd(tool, uid, where, opts):
    """Spolecna cast cpy name / mpy name pro uz nalezenou desku (UID, popis kde je)."""
    if not uid:
        raise CpyError(f"UID desky {where} nejde zjistit - jmeno nemam k cemu ulozit.")
    old = name_of(uid)
    if opts.has("clear"):
        save_name(uid, None)
        if old and load_active_raw(tool) == old:
            save_active_target(tool, None)
        say(f"Deska {where}: jmeno zruseno" + (f" (bylo '{old}')." if old else " (zadne nemela)."), "done")
        return 0
    if opts.args:
        name = check_board_name(" ".join(opts.args))
        save_name(uid, name)
        for t in ("cpy", "mpy"):                    # vybrana podle stareho jmena -> nove jmeno
            if old and load_active_raw(t) == old:
                save_active_target(t, name)
        say(f"Deska {where} se jmenuje '{name}'" + (f" (driv '{old}')" if old and old != name else "") + ".", "done")
        say(f"   Vybrat ji: .\\{tool} select {name}   (najde se i po zmene disku nebo portu)")
        say(f"   Jmeno plati jen na tomto PC: {NAMES_FILE}")
        return 0
    say(f"Deska {where}: " + (f"jmeno '{old}'" if old else "zatim bez jmena"), "info")
    names = load_names()
    if names:
        connected = {d.get("uid") for d in collect_devices() if d.get("uid")}
        say("Pojmenovane desky na tomto PC:")
        for u, n in sorted(names.items(), key=lambda kv: kv[1].casefold()):
            say(f"   {n:<{BOARD_NAME_MAX}}  UID {u}" + ("  (pripojena)" if u in connected else ""))
    say(f"Pojmenovat: .\\{tool} name Robot1   zrusit: .\\{tool} name --clear   vybrat: .\\{tool} select Robot1")
    return 0


def cp_name(board, opts):
    """cpy name [jmeno | --clear]: jmeno aktivni desky s CircuitPythonem."""
    drive = board.drive_or_none()
    uid = board.boot_info()["uid"] if drive else ""
    port = None
    with contextlib.suppress(CpyError):
        port = board.port_or_none()
    if not uid and port:
        uid = next(((p.serial_number or "") for p in list_ports() if p.device == port), "")
    if not drive and not port:
        raise CpyError("Deska s CircuitPythonem nenalezena (disk CIRCUITPY ani port).")
    where = " / ".join(str(x) for x in (drive, port) if x)
    return board_name_cmd("cpy", uid.upper(), where, opts)


def mp_name(opts):
    """mpy name [jmeno | --clear]: jmeno aktivni desky s MicroPythonem."""
    port, desc, tips = mp_locate(opts)
    if not port:
        raise CpyError("MicroPython deska nenalezena.\n" + "\n".join("       - " + t for t in tips))
    uid = next(((p.serial_number or "") for p in list_ports() if p.device.upper() == port.upper()), "")
    return board_name_cmd("mpy", uid.upper(), port, opts)


# --- Ktera deska to je? (cpy identify / mpy identify, zkratka blink) -----
# Program na desce se zastavi (Ctrl+C), kratky kod v raw REPL blika LED
# (Pico:ed v1/v2 GP25, Pico, Pico 2 W: board.LED / Pin("LED")), u Pico:ed
# s CircuitPythonem navic cely displej; micro:bit LED nema - strida srdicka
# na displeji. Pak mekky restart: program bezi znovu od zacatku.
IDENTIFY_SECONDS = 5

CP_IDENTIFY_SNIPPET = """
import time
led = None
try:
    import board, digitalio
    led = digitalio.DigitalInOut(board.LED)
    led.switch_to_output()
except Exception:
    led = None
disp = None
try:
    from picoed import display as disp
    disp.fill(0)
except Exception:
    disp = None
end = time.monotonic() + %(seconds)d
scrolled = False
i = 0
while time.monotonic() < end or not scrolled:
    on = i %% 2 == 0
    if led:
        led.value = on
    if disp and i == 6 and not scrolled:
        try:
            if led:
                led.value = True
            disp.fill(0)
            disp.scroll(%(text)r)
        except Exception:
            disp = None
    elif disp:
        try:
            disp.fill(15 if on else 0)          # slabe: cely displej naraz = proudovy naraz
        except Exception:
            disp = None
    scrolled = scrolled or i >= 6
    i += 1
    time.sleep(0.25)
if led:
    led.value = False
    led.deinit()
if disp:
    disp.fill(0)
print("IDENTIFY", "led" if led else "", "displej" if disp else "")
"""

MP_IDENTIFY_SNIPPET = """
try:
    from microbit import display, Image, sleep
    for i in range(4):
        display.show(Image.HEART if i %% 2 == 0 else Image.HEART_SMALL)
        sleep(400)
    display.scroll(%(text)r)
    display.show(Image.HEART)
    sleep(800)
    display.clear()
    print("IDENTIFY", "", "displej")
except ImportError:
    import time
    from machine import Pin
    try:
        led = Pin("LED", Pin.OUT)
    except Exception:
        led = Pin(25, Pin.OUT)
    for i in range(%(n)d):
        led.value(i %% 2 == 0)
        time.sleep(0.25)
    led.value(0)
    print("IDENTIFY", "led", "")
"""


def display_text(text):
    """Text pro displej desky: bez diakritiky (pismo displeje ji nema), jen ASCII."""
    import unicodedata
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^ -~]", "", plain).strip() or "?"


def identify_board(port, snippet, tool, who, text):
    """Zastavi program, blika LED / displej, po displeji projede text (jmeno
    desky nebo port) a program spusti znovu."""
    say(f"Deska {who}: blikam a na displej pisu '{display_text(text)}' - podivej se, ktera to je.", "info")
    say("   Program na desce se zastavi a potom spusti znovu od zacatku.")
    code = snippet % {"n": IDENTIFY_SECONDS * 4, "seconds": IDENTIFY_SECONDS, "text": display_text(text)}
    try:
        with Repl(port) as repl:
            repl.interrupt()
            out = repl.run_snippet(code, timeout=IDENTIFY_SECONDS + 40)     # rolovani dlouheho jmena trva
            restarted = repl.soft_reload()
    except OSError as e:                # serial.SerialException: deska zmizela z USB
        raise CpyError(f"Spojeni s deskou na {port} se prerusilo ({e}).\n"
                       "       - deska se odpojila z USB (restart, uvolneny kabel, slaby USB hub?)\n"
                       f"       - pockej par sekund, over .\\{tool} devices a zkus to znovu")
    parts = next((r.split()[1:] for r in out.splitlines() if r.startswith("IDENTIFY")), [])
    what = " a ".join({"led": "LED", "displej": "displej s textem"}.get(p, p) for p in parts if p)
    if what:
        say(f"Hotovo: deska se ukazala - {what}.", "done")
    else:
        warn("Deska nema LED ani displej, ktery bych umel rozsvitit - poznas ji jen podle portu.")
    entry = CP_ENTRY if tool == "cpy" else MP_ENTRY
    say(f"   {entry} znovu spusten." if restarted
        else f"   {entry} se sam nespustil - spust ho: .\\{tool} reset")
    return 0


def cp_identify(board, opts):
    """cpy identify (blink): ktera deska je aktivni - zablika jeji LED (a displej)."""
    port = board.port
    drive = board.drive_or_none()
    uid = board.boot_info()["uid"] if drive else next(
        ((p.serial_number or "") for p in list_ports() if p.device == port), "")
    label = name_of(uid)
    who = (f"'{label}' " if label else "") + " / ".join(str(x) for x in (drive, port) if x)
    return identify_board(port, CP_IDENTIFY_SNIPPET, "cpy", who, label or port)


def mp_identify(opts):
    """mpy identify (blink): ktera deska je aktivni - zablika LED (micro:bit: displej)."""
    port, desc, tips = mp_locate(opts)
    if not port:
        raise CpyError("MicroPython deska nenalezena.\n" + "\n".join("       - " + t for t in tips))
    uid = next(((p.serial_number or "") for p in list_ports() if p.device.upper() == port.upper()), "")
    label = name_of(uid)
    return identify_board(port, MP_IDENTIFY_SNIPPET, "mpy", (f"'{label}' " if label else "") + port, label or port)


# --- Zmenseni souboru pri nahravani (mpy minify / cpy minify) -----
def minify_info(tool):
    """Kratky popis nastaveni zmenseni: "vypnute", nebo uroven (a jmena,
    ktera se neprejmenuji)."""
    level = minify_enabled(tool)
    if not level:
        return "vypnute"
    text = f"ZAPNUTE - {level} ({MINIFY_NAMES[level]})"
    if minify_keep():
        text += "; neprejmenovat: " + ", ".join(minify_keep())
    return text


def minify_split(tool, files):
    """Rozdeli .py soubory na ty, ktere se zmensi, a ty, ktere ne (s duvodem).
    Vraci (zmensi: [rel], nezmensi: [(rel, duvod)])."""
    level = minify_enabled(tool)
    yes, no = [], []
    for f in files:
        if f.suffix.lower() != ".py" or "__pycache__" in f.parts:
            continue
        try:
            rel = f.resolve().relative_to(PROJECT.resolve()).as_posix()
        except ValueError:
            rel = f.name
        if level == "max" and f.name == MP_ENTRY and f.parent.resolve() == PROJECT.resolve():
            yes.append(rel + " (sloucene s mistnimi moduly, ktere importuje)")
        elif f.name in NO_MINIFY:
            no.append((rel, "vychozi - ladis ho"))
        elif minify_excluded(f):
            no.append((rel, "minify exclude"))
        else:
            yes.append(rel)
    return yes, no


def minify_report(st, tool, files):
    """Do kroku Steps vypise nastaveni zmenseni: vypnute = jeden radek,
    zapnute = uroven a co se zmensi / nezmensi."""
    st.info("zmenseni:", minify_info(tool))
    if not minify_enabled(tool):
        return
    yes, no = minify_split(tool, files)

    def short(names):
        return ", ".join(names[:8]) + (f" a dalsich {len(names) - 8}" if len(names) > 8 else "")
    st.info("zmensi se:", short(yes) if yes else "nic")
    if no:
        st.info("nezmensi se:", short([f"{r} ({why})" for r, why in no]))


def minify_cmd(tool, opts):
    """mpy|cpy minify [off|simple|full|max]: zmenseni .py souboru pri nahravani.
    Pamatuje se zvlast pro MicroPython a CircuitPython v .vscode/deska.json.
    minify keep|unkeep <jmena>: jmena, ktera se nikdy neprejmenuji.
    minify exclude|include <soubory>: soubory, ktere se nezmensuji.
    Bez parametru ukaze stav a kolik by se v projektu usetrilo."""
    name = "MicroPython (mpy)" if tool == "mpy" else "CircuitPython (cpy)"
    arg = opts.args[0].lower() if opts.args else ""
    levels = {"simple": "simple", "on": "simple", "zapnout": "simple", "1": "simple", "true": "simple",
              "jednoduche": "simple", "full": "full", "plne": "full", "max": "max",
              "off": "", "vypnout": "", "0": "", "false": ""}
    if arg in levels:
        if levels[arg] in MINIFY_ONLY_MPY and tool != "mpy":
            raise CpyError(f"Uroven '{arg}' (slouceni do jednoho souboru) umi jen mpy. "
                           "Pro CircuitPython pouzij cpy minify full.")
        save_minify(tool, levels[arg])
    elif arg in ("keep", "unkeep", "exclude", "include"):
        data = load_project_settings()
        key = "minify_keep" if arg in ("keep", "unkeep") else "minify_exclude"
        items = [n for n in data.get(key, []) if isinstance(n, str)]
        for n in opts.args[1:]:
            if key == "minify_keep" and not n.isidentifier():
                raise CpyError(f"'{n}' neni platne jmeno v Pythonu.")
            n = n.replace("\\", "/")
            if arg in ("keep", "exclude") and n not in items:
                items.append(n)
            elif arg in ("unkeep", "include") and n in items:
                items.remove(n)
        data[key] = sorted(items)
        save_project_settings(data)
    elif arg:
        raise CpyError(f"Neznama volba '{arg}'. Pouziti: {tool} minify [off|simple|full"
                       + ("|max" if tool == "mpy" else "") + f"], {tool} minify keep|unkeep <jmena>, "
                       f"{tool} minify exclude|include <soubory>")
    level = minify_enabled(tool)
    say(f"Zmenseni souboru pro {name}: "
        + (f"ZAPNUTE - {MINIFY_NAMES[level]} ({level})" if level else "vypnute"), "done")
    say(f"   ulozeno v {PROJECT_SETTINGS.relative_to(PROJECT).as_posix()} (zvlast pro mpy a cpy)")
    say("   simple (jednoduche): odstrani komentare, dokumentacni retezce a mezery, jmena zustanou")
    say("   full   (plne)      : navic prejmenuje lokalni promenne ve funkcich a vytahne opakovane konstanty;")
    say("                        tridy, funkce a globalni promenne zustanou (pouzivaji je jine soubory)")
    if tool == "mpy":
        say("   max    (nejvetsi)  : main.py a mistni moduly, ktere importuje, slouci do jednoho main.py a")
        say("                        prejmenuje vse; chyby pak ukazuji nesmyslna jmena i radky - posledni zachrana")
    say("   Na disku v projektu se nic nemeni - zmensuje se jen to, co jde na desku.")
    say("   pozor: chyba v ZMENSENEM souboru ukaze jine cislo radku nez v editoru. Hledas-li chybu")
    say(f"   v knihovne, vyrad ji: {tool} minify exclude lib/robot.py (zpet: {tool} minify include ...)")
    say(f"   nezmensuje se: {', '.join(sorted(NO_MINIFY))}" + (" (u max se main.py slucuje)" if tool == "mpy" else "")
        + (", " + ", ".join(minify_exclude()) if minify_exclude() else "") + "   (minify exclude)")
    keep = minify_keep()
    say("   neprejmenovat (minify keep): " + (", ".join(keep) if keep else "zadna jmena"))

    # Kolik zabere na desce kazda uroven (vsechny .py soubory, ktere jdou na desku)
    try:
        import python_minifier  # noqa: F401
    except ImportError:
        warn("Chybi knihovna python-minifier - nahravani se zapnutym zmensenim skonci chybou.\n"
             f"       {SETUP_HINT}\n       (rucne: {pip_cmd('python-minifier')})")
        return 1 if level else 0
    profile = mp_guess_profile(opts) if tool == "mpy" else "cpy"
    files = [PROJECT / r for r in project_files(profile)]
    files = [f for f in files if f.suffix.lower() == ".py"]
    if tool == "mpy":
        say(f"   soubory podle pravidel {rule_sections_text(profile)} ({PROFILE_NAMES[profile]})")
    if not files:
        say("   v tomto projektu neni zadny .py soubor k nahrani.")
        return 0
    before = sum(len(board_bytes(f, "none")) for f in files)

    def size(f, lv):
        raw = board_bytes(f, "none")
        return len(raw) if minify_excluded(f) else len(minify_source(raw, f.name, lv))

    rows = [(lv, sum(size(f, lv) for f in files), "") for lv in ("simple", "full")]
    main = PROJECT / MP_ENTRY
    if tool == "mpy" and main in files:
        try:
            unused = {PROJECT / r for r in mp_max_unused(project_files(profile))}
            used = [f for f in files if f not in unused]
            merged_src, merged = mp_merge_program(main, used)
            gone = {m.resolve() for m in merged} | {main.resolve()}
            total = len(minify_source(merged_src.encode("utf-8"), MP_ENTRY, "max")) + sum(
                size(f, "full") for f in used if f.resolve() not in gone)
            rows.append(("max", total, f" (slouci {len(merged)} modulu"
                         + (f", {len(unused)} nepouzitych nenahraje" if unused else "") + ")"))
        except CpyError as e:
            rows.append(("max", None, " - nejde: " + str(e).splitlines()[0].replace("Slouceni: ", "")))
    say(f"   na desku jde {len(files)} .py souboru, {fmt_size(before)}:")
    for lv, after, note in rows:
        mark = "   <- nastaveno" if lv == level else ""
        if after is None:
            say(f"      {lv:6}{note}{mark}")
        else:
            say(f"      {lv:6} -> {fmt_size(after):>9} (usetri {fmt_size(before - after)}, "
                f"{(before - after) * 100 // max(1, before)} %){note}{mark}")
    if not opts.args:
        say(f"   nastavit: {tool} minify off | simple | full" + (" | max" if tool == "mpy" else ""))
    return 0


def cp_minify(board, opts):
    """cpy minify [off|simple|full]: zmenseni .py souboru pri zapisu na CIRCUITPY."""
    return minify_cmd("cpy", opts)


def mp_minify(opts):
    """mpy minify [off|simple|full|max]: zmenseni .py souboru pri nahravani (micro:bit!)."""
    return minify_cmd("mpy", opts)


def files_cmd(tool, opts):
    """mpy|cpy files: co se z projektu nahraje na desku a proc se co vynecha
    (podle .vscode/upload.toml). Na desku nesaha. U mpy plati pravidla
    pripojene desky; jinou desku zvolis: mpy files pico | microbit | mpy."""
    if tool == "cpy":
        profile = "cpy"
    elif opts.args:
        profile = opts.args[0].lower()
        if profile not in ("pico", "microbit", "mpy"):
            raise CpyError("Pouziti: mpy files [pico | microbit | mpy]")
    else:
        profile = mp_guess_profile(opts)
    files, skipped = project_walk(profile)
    if tool == "mpy":
        files, unused = mp_max_files(files)
        skipped += [(r, MAX_UNUSED_WHY) for r in unused]
    layout, problems = board_layout(files, profile)
    say(f"Pravidla: {rules_rel()} - {rule_sections_text(profile)}  ({PROFILE_NAMES[profile]})", "info")
    if tool == "mpy" and not opts.args:
        say("   (pro jinou desku: .\\mpy files pico | microbit | mpy)")
    say("   soubor se nahraje, kdyz je povoleny (enable) a neni zakazany (disable); zakaz vyhrava")
    line()
    total = sum((PROJECT / r).stat().st_size for r in files)
    say(f"Nahraje se ({len(files)} souboru, {fmt_size(total)}):", "info")
    for rel in files:
        dst = layout[rel]
        say(f"   {col(rel, 'file')}" + (f" -> {dst}" if dst != rel else "")
            + f"  ({(PROJECT / rel).stat().st_size} B)  - {upload_check(rel, profile)[1]}")
    if not files:
        say("   nic")
    say(f"Vynecha se ({len(skipped)}):", "info")
    for rel, why in skipped:
        say(f"   {col(rel, 'dir' if rel.endswith('/') else 'size')}  - {why}")
    if profile == "microbit" and files:
        used = microbit_used([(layout[r].split("/")[-1], len(board_bytes(PROJECT / r, "mpy"))) for r in files])
        line()
        say(f"micro:bit: projekt zabere asi {fmt_size(used)} z asi {fmt_size(MICROBIT_V2_FS_SIZE)}"
            + (" (se zmensenim " + minify_enabled("mpy") + ")" if minify_enabled("mpy") else ""), "info")
    if problems:
        line()
        for p in problems:
            warn(p)
        return 1
    return 0


def cp_files(board, opts):
    """cpy files: co se z projektu nahraje na desku (podle .vscode/upload.toml)."""
    return files_cmd("cpy", opts)


def mp_files(opts):
    """mpy files [pico|microbit|mpy]: co se z projektu nahraje na desku."""
    return files_cmd("mpy", opts)


# ============================================================
# ODDIL 9  Napoveda, cteni parametru a hlavni funkce
# ============================================================
HELP_MAIN = """Pouziti:  python .vscode/deska.py <nastroj> <prikaz> [volby]

  mpy <prikaz>    MicroPython (micro:bit, Raspberry Pi Pico, Pico:ed v2)
  cpy <prikaz>    CircuitPython (Pico:ed v1 a v2, disk CIRCUITPY)
  devices         jake desky jsou pripojene a ktery nastroj na ne pouzit
  vscode          nastavi panel a Run on Save v .vscode/settings.json
  commands --json katalog prikazu pro panel ve VS Code
  docs [--check]  vygeneruje navody docs/prikazy/*.md z katalogu prikazu
                  (--check jen overi, ze odpovidaji)

Kratce:  .\\mpy help   .\\cpy help   (Windows PowerShell)
         ./mpy.sh help ./cpy.sh help (Linux / macOS)
"""

# ------------------------------------------------------------
# Katalog prikazu: JEDINY zdroj popisu prikazu cpy a mpy.
# Z nej vznika:
#   - prehled  cpy help / mpy help         (help_overview)
#   - podrobna napoveda  cpy help <prikaz> (help_command)
#   - JSON pro panel ve VS Code: deska.py commands --json (commands_json)
#   - navody docs/prikazy/<prikaz>.md:  deska.py docs   (docs_write; test hlida,
#     ze soubory v gitu odpovidaji katalogu: deska.py docs --check)
# Texty jsou cesky s diakritikou a v Markdownu (`kod`, **tucne**, odrazky "- ").
# Terminal dostane text bez diakritiky a bez znacek Markdownu (to_terminal).
# Hodnota muze byt spolecna, nebo slovnik {"cpy": ..., "mpy": ...} pro kazdy nastroj.
# Pole prikazu:
#   name, tools          jmeno a nastroje ("cpy", "mpy"); aliases {nastroj: [...]}
#   group                skupina (CMD_GROUPS)
#   args                 parametry za prikazem v prehledu, napr. "[soubor]"
#   short, text          jednoradkovy a podrobny popis; notes = jen pro jeden nastroj
#   options              [{"flag", "arg", "text", "tools"}] - volby prikazu
#   param                parametr pro panel (dotaz pred spustenim): {"label",
#                        "required", "placeholder", "files" (glob), "choices",
#                        "browse" (soubor i mimo projekt - okno pro vyber souboru)}
#   examples             [("{t} plot --split", "popis", nastroje)]
#   port, writes, stops  potrebuje seriovy port / zapisuje na desku / zastavi program
#   danger, confirm, yes nebezpecny prikaz ("data" = smaze data, "firmware" = meni
#                        firmware); otazka v dialogu panelu; yes = CLI se samo pta
#                        a panel po potvrzeni prida --yes
# ------------------------------------------------------------
CMD_GROUPS = [
    ("program", "Program na desce"),
    ("soubory", "Soubory na desce"),
    ("vystup", "Výstup, graf a měření"),
    ("deska", "Výběr desky a diagnostika"),
    ("nastaveni", "Nastavení a nápověda"),
    ("pc", "Na PC bez desky"),
    ("firmware", "Firmware (mění desku)"),
]
TOOL_NAMES = {"cpy": "CircuitPython", "mpy": "MicroPython"}
ENTRY = {"cpy": "code.py", "mpy": "main.py"}

_OPT_STOP = {"flag": "--stop", "tools": ("cpy",),
             "text": "před zápisem zastaví program přes sériový port a po zápisu ho jednou spustí "
                     "(hodí se pro velká nahrávání nebo když program vypnul autoreload)"}
_OPT_WATCH = {"flag": "--watch", "tools": ("cpy",),
              "text": "po zápisu poslouchá sériový port a ukáže, jestli se program spustil "
                      "a co vypsal (port musí být volný)"}
_OPT_SAVE = {"flag": "--save", "arg": "jmeno", "text": "uložit pod tímto jménem do složky `data/`"}
_OPT_NOSAVE = {"flag": "--no-save", "text": "nic neukládat"}

COMMANDS_DOC = [
    # ---------------- Soubory na desce ----------------
    dict(name="upload", tools=("cpy", "mpy"), group="soubory",
         args={"cpy": "[--all]", "mpy": ""},
         short="nahraje projekt na desku (jen změněné soubory)",
         text="Nahraje na desku soubory projektu: program, vaše moduly a knihovny. "
              "Co se nahrává a kam, určuje `.vscode/upload.toml`; přehled bez desky ukáže příkaz `files`.\n\n"
              "Nahrávají se jen soubory, které se od desky liší, takže opakované nahrání je rychlé.",
         notes={"cpy": "Soubory se kopírují přímo na disk `CIRCUITPY` (sériový port není potřeba) a `code.py` "
                       "jde jako poslední. Program pak spustí sám CircuitPython (autoreload). "
                       "Když je disk jen pro čtení, příkaz jednou zkusí restartovat desku.",
                "mpy": "Soubory se nahrávají přes sériový port (`mpremote`). MicroPython program po nahrání "
                       "**sám nespustí** - spusťte ho příkazem `reset` (v panelu ▶ Spustit main.py)."},
         options=[{"flag": "--all", "tools": ("cpy",), "text": "nahraje všechny soubory, i nezměněné"},
                  _OPT_STOP, _OPT_WATCH],
         examples=[("{t} upload", "nahraje změněné soubory", None),
                   ("{t} upload --all", "nahraje všechno znovu", ("cpy",)),
                   ("{t} upload --stop", "program při nahrávání stojí, pak se jednou spustí", ("cpy",))],
         port={"cpy": False, "mpy": True}, writes=True, stops={"cpy": False, "mpy": True}),
    dict(name="main", tools=("cpy", "mpy"), group="soubory", aliases={"cpy": ["code"]},
         args={"cpy": "[--all]", "mpy": ""},
         short={"cpy": "nahraje jen code.py", "mpy": "nahraje jen main.py"},
         text="Nahraje na desku jen hlavní program. Rychlejší než `upload`, když jste měnili jen jeho.",
         notes={"cpy": "Program po zápisu spustí autoreload.",
                "mpy": "Program se po nahrání nespustí sám - spusťte ho příkazem `reset`."},
         options=[{"flag": "--all", "tools": ("cpy",), "text": "zapíše i nezměněný soubor"},
                  _OPT_STOP, _OPT_WATCH],
         examples=[("{t} main", "nahraje hlavní program", None)],
         port={"cpy": False, "mpy": True}, writes=True),
    dict(name="save", tools=("cpy",), group="soubory", args="<soubor>",
         short="zkopíruje jeden soubor na desku (volá ho Run on Save po Ctrl+S)",
         text="Zkopíruje na disk `CIRCUITPY` jeden soubor, pokud ho pravidla v `.vscode/upload.toml` povolují "
              "a liší se od desky. Tohle volá rozšíření **Run on Save** po každém `Ctrl+S` - ručně ho "
              "potřebujete jen výjimečně.\n\nSériový port nepoužívá, funguje i s otevřeným Serial Monitorem.",
         param={"label": "soubor", "required": True, "files": "**/*.{py,toml,json,txt,csv}"},
         examples=[("{t} save code.py", "zkopíruje code.py", None)],
         port=False, writes=True),
    dict(name="list", tools=("cpy", "mpy"), group="soubory", aliases={"cpy": ["ls"], "mpy": ["ls"]},
         short="stromový výpis souborů na desce",
         text="Vypíše soubory a složky na desce jako strom, s velikostmi.",
         notes={"mpy": "U micro:bitu ukáže i odhad zaplnění úložiště (asi 20 kB)."},
         examples=[("{t} list", "co je na desce", None)],
         port={"cpy": False, "mpy": True}),
    dict(name="open", tools=("cpy",), group="soubory",
         short="otevře disk CIRCUITPY ve správci souborů",
         text="Otevře disk `CIRCUITPY` aktivní desky v Průzkumníku (Windows), Finderu nebo správci souborů.",
         examples=[("{t} open", "", None)], port=False),
    dict(name="lib", tools=("cpy",), group="soubory", args="[příkaz circup]",
         short="knihovny z Adafruit Bundle (circup): install, update, list…",
         text="Spravuje knihovny CircuitPythonu na desce nástrojem `circup` (stáhne je z Adafruit Bundle "
              "ve verzi pro firmware desky). Bez parametru vypíše nainstalované knihovny (`freeze`).\n\n"
              "Potřebuje internet a nástroj `circup` (nainstaluje `setup.bat`).",
         param={"label": "příkaz circup", "required": False, "placeholder": "install adafruit_motor"},
         examples=[("{t} lib install adafruit_motor", "nainstaluje knihovnu", None),
                   ("{t} lib update", "aktualizuje knihovny na desce", None),
                   ("{t} lib list", "co jde aktualizovat", None)],
         port=False, writes=True),
    dict(name="wipe", tools=("cpy", "mpy"), group="soubory", args={"cpy": "[--format]", "mpy": ""},
         short="smaže všechny soubory na desce (zeptá se)",
         text="Smaže z desky všechny soubory a složky - program, moduly i knihovny. Hodí se pro čistý začátek. "
              "Operace je **nevratná**: co nemáte v projektu na PC, je pryč.",
         notes={"cpy": "`boot_out.txt` zůstane (zapisuje ho CircuitPython sám).",
                "mpy": "Smaže se i `boot.py` a `main.py`; MicroPython pak po startu nic nespustí."},
         options=[{"flag": "--format", "tools": ("cpy",),
                   "text": "místo mazání disk přeformátuje (`storage.erase_filesystem`) - když je souborový "
                           "systém poškozený"},
                  _OPT_STOP, _OPT_WATCH],
         examples=[("{t} wipe", "zeptá se a smaže", None),
                   ("{t} wipe --yes", "bez otázky", None)],
         port={"cpy": False, "mpy": True}, writes=True, danger="data", yes=True,
         confirm={"cpy": "Smazat VŠECHNY soubory na disku CIRCUITPY? Operace je nevratná.",
                  "mpy": "Smazat VŠECHNY soubory na desce s MicroPythonem? Operace je nevratná."}),
    dict(name="setup", tools=("cpy", "mpy"), group="soubory",
         short="kompletní příprava desky: wipe + upload + list (zeptá se)",
         text="Připraví desku od nuly: smaže z ní všechno, nahraje celý projekt a vypíše, co na desce je. "
              "Hodí se pro novou desku nebo když si nejste jisti, co na desce zůstalo. "
              "Smazání je **nevratné**.",
         options=[_OPT_STOP, _OPT_WATCH],
         examples=[("{t} setup", "zeptá se, smaže a nahraje", None)],
         port={"cpy": False, "mpy": True}, writes=True, danger="data", yes=True,
         confirm={"cpy": "Smazat obsah disku CIRCUITPY a nahrát celý projekt znovu? Smazání je nevratné.",
                  "mpy": "Smazat desku s MicroPythonem a nahrát celý projekt znovu? Smazání je nevratné."}),
    # ---------------- Program na desce ----------------
    dict(name="reset", tools=("cpy", "mpy"), group="program", args="[--hard]",
         short={"cpy": "znovu spustí code.py", "mpy": "spustí main.py (restart desky)"},
         text="Spustí program na desce znovu od začátku (měkký restart, jako `Ctrl+D` v REPL) a ukáže jeho "
              "první výstup.",
         notes={"mpy": "U MicroPythonu je to způsob, jak spustit program po nahrání."},
         options=[{"flag": "--hard", "text": "restart celé desky (jako tlačítko RESET): deska se odpojí z USB "
                                             "a znovu připojí"}],
         examples=[("{t} reset", "program znovu od začátku", None),
                   ("{t} reset --hard", "restart celé desky", None)],
         port=True, stops=True),
    dict(name="runmain", tools=("cpy", "mpy"), group="program", aliases={"cpy": ["run"], "mpy": ["run"]},
         args="[soubor]",
         short={"cpy": "spustí code.py (nebo jiný soubor) z RAM bez zápisu na desku",
                "mpy": "spustí main.py (nebo jiný soubor) z RAM bez zápisu na desku"},
         text="Pošle program do paměti desky a spustí ho - na disk se nic nezapisuje. Hodí se na rychlé "
              "vyzkoušení. Moduly, které program importuje, se ale načítají **z desky**: když jste je "
              "změnili, nejdřív je nahrajte (`upload`).",
         param={"label": "soubor", "required": False, "files": "**/*.py"},
         examples=[("{t} runmain", "spustí hlavní program z PC", None),
                   ("{t} runmain pokus.py", "spustí jiný soubor", None)],
         port=True, stops=True),
    dict(name="stop", tools=("cpy",), group="program", args="[--wait]",
         short="zastaví program (Ctrl+C), deska zůstane v REPL",
         text="Zastaví běžící program jako `Ctrl+C`. Deska pak čeká v REPL, dokud program znovu nespustíte "
              "(`reset`) nebo nenahrajete nový.",
         options=[{"flag": "--wait", "text": "nejdřív počká, až se deska připojí - tak jde zastavit i program, "
                                             "který desku hned po startu zahltí"}],
         examples=[("{t} stop", "", None), ("{t} stop --wait", "a pak připojte desku", None)],
         port=True, stops=True),
    dict(name="repl", tools=("cpy", "mpy"), group="program",
         short="interaktivní konzole Pythonu na desce (konec: Ctrl+])",
         text="Otevře konzoli (REPL) desky: můžete psát příkazy Pythonu a hned vidět výsledek, nebo sledovat "
              "výpisy programu. `Ctrl+C` zastaví program, `Ctrl+D` ho spustí znovu, `Ctrl+]` konzoli zavře.",
         examples=[("{t} repl", "", None)], port=True),
    # ---------------- Vystup, graf a mereni ----------------
    dict(name="monitor", tools=("cpy", "mpy"), group="vystup", args="[--restart]",
         short="sleduje výstup print() a ukládá ho do data/ (konec: Ctrl+C)",
         text="Jen čte, co program na desce vypisuje (`print`), a nic do desky neposílá - program běží dál. "
              "Všechno se zároveň ukládá do `data/monitor_<datum>_<čas>.txt`; graf ze záznamu nakreslí "
              "`plot --file=last`.\n\nHodí se i pro jízdu bez kabelu: program počká, až se připojíte "
              "monitorem, a pak vypíše uložené logy - v tom případě **nepoužívejte** `--restart`.",
         options=[{"flag": "--restart", "text": "program nejdřív spustí znovu od začátku"},
                  _OPT_SAVE, _OPT_NOSAVE],
         examples=[("{t} monitor", "sleduje výstup", None),
                   ("{t} monitor --restart", "spustí program znovu a sleduje ho", None),
                   ("{t} monitor --save=jizda1", "uloží do data/jizda1.txt", None)],
         port=True),
    dict(name="plot", tools=("cpy", "mpy"), group="vystup", args="[volby]",
         short="živý graf čísel, která program vypisuje (ukládá do data/*.csv)",
         text="Kreslí v okně graf hodnot, které program vypisuje přes `print()`: každý řádek čísel "
              "(`print(cas, pwm, rychlost)`) je jeden bod, první číslo je osa X. Jména hodnot do legendy "
              "pošlete řádkem `print(\"#plot: čas, PWM, rychlost\")`. Ostatní text se přeskočí.\n\n"
              "Přijaté hodnoty se ukládají do `data/graf_<datum>_<čas>.csv` (čárka, desetinná tečka). "
              "Pro český Excel je převede příkaz `excel`. Podrobně v `docs/Graf.md`.",
         options=[{"flag": "--x", "arg": "N", "text": "osa X = N. číslo na řádku (závislost jedné hodnoty "
                                                       "na druhé, kreslí se tečky)"},
                  {"flag": "--y", "arg": "M[,K]", "text": "kreslit jen tato čísla"},
                  {"flag": "--y2", "arg": "M[,K]", "text": "tato čísla na pravé ose Y s vlastním měřítkem"},
                  {"flag": "--split", "text": "každé číslo ve vlastním grafu pod sebou"},
                  _OPT_SAVE, _OPT_NOSAVE,
                  {"flag": "--file", "arg": "soubor", "text": "nakreslit uložené měření `.csv` nebo záznam "
                                                              "monitoru `.txt` bez desky; `last` = nejnovější "
                                                              "soubor v `data/`"},
                  {"flag": "--seconds", "arg": "N", "text": "graf po N sekundách sám skončí"}],
         examples=[("{t} plot", "živý graf", None),
                   ("{t} plot --y2=3", "3. číslo na pravé ose", None),
                   ("{t} plot --x=2 --y=3", "3. číslo podle 2. (např. rychlost podle PWM)", None),
                   ("{t} plot --file=last", "poslední uložené měření", None)],
         port=True),
    dict(name="excel", tools=("cpy", "mpy"), group="vystup", args="[soubor]",
         short="uložené měření pro český Excel (středník, desetinná čárka)",
         text="Převede uložené měření (`.csv` z `plot`) do tvaru pro český Excel: středník jako oddělovač, "
              "desetinná čárka, kódování UTF-8 s BOM. Vznikne vedle něj `<jméno>_excel.csv`. "
              "Bez jména vezme nejnovější měření v `data/`. Deska není potřeba.",
         param={"label": "soubor", "required": False, "files": "data/*.csv"},
         examples=[("{t} excel", "nejnovější měření", None),
                   ("{t} excel graf_motor_rozjezd", "konkrétní soubor (přípona není nutná)", None)],
         port=False),
    # ---------------- Vyber desky a diagnostika ----------------
    dict(name="devices", tools=("cpy", "mpy"), group="deska",
         short="jaké desky jsou připojené (CircuitPython i MicroPython)",
         text="Vypíše připojené desky: port, disk, jméno desky (`name`), firmware a která je vybraná. "
              "Sériové porty neotevírá, takže nevadí běžícímu REPL ani monitoru. "
              "Stejně funguje i `python .vscode/deska.py devices`.",
         options=[{"flag": "--json", "text": "výpis jako JSON (čte ho panel ve VS Code)"}],
         examples=[("{t} devices", "", None)], port=False),
    dict(name="select", tools=("cpy", "mpy"), group="deska",
         args={"cpy": "[disk|port|jméno|auto]", "mpy": "[port|jméno|auto]"},
         short="vybere aktivní desku, když je jich připojeno víc",
         text="Určí, se kterou deskou budou příkazy pracovat. Bez parametru nabídne očíslovaný seznam. "
              "Vybrat jde portem, u CircuitPythonu i diskem, nebo jménem z příkazu `name` - deska se pak najde "
              "i po přepojení do jiného USB. `auto` výběr zruší (použije se první nalezená deska).\n\n"
              "Totéž udělá kliknutí na desku v panelu. Kterou desku máte vybranou, ukáže `identify`.",
         param={"label": "deska", "required": False, "choices": "devices"},
         examples=[("{t} select", "nabídne seznam", None),
                   ("{t} select COM5", "podle portu", None),
                   ("{t} select F:", "podle disku", ("cpy",)),
                   ("{t} select Robot1", "podle jména", None),
                   ("{t} select auto", "zrušit výběr", None)],
         port=False),
    dict(name="name", tools=("cpy", "mpy"), group="deska", args="[jméno]",
         short="pojmenuje aktivní desku (např. Robot1)",
         text="Uloží jméno aktivní desky. Jméno patří desce (číslu UID jejího čipu), ne portu ani disku, "
              "takže platí i po `wipe`, po přehrání firmwaru a po přepojení do jiného USB - ale jen na tomto PC. "
              "Jméno pak ukazují `devices`, `select` a panel a deska se dá vybrat jménem (`select Robot1`).\n\n"
              "Bez jména příkaz vypíše jméno aktivní desky a všechny pojmenované desky. Jméno má nejvýš "
              "24 znaků (písmena, číslice, mezera, `.`, `-`, `_`) a jedno jméno může mít jen jedna deska.",
         options=[{"flag": "--clear", "text": "jméno zruší"}],
         param={"label": "jméno desky", "required": False, "placeholder": "Robot1"},
         examples=[("{t} name Robot1", "pojmenuje aktivní desku", None),
                   ("{t} name", "ukáže jména", None),
                   ("{t} name --clear", "zruší jméno", None)],
         port=False),
    dict(name="identify", tools=("cpy", "mpy"), group="deska", aliases={"cpy": ["blink"], "mpy": ["blink"]},
         short="která deska je aktivní? zabliká LED a ukáže jméno",
         text="Ukáže, se kterou deskou nástroj pracuje: zastaví program, bliká LED a pak program spustí znovu. "
              "Na disk se nic nezapisuje.",
         notes={"cpy": "Pico:ed navíc bliká celým displejem a projede na něm jméno desky (nebo port).",
                "mpy": "Pico bliká LED. micro:bit LED nemá - ukáže srdíčko a jméno desky (nebo port)."},
         examples=[("{t} identify", "", None), ("{t} blink", "totéž", None)],
         port=True, stops=True),
    dict(name="check", tools=("cpy", "mpy"), group="deska", args={"cpy": "[--no-repl]", "mpy": ""},
         short="diagnostika desky",
         text="Zkontroluje desku a vypíše, co zjistí.",
         notes={"cpy": "Disk (i jestli jde zapisovat - disk jen pro čtení pozná a jednou zkusí restartovat "
                       "desku), firmware, verzi Pico:ed (v1 / v2), sériový port a test REPL (program se zastaví "
                       "a znovu spustí), nouzový režim a vypnutý autoreload.",
                "mpy": "Odpověď desky, firmware, volnou paměť a místo, soubory na desce a nastavení zmenšení "
                       "souborů."},
         options=[{"flag": "--no-repl", "tools": ("cpy",), "text": "bez testu REPL - program na desce běží dál"}],
         examples=[("{t} check", "", None)],
         port=True, stops={"cpy": True, "mpy": False}),
    # ---------------- Nastaveni a napoveda ----------------
    dict(name="files", tools=("cpy", "mpy"), group="nastaveni", args={"cpy": "", "mpy": "[pico|microbit]"},
         short="co se z projektu nahraje na desku a proč se co vynechá (bez desky)",
         text="Ukáže přesný seznam souborů, které `upload` nahraje, kam na desce půjdou a proč se ostatní "
              "vynechají - podle pravidel v `.vscode/upload.toml`. Deska není potřeba.",
         notes={"mpy": "Pravidla se liší pro Pico a micro:bit (ten nemá složky). Bez parametru se použije "
                       "připojená deska; jinou zvolíte parametrem `pico` nebo `microbit`."},
         param={"tools": ("mpy",), "label": "deska", "required": False, "choices": ["pico", "microbit"]},
         examples=[("{t} files", "", None), ("{t} files microbit", "pravidla pro micro:bit", ("mpy",))],
         port=False),
    dict(name="minify", tools=("cpy", "mpy"), group="nastaveni",
         args={"cpy": "[off|simple|full]", "mpy": "[off|simple|full|max]"},
         short="zmenšení .py souborů při nahrávání (šetří místo)",
         text="Zapne nebo vypne zmenšování `.py` souborů při nahrávání: `simple` odstraní komentáře "
              "a prázdné řádky, `full` navíc zkrátí jména. Zdrojáky v projektu se nemění. Nastavení se "
              "pamatuje v projektu. Bez parametru ukáže stav a kolik by se ušetřilo.\n\n"
              "- `minify keep <jména>` - jména, která se nikdy nepřejmenují (`unkeep` = odebrat)\n"
              "- `minify exclude <soubory>` - soubory, které se nezmenšují (`include` = vrátit)",
         notes={"mpy": "Hlavně pro micro:bit (asi 20 kB místa). `max` navíc sloučí program a moduly do "
                       "jednoho souboru. Podrobně v `docs/MicroBit.md`.",
                "cpy": "Na Pico:ed obvykle není potřeba."},
         param={"label": "úroveň", "required": False,
                "choices": {"cpy": ["off", "simple", "full"], "mpy": ["off", "simple", "full", "max"]}},
         examples=[("{t} minify", "ukáže stav", None), ("{t} minify simple", "zapne", None),
                   ("{t} minify off", "vypne", None)],
         port=False),
    dict(name="help", tools=("cpy", "mpy"), group="nastaveni", args="[příkaz]",
         short="přehled příkazů; s příkazem podrobná nápověda",
         text="Bez parametru vypíše přehled všech příkazů. S jménem příkazu vypíše podrobnou nápovědu: "
              "popis, volby a příklady. Totéž udělá volba `--help` za příkazem. Podrobné návody jsou "
              "v `docs/prikazy/`.",
         examples=[("{t} help", "přehled", None), ("{t} help plot", "nápověda k plot", None),
                   ("{t} plot --help", "totéž", None)],
         port=False),
    # ---------------- Na PC bez desky ----------------
    dict(name="sim", tools=("cpy", "mpy"), group="pc", args="[soubor]",
         short={"cpy": "simulace code.py na PC (falešný hardware)", "mpy": "simulace main.py na PC (falešný hardware)"},
         text="Spustí program na PC místo na desce. Moduly desky nahradí falešný hardware z `pc/_fake` a "
              "konzole vypisuje, co by dělala LED, displej a bzučák. Klávesy `a` / `b` stisknou tlačítko "
              "A / B, `q` simulaci ukončí.",
         notes={"cpy": "Simuluje Pico:ed.",
                "mpy": "Simuluje Pico:ed v2, Raspberry Pi Pico nebo micro:bit (na micro:bitu `l` = logo). "
                       "Bez volby podle připojené desky: micro:bit, jinak Pico:ed."},
         options=[{"flag": "--picoed", "tools": ("mpy",), "text": "simulovat ELECFREAKS Pico:ed v2"},
                  {"flag": "--pico", "tools": ("mpy",), "text": "simulovat Raspberry Pi Pico"},
                  {"flag": "--microbit", "tools": ("mpy",), "text": "simulovat BBC micro:bit v2"}],
         param={"label": "soubor", "required": False, "files": "**/*.py"},
         examples=[("{t} sim", "simulace hlavního programu", None),
                   ("{t} sim --microbit", "jako na micro:bitu", ("mpy",))],
         port=False),
    dict(name="test", tools=("cpy", "mpy"), group="pc", args="[vzor]",
         short={"cpy": "unit testy z pc/tests na PC", "mpy": "unit testy z pc/tests_mpy na PC"},
         text="Spustí unit testy programu na PC s falešným hardwarem (čas v testu sám neběží, test ho posouvá). "
              "Vzor vybere jen některé soubory testů.",
         options=[{"flag": "--coverage", "text": "navíc pokrytí kódu: kolik řádků programu a knihoven testy spustily"},
                  {"flag": "--html", "text": "pokrytí i jako stránka s obarveným kódem (`htmlcov/index.html`, "
                                             "otevře se v prohlížeči)"}],
         param={"label": "vzor (např. test_code)", "required": False},
         examples=[("{t} test", "všechny testy", None), ("{t} test --coverage", "s pokrytím kódu", None)],
         port=False),
    # ---------------- Firmware ----------------
    dict(name="bootloader", tools=("cpy",), group="firmware",
         short="přepne desku do režimu BOOTSEL (disk RPI-RP2 / RP2350)",
         text="Přepne desku do režimu pro nahrání firmwaru (BOOTSEL): disk `CIRCUITPY` zmizí a objeví se "
              "disk `RPI-RP2` (čip RP2040: Pico, Pico W, Pico:ed) nebo `RP2350` (Pico 2, Pico 2 W, Cytron "
              "MOTION 2350 Pro). Program přestane běžet. Zpět: tlačítko RESET na desce, nebo nahrajte firmware "
              "příkazem `flash`.",
         examples=[("{t} bootloader", "", None)],
         port=True, stops=True, danger="firmware",
         confirm="Přepnout desku do režimu pro nahrání firmwaru (BOOTSEL)? Program přestane běžet a disk "
                 "CIRCUITPY zmizí, dokud nestisknete RESET nebo nenahrajete firmware."),
    dict(name="flash", tools=("cpy",), group="firmware", args="<soubor.uf2>",
         short="nahraje do desky firmware (.uf2)",
         text="Nahraje do desky nový firmware ze souboru `.uf2` (např. jinou verzi CircuitPythonu, nebo "
              "MicroPython). Když deska není v bootloaderu, nejdřív ho do něj přepne. Firmware pro všechny "
              "desky kurzu a mazací firmware jsou ve složce `firmware/` (přehled v `firmware/README.md`).\n\n"
              "Soubor pro jiný čip, než má deska (RP2040 / RP2350), příkaz odmítne - bootloader by ho tiše "
              "ignoroval a deska by nic neudělala.\n\n"
              "**Pozor:** jiný firmware může znamenat jiné knihovny a jiný jazyk desky - po nahrání "
              "MicroPythonu se deska ovládá příkazy `mpy`, ne `cpy`.",
         param={"label": "soubor .uf2", "required": True, "files": "**/*.uf2", "browse": True},
         examples=[("{t} flash firmware\\adafruit-circuitpython-elecfreaks_picoed-en_US-10.3.2.uf2",
                    "CircuitPython pro Pico:ed", None),
                   ("{t} flash firmware\\RPI_PICO-20260824-v1.29.0.uf2", "MicroPython pro Pico / Pico:ed", None),
                   ("{t} flash firmware\\flash_nuke.uf2", "smaže celou paměť desky RP2040", None)],
         port=True, stops=True, danger="firmware", yes=True,
         confirm="Nahrát do desky NOVÝ FIRMWARE? Deska se přepne do bootloaderu a firmware se přepíše. "
                 "Se špatným souborem přestane deska fungovat, dokud nenahrajete správný firmware."),
]

# Volby, ktere plati pro vic prikazu (v prehledu na konci)
COMMON_OPTIONS = {
    "cpy": [("--port COMx", "sériový port desky (jinak automaticky; proměnná CIRCUITPY_PORT)"),
            ("--drive F:", "disk desky (jinak automaticky; proměnná CIRCUITPY_PATH)"),
            ("-y, --yes", "bez potvrzovací otázky (wipe, setup, flash)"),
            ("--help", "podrobná nápověda k příkazu")],
    "mpy": [("--port COMx", "port desky (jinak automaticky; proměnná MICROPYTHON_PORT)"),
            ("-y, --yes", "bez potvrzovací otázky (wipe, setup)"),
            ("--help", "podrobná nápověda k příkazu")],
}
HELP_FOOT = {
    "cpy": "Práce se soubory (save, upload, main, list, wipe, setup) sériový port NEPOUŽÍVÁ - soubory se "
           "zapisují přímo na disk a nový kód spustí autoreload. Port potřebují jen příkazy, které s deskou "
           "mluví (repl, runmain, monitor, plot, stop, reset, check, identify, wipe --format, bootloader) - "
           "před nimi Serial Monitor odpojte.",
    "mpy": "Všechny příkazy, které pracují s deskou, potřebují sériový port - před nimi zavřete REPL "
           "nebo Serial Monitor v jiném okně.",
}
DOCS_DIR_REL = "docs/prikazy"
DOCS_MARK = "<!-- Vygenerovano z katalogu prikazu v .vscode/deska.py (deska.py docs) - needitovat rucne. -->"
_ASCII_MAP = str.maketrans({"–": "-", "—": "-", "…": "...", "→": "->", "←": "<-", "×": "x", "„": '"',
                            "“": '"', "”": '"', "‚": "'", "‘": "'", "’": "'", "▶": ">", "↻": "", "⬆": "^",
                            "·": "-", "≥": ">=", "≤": "<="})


def per_tool(value, tool):
    """Hodnota pole katalogu pro nastroj (spolecna, nebo {"cpy": .., "mpy": ..})."""
    return value.get(tool) if isinstance(value, dict) else value


def to_ascii(text):
    """Text pro terminal: bez diakritiky (jako ostatni vypisy deska.py)."""
    import unicodedata
    text = (text or "").translate(_ASCII_MAP)
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


def to_terminal(md):
    """Markdown z katalogu -> prosty text pro terminal (bez `` a **, bez diakritiky)."""
    return to_ascii(md.replace("**", "").replace("`", ""))


def catalog_entry(name, tool=None):
    """Prikaz z katalogu podle jmena nebo aliasu (pro nastroj), nebo None."""
    for c in COMMANDS_DOC:
        if tool and tool not in c["tools"]:
            continue
        if c["name"] == name or any(name in (per_tool(c.get("aliases", {}), t) or [])
                                    for t in ([tool] if tool else c["tools"])):
            return c
    return None


def cmd_options(c, tool):
    return [o for o in c.get("options", []) if tool in o.get("tools", c["tools"])]


def cmd_examples(c, tool):
    return [(ln.format(t=tool), txt) for ln, txt, tools in c.get("examples", []) if tools is None or tool in tools]


def cmd_param(c, tool):
    p = c.get("param")
    if not p or tool not in p.get("tools", c["tools"]):
        return None
    p = dict(p)
    p.pop("tools", None)
    p["choices"] = per_tool(p.get("choices"), tool)
    return p


def opt_text(o):
    return o["flag"] + (f"={o['arg']}" if o.get("arg") else "")


def _wrap(text, width, indent, first=""):
    import textwrap
    out = []
    for i, para in enumerate(text.split("\n")):
        if not para.strip():
            out.append("")
            continue
        sub = indent + ("  " if para.lstrip().startswith("- ") else "")
        out.append(textwrap.fill(para, width, initial_indent=first if i == 0 and first else indent,
                                 subsequent_indent=sub, break_on_hyphens=False))
    return "\n".join(out)


def help_overview(tool):
    """Prehled prikazu nastroje (cpy help / mpy help) - z katalogu."""
    prefix = ".\\" + tool
    lines = [f"Pouziti: {tool} <prikaz> [volby]          (v PowerShellu: {prefix} <prikaz>)",
             f"Podrobna napoveda k prikazu: {tool} help <prikaz>   (navody: {DOCS_DIR_REL}/)"]
    for gid, gtitle in CMD_GROUPS:
        cmds = [c for c in COMMANDS_DOC if c["group"] == gid and tool in c["tools"]]
        if not cmds:
            continue
        lines += ["", to_ascii(gtitle) + ":"]
        for c in cmds:
            aliases = per_tool(c.get("aliases", {}), tool) or []
            head = c["name"] + (f" ({', '.join(aliases)})" if aliases else "")
            args = to_ascii(per_tool(c.get("args", ""), tool))
            head = f"  {head} {args}".rstrip()
            short = to_terminal(per_tool(c["short"], tool))
            if len(head) < 24:
                lines.append(_wrap(short, 78, " " * 24, head.ljust(24)))
            else:
                lines.append(head)
                lines.append(_wrap(short, 78, " " * 24))
    lines += ["", "Volby pro vice prikazu:"]
    lines += [f"  {flag:<22}{to_ascii(txt)}" for flag, txt in COMMON_OPTIONS[tool]]
    lines += ["", _wrap(to_terminal(HELP_FOOT[tool]), 78, "")]
    return "\n".join(lines)


def help_command(c, tool):
    """Podrobna napoveda k jednomu prikazu (cpy help <prikaz>, cpy <prikaz> --help)."""
    aliases = per_tool(c.get("aliases", {}), tool) or []
    args = to_ascii(per_tool(c.get("args", ""), tool))
    lines = [f"{tool} {c['name']} {args}".rstrip() + (f"   (zkratka: {', '.join(aliases)})" if aliases else ""),
             "  " + to_terminal(per_tool(c["short"], tool)), ""]
    text = c["text"] + ("\n\n" + c["notes"][tool] if tool in c.get("notes", {}) else "")
    lines.append(_wrap(to_terminal(text), 78, "  "))
    facts = []
    if per_tool(c.get("port"), tool):
        facts.append("potrebuje seriovy port")
    if per_tool(c.get("writes"), tool):
        facts.append("zapisuje na desku")
    if per_tool(c.get("stops"), tool):
        facts.append("zastavi program")
    if c.get("danger"):
        facts.append("NEVRATNE - smaze data" if c["danger"] == "data" else "MENI FIRMWARE DESKY")
    if facts:
        lines += ["", "  " + ", ".join(facts)]
    opts = cmd_options(c, tool)
    if opts:
        lines += ["", "Volby:"]
        for o in opts:
            head = f"  {opt_text(o)}"
            if len(head) < 22:
                lines.append(_wrap(to_terminal(o["text"]), 78, " " * 22, head.ljust(22)))
            else:
                lines += [head, _wrap(to_terminal(o["text"]), 78, " " * 22)]
    ex = cmd_examples(c, tool)
    if ex:
        lines += ["", "Priklady:"]
        width = max(len(ln) for ln, _ in ex) + 4
        for ln, txt in ex:
            lines.append((f"  .\\{ln:<{width}}" + to_ascii(txt)).rstrip())
    lines += ["", f"Podrobny navod: {DOCS_DIR_REL}/{c['name']}.md"]
    return "\n".join(lines)


def commands_json():
    """Katalog pro panel ve VS Code (deska.py commands --json)."""
    basic = {}
    for b in PANEL_BUTTONS:
        tool, name = b[3].split()[:2]
        basic.setdefault((tool, name), b[0])
    out = []
    for c in COMMANDS_DOC:
        for tool in c["tools"]:
            out.append({
                "tool": tool, "name": c["name"], "aliases": per_tool(c.get("aliases", {}), tool) or [],
                "group": c["group"], "args": per_tool(c.get("args", ""), tool),
                "short": per_tool(c["short"], tool), "text": c["text"], "note": c.get("notes", {}).get(tool),
                "options": [{"flag": o["flag"], "arg": o.get("arg"), "text": o["text"]} for o in cmd_options(c, tool)],
                "param": cmd_param(c, tool),
                "examples": [{"command": ln, "text": txt} for ln, txt in cmd_examples(c, tool)],
                "port": bool(per_tool(c.get("port"), tool)), "writes": bool(per_tool(c.get("writes"), tool)),
                "stops": bool(per_tool(c.get("stops"), tool)), "danger": c.get("danger"),
                "confirm": per_tool(c.get("confirm"), tool), "yes": bool(c.get("yes")),
                "basic": basic.get((tool, c["name"])), "doc": f"{DOCS_DIR_REL}/{c['name']}.md",
            })
    return {"version": 1, "tool": SCRIPT_VERSION, "groups": [{"id": g, "title": t} for g, t in CMD_GROUPS],
            "commands": out}


def cmd_commands(opts):
    """deska.py commands --json: katalog prikazu pro panel ve VS Code.
    Diakritika jako \\uXXXX (ensure_ascii) - projde rourou v jakemkoli kodovani."""
    print(json.dumps(commands_json()))


# --- Navody docs/prikazy/*.md (generuje deska.py docs) -----
def _doc_usage(c):
    rows = []
    for tool in c["tools"]:
        args = per_tool(c.get("args", ""), tool)
        aliases = per_tool(c.get("aliases", {}), tool) or []
        rows.append(f"| {TOOL_NAMES[tool]} | `.\\{tool} {c['name']}{(' ' + args) if args else ''}`"
                    + (f" (zkratka `{', '.join(aliases)}`)" if aliases else "") + " |")
    return ["| Platforma | Zápis (Windows PowerShell) |", "|---|---|", *rows]


def doc_command(c):
    """Markdown navodu k jednomu prikazu."""
    shorts = {per_tool(c["short"], t) for t in c["tools"]}
    title = c["short"] if isinstance(c["short"], str) else per_tool(c["short"], c["tools"][0])
    lines = [DOCS_MARK, "", f"# `{c['name']}` – {title[0].upper() + title[1:]}", "",
             f"[← Všechny příkazy](README.md) · skupina **{dict(CMD_GROUPS)[c['group']]}**", ""]
    if len(shorts) > 1:
        lines += [f"- **{TOOL_NAMES[t]}:** {per_tool(c['short'], t)}" for t in c["tools"]] + [""]
    lines += _doc_usage(c) + ["", "Na Linuxu a macOS místo `.\\cpy` / `.\\mpy` pište `./cpy.sh` / `./mpy.sh`.", ""]
    if c.get("danger"):
        warn = ("**Pozor: příkaz nevratně smaže data na desce.**" if c["danger"] == "data"
                else "**Pozor: příkaz mění firmware desky.** Používejte ho jen, když víte, proč.")
        lines += ["> [!CAUTION]", "> " + warn, ""]
    lines += ["## Co dělá", "", c["text"], ""]
    for tool in c["tools"]:
        if tool in c.get("notes", {}):
            if len(c["tools"]) > 1:
                lines += [f"### {TOOL_NAMES[tool]}", ""]
            lines += [c["notes"][tool], ""]
    facts = []
    for key, yes_text in (("port", "potřebuje sériový port (zavřete předtím REPL a Serial Monitor)"),
                          ("writes", "zapisuje na desku"), ("stops", "zastaví program na desce")):
        tools = [t for t in c["tools"] if per_tool(c.get(key), t)]
        if tools:
            facts.append(f"- {yes_text}" + ("" if len(tools) == len(c["tools"])
                                            else " – jen " + ", ".join(TOOL_NAMES[t] for t in tools)))
    if facts:
        lines += ["## Vlastnosti", "", *facts, ""]
    opts = {}
    for tool in c["tools"]:
        for o in cmd_options(c, tool):
            opts.setdefault(opt_text(o), [o, []])[1].append(tool)
    if opts:
        lines += ["## Volby", "", "| Volba | Co dělá |", "|---|---|"]
        for text, (o, tools) in opts.items():
            only = "" if len(tools) == len(c["tools"]) else f" *(jen {', '.join(TOOL_NAMES[t] for t in tools)})*"
            lines.append(f"| `{text}` | {o['text']}{only} |")
        lines.append("")
    lines += ["## Příklady", "", "```powershell"]
    ex = list(dict.fromkeys(e for tool in c["tools"] for e in cmd_examples(c, tool)))
    width = max(len(ln) for ln, _ in ex) + 4
    lines += [(f".\\{ln:<{width}}" + (f"# {txt}" if txt else "")).rstrip() for ln, txt in ex]
    lines += ["```", ""]
    basic = [b for b in PANEL_BUTTONS if b[3].split()[1:2] == [c["name"]]]
    lines += ["## V panelu VS Code", ""]
    if basic:
        lines.append("Tlačítko " + ", ".join(f"**{b[2].split('  ', 1)[-1]}** ({b[5][0]})" for b in basic)
                     + ". Ostatní varianty v nabídce **Další příkazy** nebo pravým tlačítkem myši.")
    else:
        lines.append("V bloku desky v nabídce **Další příkazy**; pravým tlačítkem myši i s nápovědou "
                     "a volbami.")
    lines.append("")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines))


def doc_index():
    lines = [DOCS_MARK, "", "# Příkazy `cpy` a `mpy`", "",
             "Návod ke každému příkazu nástroje `.vscode/deska.py`. V terminálu totéž vypíše "
             "`.\\cpy help <příkaz>` / `.\\mpy help <příkaz>`, v panelu VS Code ⓘ u příkazu nebo pravé "
             "tlačítko myši → **Nápověda**.", "",
             "Sloupce: **C** = CircuitPython (`cpy`), **M** = MicroPython (`mpy`).", ""]
    for gid, gtitle in CMD_GROUPS:
        cmds = [c for c in COMMANDS_DOC if c["group"] == gid]
        if not cmds:
            continue
        lines += [f"## {gtitle}", "", "| Příkaz | C | M | Co dělá |", "|---|---|---|---|"]
        for c in cmds:
            short = c["short"] if isinstance(c["short"], str) else \
                " · ".join(f"{'C' if t == 'cpy' else 'M'}: {per_tool(c['short'], t)}" for t in c["tools"])
            mark = "⚠ " if c.get("danger") else ""
            lines.append(f"| [`{c['name']}`]({c['name']}.md) | {'✓' if 'cpy' in c['tools'] else ''} | "
                         f"{'✓' if 'mpy' in c['tools'] else ''} | {mark}{short} |")
        lines.append("")
    lines += ["## Volby pro více příkazů", "", "| Volba | CircuitPython | MicroPython |", "|---|---|---|"]
    for flag in dict.fromkeys(f for t in ("cpy", "mpy") for f, _ in COMMON_OPTIONS[t]):
        cells = [next((txt for f, txt in COMMON_OPTIONS[t] if f == flag), "–") for t in ("cpy", "mpy")]
        lines.append(f"| `{flag}` | {cells[0]} | {cells[1]} |")
    lines += ["", HELP_FOOT["cpy"], "", HELP_FOOT["mpy"], ""]
    return "\n".join(lines)


def docs_files():
    """{jmeno souboru: obsah} pro docs/prikazy/."""
    files = {"README.md": doc_index()}
    for c in COMMANDS_DOC:
        files[f"{c['name']}.md"] = doc_command(c)
    return files


def cmd_docs(opts):
    """deska.py docs [--check]: vygeneruje navody docs/prikazy/*.md z katalogu.
    --check jen porovna (rc 1, kdyz se lisi) - pro testy a pred commitem."""
    folder = PROJECT / DOCS_DIR_REL
    want = docs_files()
    have = {p.name: p.read_text(encoding="utf-8") for p in folder.glob("*.md")} if folder.is_dir() else {}
    stale = [n for n, t in have.items() if n not in want and DOCS_MARK in t]
    changed = [n for n, t in want.items() if have.get(n) != t]
    if opts.has("check"):
        if changed or stale:
            say(f"Navody v {DOCS_DIR_REL}/ neodpovidaji katalogu: " + ", ".join(changed + stale), "warn")
            say("Vygeneruj je: python .vscode/deska.py docs")
            return 1
        say(f"Navody v {DOCS_DIR_REL}/ odpovidaji katalogu ({len(want)} souboru).", "done")
        return 0
    folder.mkdir(parents=True, exist_ok=True)
    for n in changed:
        (folder / n).write_text(want[n], encoding="utf-8", newline="\n")
    for n in stale:
        (folder / n).unlink()
    say(f"{DOCS_DIR_REL}/: zapsano {len(changed)}, smazano {len(stale)}, beze zmeny "
        f"{len(want) - len(changed)} souboru.", "done")
    return 0


# Tabulky prikazu: jmeno -> (funkce, povolene volby).
# Funkce CircuitPythonu dostavaji (board, opts), MicroPythonu jen (opts).
CPY_COMMANDS = {
    "upload": (cp_upload, {"all", "stop", "watch"}),
    "main": (cp_main, {"all", "stop", "watch"}),
    "code": (cp_main, {"all", "stop", "watch"}),
    "save": (cp_save, set()),
    "runmain": (cp_runmain, set()),
    "run": (cp_runmain, set()),
    "repl": (cp_repl, set()),
    "list": (cp_list, set()),
    "ls": (cp_list, set()),
    "check": (cp_check, {"no-repl"}),
    "wipe": (cp_wipe, {"format", "stop", "watch"}),
    "setup": (cp_setup, {"stop", "watch"}),
    "stop": (cp_stop, {"wait"}),
    "reset": (cp_reset, {"hard"}),
    "monitor": (cp_monitor, {"restart", "save", "no-save"}),
    "plot": (cp_plot, {"seconds", "x", "y", "y2", "split", "save", "no-save", "file"}),
    "excel": (cp_excel, set()),
    "lib": (cp_lib, set()),
    "open": (cp_open, set()),
    "bootloader": (cp_bootloader, set()),
    "flash": (cp_flash, set()),
    "select": (cp_select, set()),
    "name": (cp_name, {"clear"}),
    "identify": (cp_identify, set()),
    "blink": (cp_identify, set()),
    "minify": (cp_minify, set()),
    "files": (cp_files, set()),
    "sim": (cp_sim, set()),
    "test": (cp_test, {"coverage", "html"}),
}
MPY_COMMANDS = {
    "upload": (mp_upload, set()),
    "main": (mp_main, set()),
    "runmain": (mp_runmain, set()),
    "run": (mp_runmain, set()),
    "repl": (mp_repl, set()),
    "list": (mp_list, set()),
    "ls": (mp_list, set()),
    "check": (mp_check, set()),
    "wipe": (mp_wipe, set()),
    "setup": (mp_setup, set()),
    "reset": (mp_reset, {"hard"}),
    "plot": (mp_plot, {"seconds", "x", "y", "y2", "split", "save", "no-save", "file"}),
    "excel": (mp_excel, set()),
    "monitor": (mp_monitor, {"restart", "save", "no-save"}),
    "select": (mp_select, set()),
    "name": (mp_name, {"clear"}),
    "identify": (mp_identify, set()),
    "blink": (mp_identify, set()),
    "minify": (mp_minify, set()),
    "files": (mp_files, set()),
    "sim": (mp_sim, {"picoed", "pico", "microbit"}),
    "test": (mp_test, {"coverage", "html"}),
}
VALUE_OPTIONS = {"--port": "port", "-p": "port", "--drive": "drive", "-d": "drive"}


class Options:
    """Co uzivatel napsal na prikazovou radku."""

    def __init__(self, tool):
        env_port = "CIRCUITPY_PORT" if tool == "cpy" else "MICROPYTHON_PORT"
        self.port = os.environ.get(env_port) or None
        self.drive = os.environ.get("CIRCUITPY_PATH") or None
        self.flags = {}                 # volby typu --all (hodnota True) nebo --seconds=5
        self.args = []                  # ostatni slova za prikazem
        self.cmd = None

    def has(self, flag):
        return flag in self.flags

    def number(self, flag):
        v = self.flags.get(flag)
        try:
            return float(v) if v not in (None, True) else None
        except ValueError:
            raise CpyError(f"Volba --{flag} potrebuje cislo.")


def parse_args(tool, argv):
    o = Options(tool)
    i = 0
    while i < len(argv):
        a = argv[i]
        if o.cmd == "lib" and a not in VALUE_OPTIONS and not a.startswith(("--port=", "--drive=")):
            o.args.append(a)                    # vse za "cpy lib" patri nastroji circup
        elif a in VALUE_OPTIONS:
            if i + 1 >= len(argv):
                raise CpyError(f"Volba {a} potrebuje hodnotu.")
            setattr(o, VALUE_OPTIONS[a], argv[i + 1])
            i += 1
        elif a.startswith(("--port=", "--drive=")):
            key, val = a[2:].split("=", 1)
            setattr(o, key, val)
        elif a in ("-y", "--yes"):
            o.flags["yes"] = True
        elif a in ("-h", "--help", "/?"):
            o.flags["help"] = True
        elif a.startswith("--"):
            key, _, val = a[2:].partition("=")
            o.flags[key] = val if val else True
        elif o.cmd is None:
            o.cmd = a.lower()
        else:
            o.args.append(a)
        i += 1
    return o


def main(argv):
    tool = argv[0].lower() if argv else ""
    if "--json" not in argv:                    # JSON cte program - bez hlavicky
        print(f"{SCRIPT_NAME} {tool} - verze: {SCRIPT_VERSION} ({SCRIPT_DATE})".replace("  ", " "))
        line()
    try:
        top = {"devices": cmd_devices, "vscode": cmd_vscode, "commands": cmd_commands, "docs": cmd_docs}
        if tool in top:
            return top[tool](parse_args("cpy", argv[1:])) or 0
        if tool not in ("mpy", "cpy"):
            print(HELP_MAIN)
            return 0 if tool in ("", "help", "-h", "--help") else 1
        opts = parse_args(tool, argv[1:])
        commands = CPY_COMMANDS if tool == "cpy" else MPY_COMMANDS
        # Napoveda: prehled (help), k prikazu (help <prikaz>, <prikaz> --help)
        about = opts.args[0].lower() if opts.cmd == "help" and opts.args else \
            (opts.cmd if opts.has("help") and opts.cmd not in (None, "help") else None)
        if about:
            entry = catalog_entry(about, tool)
            if not entry:
                say(col("ERROR", "error") + f": Neznamy prikaz: {about}")
                print(help_overview(tool))
                return 1
            print(help_command(entry, tool))
            return 0
        if opts.cmd in (None, "help") or opts.has("help"):
            print(help_overview(tool))
            return 0
        if opts.cmd == "devices":
            cmd_devices(opts)
            return 0
        if opts.cmd not in commands:
            say(col("ERROR", "error") + f": Neznamy prikaz: {opts.cmd}")
            print(help_overview(tool))
            return 1
        fn, allowed = commands[opts.cmd]
        unknown = set(opts.flags) - allowed - {"yes"}
        if unknown:
            raise CpyError(f"Neznama volba pro '{opts.cmd}': " + ", ".join("--" + f for f in sorted(unknown)))
        rc = fn(Board(opts), opts) if tool == "cpy" else fn(opts)
        return rc if isinstance(rc, int) else 0
    except CpyError as e:
        say(col("ERROR", "error") + ": " + str(e))
        return 1
    except KeyboardInterrupt:
        say()
        say("Preruseno.", "warn")
        return 130


if __name__ == "__main__":
    use_venv()
    sys.exit(main(sys.argv[1:]))
