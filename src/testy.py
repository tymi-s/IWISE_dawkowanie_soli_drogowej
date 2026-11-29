# -*- coding: utf-8 -*-
"""
TESTY POPRAWNOŚCI systemu (uruchomienie: python testy.py  albo  pytest testy.py).

Sprawdzamy:
  1. funkcje przynależności (wartości w punktach charakterystycznych),
  2. podział Ruspiniego (suma przynależności = 1) dla zmiennych wejściowych,
  3. kompletność i spójność bazy reguł (każda kombinacja zbiorów pokryta dokładnie raz),
  4. zgodność naszego silnika z biblioteką scikit-fuzzy (operatory min/max) oraz ze wzorem
     analitycznym dla operatorów prod/sum używanych w modelu,
  5. monotoniczność (więcej opadu / wilgoci / mrozu -> nie mniej soli),
  6. zgodność z tabelą dawek z rozporządzenia (w rdzeniach pasm temperatury),
  7. zakres wyjścia, warstwę decyzyjną, eksport .fis, symulację i model fizyczny.
"""
from __future__ import annotations

import itertools
import sys
import tempfile
from pathlib import Path

import numpy as np

from decyzja import podejmij_decyzje
from eksport_fis import do_formatu_fis, zapisz_fis
from model_fizyczny import SYTUACJE_TESTOWE, przedzial_dawki, stezenie_nacl
from model_sol import zbuduj_model, zbuduj_model_bazowy
from silnik_mamdani import trapmf, trimf
from symulacja import lista_scenariuszy, podsumuj, symuluj, wczytaj_scenariusz

MODEL = zbuduj_model()


# ----------------------------------------------------------------------------- 1
def test_funkcje_przynaleznosci():
    assert np.allclose(trimf([0, 1, 2, 3, 4], 0, 2, 4), [0, 0.5, 1, 0.5, 0])
    assert np.allclose(trimf([-5, -2.5, 0, 2.5, 5], -5, 0, 5), [0, 0.5, 1, 0.5, 0])
    assert np.allclose(trapmf([0, 1, 2, 3, 4, 5], 0, 2, 3, 5), [0, 0.5, 1, 1, 0.5, 0])
    # zbiory "otwarte" (ramiona) - jak w MATLAB-ie
    assert np.allclose(trapmf([-15, -12, -10.5, -9.5], -15, -15, -11.5, -9.5), [1, 1, 0.5, 0])
    assert np.allclose(trapmf([1.5, 5], -0.5, 1.5, 5, 5), [1, 1])


# ----------------------------------------------------------------------------- 2
def test_podzial_ruspiniego():
    for zm in MODEL.wejscia:
        x = zm.siatka(2001)
        suma = sum(z.mu(x) for z in zm.zbiory)
        assert np.allclose(suma, 1.0), f"{zm.nazwa}: suma przynależności ≠ 1"


# ----------------------------------------------------------------------------- 3
def test_kompletnosc_i_spojnosc_regul():
    T = [z.nazwa for z in MODEL.zmienna("temperatura").zbiory]
    P = [z.nazwa for z in MODEL.zmienna("opad").zbiory]
    RH = [z.nazwa for z in MODEL.zmienna("wilgotnosc").zbiory]
    for t, p, rh in itertools.product(T, P, RH):
        kombinacja = {"temperatura": t, "opad": p, "wilgotnosc": rh}
        pasujace = [r for r in MODEL.reguly
                    if all(kombinacja[k] == v for k, v in r.przeslanki.items())]
        assert len(pasujace) >= 1, f"Kombinacja {kombinacja} nie jest pokryta żadną regułą"
        assert len({r.konkluzja for r in pasujace}) == 1, f"Sprzeczne reguły dla {kombinacja}"
    # na gęstej siatce zawsze działa co najmniej jedna reguła
    for t in np.linspace(-15, 5, 41):
        for p in np.linspace(0, 5, 21):
            for rh in np.linspace(20, 100, 17):
                w = MODEL.wnioskuj(temperatura=t, opad=p, wilgotnosc=rh)
                assert w.sily_regul.max() > 0.0


# ----------------------------------------------------------------------------- 4
def _model_skfuzzy(model):
    import skfuzzy as fuzz
    from skfuzzy import control as ctrl
    fun = {"trimf": fuzz.trimf, "trapmf": fuzz.trapmf}
    siatki = {"temperatura": 2001, "opad": 1001, "wilgotnosc": 801}
    zmienne = {}
    for zm in model.wejscia:
        u = np.linspace(zm.zakres[0], zm.zakres[1], siatki[zm.nazwa])
        a = ctrl.Antecedent(u, zm.nazwa)
        for z in zm.zbiory:
            a[z.nazwa] = fun[z.typ](u, list(z.parametry))
        zmienne[zm.nazwa] = a
    wy = model.wyjscie
    c = ctrl.Consequent(np.linspace(wy.zakres[0], wy.zakres[1], model.punkty), wy.nazwa)
    for z in wy.zbiory:
        c[z.nazwa] = fun[z.typ](c.universe, list(z.parametry))
    reguly = []
    for r in model.reguly:
        przes = [zmienne[k][v] for k, v in r.przeslanki.items()]
        warunek = przes[0]
        for p in przes[1:]:
            warunek = warunek & p
        reguly.append(ctrl.Rule(warunek, c[r.konkluzja]))
    return ctrl.ControlSystemSimulation(ctrl.ControlSystem(reguly))


