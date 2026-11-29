# code.py - prakticky test grafu (.\cpy plot): simulovany motor kola
#
# Deska nic neovlada - motor jen pocita (zadne kabely, zadny robot).
# Po stisku tlacitka posila data, ktera umi nakreslit .\cpy plot.
#
# Jak vyzkouset:
#   1. .\cpy upload        nahraje code.py na desku (CIRCUITPY)
#   2. .\cpy plot --y2=3         graf v case: PWM vlevo, rychlost na prave ose
#                                (deska se tim nerestartuje)
#      .\cpy plot --split        totez, kazda hodnota ve vlastnim panelu
#      .\cpy plot --x=2 --y=3    zavislost: rychlost podle PWM (tecky)
#   3. na desce:  A = prubeh 20 s (rozjezd, drzeni, skok, dojezd)
#                 B = charakteristika (PWM po schodech 0..250, asi 31 s)
#      Behem mereni ho kterekoli tlacitko ukonci.
#   4. po konci zase A nebo B -> dalsi mereni (graf pokracuje dal)
#
# Kazdy radek dat (v obou rezimech stejne):
#     cas [s], PWM [0-255], rychlost kola [m/s]
# Rychlost je v jednotkach SI (m/s), proto 3 desetinna mista (0.172) -
# s jednim (0.2) by se ztratila skoro cela informace.
# .\cpy plot:              osa X = cas, krivky PWM a rychlost NA JEDNE OSE -
#                          rychlost (0 az 0,23) vedle PWM (0 az 255) splyne s nulou
# .\cpy plot --y2=3:       rychlost na prave ose Y s vlastnim meritkem
# .\cpy plot --split:      PWM a rychlost kazda ve svem panelu
# .\cpy plot --x=2 --y=3:  osa X = PWM (2. cislo), tecky = rychlost (3. cislo)
#                          (bez --y=3 by se jako tecky kreslil i cas)
# Cas bezi od spusteni programu, takze dalsi mereni se v grafu prida
# vpravo za predchozi (nevrati se na zacatek osy).
# Textove radky (napoveda nize) graf preskoci - kresli jen radky s cisly.
# Radek "#plot: cas [s], PWM, rychlost [m/s]" (HLAVICKA) da hodnotam jmena:
# legenda a osa X pak misto "2. cislo" ukazuji "PWM" atd.
#
# Co by melo byt v grafu videt:
#   A (prubeh), v case: PWM 0, rozjezd na 200, drzeni, skok na 100, dojezd;
#       rychlost se zpozduje (setrvacnost), pod PWM 40 kolo stoji
#       (mrtve pasmo), drobny sum mereni.
#   A, s --x=2 --y=3: smycka - pri rozjezdu je rychlost mensi nez pri dojezdu
#       se stejnym PWM (hystereze kvuli setrvacnosti).
#   B (charakteristika), s --x=2 --y=3: jedna krivka - do PWM 40 nula, pak
#       primka az k asi 0,22 m/s (ustalena rychlost pro kazde PWM).

import random
import time

import picoed

PERIODA_S = 0.05            # 20 radku za sekundu (prubeh)
DELKA_S = 20.0              # delka prubehu
KROK_PWM = 10               # charakteristika: PWM 0, 10, ..., 250
USTALENI_S = 1.2            # charakteristika: cekani na ustaleni na schodu
MRTVE_PASMO = 40            # pod timto PWM se motor netoci
MAX_RYCHLOST = 0.23         # m/s pri PWM 255 (v kurzu jednotky SI)
SETRVACNOST_S = 0.4         # casova konstanta motoru (za 0,4 s 63 % zmeny)

# Jmena hodnot pro legendu grafu (nepovinne). Vypisuje se na zacatku KAZDEHO
# mereni - graf se mohl otevrit az po startu programu a prvni by zmeskal.
HLAVICKA = "#plot: cas [s], PWM, rychlost [m/s]"


def pwm_profil(t):
    """Jake PWM posila prubeh v case t (s od startu mereni)."""
    if t < 2:
        return 0
    if t < 6:
        return int(200 * (t - 2) / 4)          # rozjezd 0 -> 200 za 4 s
    if t < 10:
        return 200
    if t < 14:
        return 100                              # skok dolu
    if t < 18:
        return int(100 * (18 - t) / 4)         # dojezd 100 -> 0
    return 0