def test_zgodnosc_ze_scikit_fuzzy():
    """scikit-fuzzy obsługuje klasyczne operatory min/max - porównujemy więc nasz silnik
    w tej konfiguracji (ta sama baza wiedzy). Sprawdza rozmywanie, reguły, implikację,
    agregację i środek ciężkości."""
    try:
        import skfuzzy  # noqa: F401
    except ImportError:
        print("    (pominięto - brak biblioteki scikit-fuzzy: pip install scikit-fuzzy)")
        return
    model_minmax = MODEL.kopia(operator_and="min", implikacja="min", agregacja="max")
    sim = _model_skfuzzy(model_minmax)
    rng = np.random.default_rng(0)
    roznice = []
    for _ in range(300):
        t, p, rh = rng.uniform(-15, 5), rng.uniform(0, 5), rng.uniform(20, 100)
        sim.input["temperatura"], sim.input["opad"], sim.input["wilgotnosc"] = t, p, rh
        sim.compute()
        roznice.append(abs(sim.output["dawka"] - model_minmax.oblicz(temperatura=t, opad=p, wilgotnosc=rh)))
    print(f"    max różnica względem scikit-fuzzy: {max(roznice):.4f} g/m² (300 losowych punktów)")
    assert max(roznice) < 0.05


def _pole_i_srodek(zbior):
    """Pole i środek ciężkości funkcji trójkątnej/trapezowej - wzory analityczne."""
    p = zbior.parametry
    a, b, c, d = (p[0], p[1], p[1], p[2]) if zbior.typ == "trimf" else p
    pole = (d + c - a - b) / 2.0
    srodek = ((d * d + c * d + c * c) - (a * a + a * b + b * b)) / (3.0 * (d + c - a - b))
    return pole, srodek


def test_wzor_analityczny_prod_sum():
    """Dla implikacji prod i agregacji sum środek ciężkości ma postać zamkniętą:
    D = Σ w_i·P_k·s_k / Σ w_i·P_k  (w_i - siła reguły, P_k, s_k - pole i środek zbioru
    konkluzji). Porównujemy z wynikiem numerycznym silnika."""
    stale = {z.nazwa: _pole_i_srodek(z) for z in MODEL.wyjscie.zbiory}
    rng = np.random.default_rng(2)
    roznice = []
    for _ in range(300):
        t, p, rh = rng.uniform(-15, 5), rng.uniform(0, 5), rng.uniform(20, 100)
        w = MODEL.wnioskuj(temperatura=t, opad=p, wilgotnosc=rh)
        licznik = sum(s * stale[r.konkluzja][0] * stale[r.konkluzja][1]
                      for s, r in zip(w.sily_regul, MODEL.reguly))
        mianownik = sum(s * stale[r.konkluzja][0] for s, r in zip(w.sily_regul, MODEL.reguly))
        roznice.append(abs(w.wartosc - licznik / mianownik))
    print(f"    max różnica względem wzoru analitycznego: {max(roznice):.5f} g/m²")
    assert max(roznice) < 0.01


# ----------------------------------------------------------------------------- 5
def test_monotonicznosc():
    """Więcej opadu / wilgoci / mrozu -> nie mniej soli. (Przy operatorach min/max ten test
    NIE przechodził - "garby" do 0,9 g/m² w strefach przejścia; stąd wybór prod/sum.)"""
    T = np.linspace(-15, 5, 81)
    P = np.linspace(0, 5, 51)
    RH = np.linspace(20, 100, 41)
    tol = 1e-6
    # więcej opadu -> nie mniej soli (dla każdej temperatury i wilgotności)
    for t in T:
        for rh in (50, 78, 85, 95):
            d = [MODEL.oblicz(temperatura=t, opad=p, wilgotnosc=rh) for p in P]
            assert np.all(np.diff(d) >= -tol), f"Dawka maleje ze wzrostem opadu (T={t}, RH={rh})"
    # wyższa wilgotność (bez opadu) -> nie mniej soli
    for t in T:
        d = [MODEL.oblicz(temperatura=t, opad=0.0, wilgotnosc=rh) for rh in RH]
        assert np.all(np.diff(d) >= -tol), f"Dawka maleje ze wzrostem wilgotności (T={t})"
    # chłodniej -> nie mniej soli, ale tylko do -10 °C (poniżej rozporządzenie wymaga
    # mieszaniny NaCl+CaCl2 w mniejszych dawkach - spadek jest zamierzony)
    T_ciepla = np.linspace(-10.0, 5, 61)
    for p in (0.0, 0.4, 1.5, 4.0):
        for rh in (50, 85, 95):
            d = [MODEL.oblicz(temperatura=t, opad=p, wilgotnosc=rh) for t in T_ciepla]
            assert np.all(np.diff(d) <= tol), f"Dawka rośnie z temperaturą (P={p}, RH={rh})"


# ----------------------------------------------------------------------------- 6
def test_zgodnosc_z_rozporzadzeniem():
    # wszystkie temperatury całkowite z tabeli rozporządzenia: 0, -1, ..., -15 °C
    for t in range(0, -16, -1):
        for sytuacja, opis, p, rh in SYTUACJE_TESTOWE:
            lo, hi = przedzial_dawki(sytuacja, t)
            d = MODEL.oblicz(temperatura=t, opad=p, wilgotnosc=rh)
            assert lo - 1e-6 <= d <= hi + 1e-6, f"{opis}, T={t}: {d:.1f} poza [{lo}, {hi}]"


# ----------------------------------------------------------------------------- 7
def test_zakres_wyjscia_i_przypadki_skrajne():
    rng = np.random.default_rng(1)
    for _ in range(500):
        d = MODEL.oblicz(temperatura=rng.uniform(-15, 5), opad=rng.uniform(0, 5),
                         wilgotnosc=rng.uniform(20, 100))
        assert -1e-9 <= d <= 30.0
    for t in (2.0, 3.5, 5.0):                       # nawierzchnia dodatnia -> brak soli
        assert MODEL.oblicz(temperatura=t, opad=3.0, wilgotnosc=95) < 1e-6
    for t in (-1, -5, -9, -14):                     # sucho -> brak soli
        assert MODEL.oblicz(temperatura=t, opad=0.0, wilgotnosc=50) < 1e-6
    w = MODEL.wnioskuj(temperatura=-30, opad=9, wilgotnosc=10)   # spoza zakresu -> przycięcie
    assert set(w.poza_zakresem) == {"temperatura", "opad", "wilgotnosc"}


def test_decyzja():
    assert podejmij_decyzje(2.4, -3, 0.5, 90).nastawa == 0
    assert podejmij_decyzje(2.6, -3, 0.5, 90).nastawa == 5
    assert podejmij_decyzje(16.4, -3, 0.5, 90).nastawa == 16
    assert podejmij_decyzje(35.0, -8, 3, 90).nastawa == 30
    assert "CaCl" in podejmij_decyzje(15.0, -12, 0.5, 90).srodek
    d = podejmij_decyzje(10.0, -3, 0.5, 90, dlugosc_km=10, szerokosc_m=7)
    assert abs(d.zuzycie_kg - 700.0) < 1e-9        # 10 g/m² × 70 000 m² = 700 kg


def test_eksport_fis():
    tekst = do_formatu_fis(MODEL)
    assert "Type='mamdani'" in tekst and "NumRules=25" in tekst and "NumInputs=3" in tekst
    reguly = tekst.split("[Rules]")[1].strip().splitlines()
    assert len(reguly) == 25
    assert reguly[0].startswith("5 0 0, 1 (1) : 1")             # R1: dodatnia -> zero
    with tempfile.TemporaryDirectory() as tmp:
        assert zapisz_fis(MODEL, Path(tmp) / "x.fis").exists()


def test_symulacja():
    scen = lista_scenariuszy()
    assert scen, "Brak plików scenariuszy w katalogu dane/"
    for nazwa, sciezka in scen.items():
        w = symuluj(wczytaj_scenariusz(sciezka))
        assert (w["nastawa_FIS"] >= 0).all()
        if "sucha" in nazwa:
            assert w["nastawa_FIS"].sum() == 0, "Na suchej nawierzchni FIS nie powinien sypać"
        assert len(podsumuj(w)) == 3


def test_model_fizyczny():
    assert abs(float(stezenie_nacl(-6.56)) - 10.0) < 0.2       # 10 % NaCl zamarza ok. -6,6 °C
    assert abs(float(stezenie_nacl(-21.1)) - 23.2) < 0.2       # eutektyka
    assert float(stezenie_nacl(1.0)) == 0.0


def test_model_bazowy_dziala():
    m1 = zbuduj_model_bazowy()
    assert 0.0 <= m1.oblicz(temperatura=-5, opad=1) <= 30.0


# -----------------------------------------------------------------------------
def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    testy = [(n, f) for n, f in globals().items() if n.startswith("test_") and callable(f)]
    bledy = 0
    for nazwa, f in testy:
        try:
            f()
            print(f"[OK]    {nazwa}")
        except AssertionError as e:
            bledy += 1
            print(f"[BŁĄD]  {nazwa}: {e}")
    print(f"\n{len(testy) - bledy}/{len(testy)} testów zaliczonych.")
    return 1 if bledy else 0


if __name__ == "__main__":
    sys.exit(main())