class Motor:
    """Model motoru kola: mrtve pasmo a setrvacnost (zmena rychlosti
    neni okamzita, rychlost se k cilove blizi postupne)."""

    def __init__(self):
        self.rychlost = 0.0

    def krok(self, pwm, dt):
        if pwm < MRTVE_PASMO:
            cil = 0.0
        else:
            cil = MAX_RYCHLOST * (pwm - MRTVE_PASMO) / (255 - MRTVE_PASMO)
        self.rychlost += (cil - self.rychlost) * dt / SETRVACNOST_S
        return self.rychlost


def zmer(motor):
    """Rychlost, jak by ji namerilo cidlo (se sumem, nikdy zaporna)."""
    return max(0.0, motor.rychlost + random.uniform(-0.002, 0.002))


def preruseno():
    """Stisk kterehokoli tlacitka behem mereni = konec."""
    return picoed.button_a.was_pressed() or picoed.button_b.was_pressed()


def ukaz(text):
    """Znak na displeji Pico:ed (kdyz displej neni, nevadi)."""
    try:
        picoed.display.show(text)
    except Exception:
        pass


def mereni(delka_s=DELKA_S, zacatek_programu=None):
    """Prubeh: kazdych PERIODA_S vypise radek cas, PWM, rychlost.
    Vypsany cas je od zacatek_programu (vychozi: od zacatku mereni),
    PWM se ridi casem od zacatku mereni. Tlacitko mereni ukonci drive.
    Vraci pocet vypsanych radku."""
    motor = Motor()
    start = time.monotonic()
    if zacatek_programu is None:
        zacatek_programu = start
    dalsi = start
    radku = 0
    print(HLAVICKA)
    picoed.led.on()
    while True:
        t = time.monotonic() - start
        if t >= delka_s or preruseno():
            break
        pwm = pwm_profil(t)
        motor.krok(pwm, PERIODA_S)
        print(f"{time.monotonic() - zacatek_programu:.2f}, {pwm}, {zmer(motor):.3f}")
        radku += 1
        dalsi += PERIODA_S
        cekej = dalsi - time.monotonic()
        if cekej > 0:
            time.sleep(cekej)
    picoed.led.off()
    return radku


def charakteristika(zacatek_programu=None):
    """Staticka charakteristika: PWM po schodech 0, KROK_PWM, ..., 250.
    Na kazdem schodu pocka USTALENI_S (rychlost se ustali) a vypise JEDEN
    radek cas, PWM, rychlost. V grafu .\\cpy plot --x=2 --y=3 je to ustalena
    rychlost podle PWM. Tlacitko mereni ukonci drive. Vraci pocet radku."""
    motor = Motor()
    start = time.monotonic()
    if zacatek_programu is None:
        zacatek_programu = start
    radku = 0
    print(HLAVICKA)
    picoed.led.on()
    for pwm in range(0, 256, KROK_PWM):
        konec_schodu = time.monotonic() + USTALENI_S
        while time.monotonic() < konec_schodu:
            if preruseno():
                picoed.led.off()
                return radku
            motor.krok(pwm, PERIODA_S)
            time.sleep(PERIODA_S)
        print(f"{time.monotonic() - zacatek_programu:.2f}, {pwm}, {zmer(motor):.3f}")
        radku += 1
    picoed.led.off()
    return radku


def main():
    zacatek_programu = time.monotonic()
    while True:
        print("Graf: spust .\\cpy plot --y2=3 (nebo --split, --x=2 --y=3) a stiskni "
              "A = prubeh 20 s, B = charakteristika")
        ukaz("?")
        while True:
            if picoed.button_a.was_pressed():
                ukaz(">")
                radku = mereni(DELKA_S, zacatek_programu)
                break
            if picoed.button_b.was_pressed():
                ukaz("C")
                radku = charakteristika(zacatek_programu)
                break
            time.sleep(0.02)
        print(f"Konec mereni ({radku} radku).")


if __name__ == "__main__":
    main()
