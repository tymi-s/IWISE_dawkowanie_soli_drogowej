# -*- coding: utf-8 -*-
"""
MODEL ODNIESIENIA (fizyka + przepisy) - służy wyłącznie do OCENY POPRAWNOŚCI systemu FIS.

1) Fizyka solanki NaCl (Bodnar 1993, Geochimica et Cosmochimica Acta 57: 683-684):
   stężenie NaCl [% mas.] potrzebne, aby woda nie zamarzła w temperaturze T < 0 °C:
       c = 1,78·θ - 0,0442·θ² + 0,000557·θ³,   θ = -T  (obniżenie temp. zamarzania, 0…21,2 °C)
   Ilość soli, która utrzyma w stanie ciekłym warstwę wody o grubości h [mm] (1 mm = 1 kg/m²):
       m_soli = 1000·h · c / (100 - c)   [g/m²]
   Eutektyka: ok. 23,2 % NaCl przy ok. -21,1 °C - poniżej tej temperatury NaCl nie działa wcale,
   a już poniżej ok. -10 °C potrzebne ilości gwałtownie rosną.

2) Tabela dawek z Rozporządzenia Ministra Środowiska z 27.10.2005 (Dz.U. 2005 nr 230 poz. 1960),
   Załącznik nr 1 (wartości powtórzone w Tablicy 2 Wytycznych ZUD GDDKiA 2006).
"""
from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np

TEMPERATURA_EUTEKTYCZNA = -21.1     # °C
STEZENIE_EUTEKTYCZNE = 23.2         # % mas. NaCl


def stezenie_nacl(temperatura) -> np.ndarray:
    """Minimalne stężenie solanki NaCl [% mas.], przy którym woda nie zamarza w danej
    temperaturze (równanie Bodnara 1993). Dla T ≥ 0 °C zwraca 0, poniżej eutektyki NaN."""
    t = np.asarray(temperatura, dtype=float)
    theta = np.clip(-t, 0.0, None)
    c = 1.78 * theta - 0.0442 * theta ** 2 + 0.000557 * theta ** 3
    return np.where(t < TEMPERATURA_EUTEKTYCZNA, np.nan, c)


def potrzebna_dawka(temperatura, warstwa_wody_mm) -> np.ndarray:
    """Ilość NaCl [g/m²] utrzymująca warstwę wody h [mm] w stanie ciekłym w temperaturze T."""
    c = stezenie_nacl(temperatura)
    return 1000.0 * np.asarray(warstwa_wody_mm, dtype=float) * c / (100.0 - c)


def chroniona_warstwa(dawka_g_m2, temperatura) -> np.ndarray:
    """Odwrotnie: ile mm wody dana dawka [g/m²] utrzyma w stanie ciekłym w temperaturze T.
    Dla T ≥ 0 °C zwraca inf (woda i tak nie zamarza)."""
    c = stezenie_nacl(temperatura)
    d = np.asarray(dawka_g_m2, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        h = d * (100.0 - c) / (1000.0 * c)
    return np.where(c <= 0, np.inf, h)


# =============================================================================
# TABELA Z ROZPORZĄDZENIA [R] - przedziały dawek [g/m²]
# =============================================================================
# Pasma temperatury nawierzchni w rozporządzeniu (górna, dolna granica):
PASMA: List[Tuple[str, float, float]] = [
    ("do -2 °C", 0.0, -2.0),
    ("-3…-6 °C", -2.0, -6.0),
    ("-7…-10 °C", -6.0, -10.0),
    ("< -10 °C", -10.0, -15.0),
]

# (min, max) dawki dla każdego pasma; w paśmie "< -10 °C" sama NaCl nie jest stosowana,
# wartości dotyczą mieszanin NaCl + CaCl2.
ROZPORZADZENIE: Dict[str, List[Tuple[float, float]]] = {
    "zapobieganie śliskości pośniegowej": [(0, 10), (10, 15), (15, 20), (15, 20)],
    "zapobieganie gołoledzi / oblodzeniu": [(0, 15), (15, 20), (20, 30), (15, 20)],
    "likwidacja gołoledzi / oblodzenia": [(0, 20), (20, 25), (25, 30), (20, 30)],
}

# Jak sytuacje z rozporządzenia odwzorowujemy na wejścia FIS (opad [mm/h], wilgotność [%]).
# Wartości leżą w rdzeniach zbiorów (przynależność = 1).
SYTUACJE_TESTOWE: List[Tuple[str, str, float, float]] = [
    # (sytuacja z rozporządzenia, opis, opad, wilgotność)
    ("zapobieganie śliskości pośniegowej", "początek słabego opadu śniegu", 0.4, 95.0),
    ("zapobieganie gołoledzi / oblodzeniu", "mgła/szron bez opadu, RH > 85 %", 0.0, 95.0),
    ("zapobieganie gołoledzi / oblodzeniu", "umiarkowany opad marznący", 1.5, 95.0),
    ("likwidacja gołoledzi / oblodzenia", "silny opad / oblodzenie", 4.0, 95.0),
]


def pasmo_temperatury(temperatura: float) -> int:
    """Indeks pasma z rozporządzenia (0…3) dla temperatury ≤ 0 °C; -1 dla T > 0 °C.
    Temperatury całkowite przypisujemy jak w tabeli: do -2, -3…-6, -7…-10, < -10."""
    if temperatura > 0:
        return -1
    if temperatura >= -2:
        return 0
    if temperatura >= -6:
        return 1
    if temperatura >= -10:
        return 2
    return 3


def przedzial_dawki(sytuacja: str, temperatura: float) -> Tuple[float, float]:
    """Dopuszczalny przedział dawki [g/m²] z rozporządzenia; (0, 0) dla T > 0 °C."""
    i = pasmo_temperatury(temperatura)
    if i < 0:
        return (0.0, 0.0)
    lo, hi = ROZPORZADZENIE[sytuacja][i]
    return (float(lo), float(hi))


def sytuacja_dla_warunkow(opad: float, wilgotnosc: float):
    """Która sytuacja z tabeli rozporządzenia odpowiada warunkom (ta sama interpretacja
    co w bazie reguł). None = bez opadu i RH < 85 % (prewencja dopuszczalna, niewymagana)."""
    if opad >= 2.5:
        return "likwidacja gołoledzi / oblodzenia"
    if opad >= 1.0:
        return "zapobieganie gołoledzi / oblodzeniu"
    if opad >= 0.15:
        return "zapobieganie śliskości pośniegowej"
    if wilgotnosc >= 85:
        return "zapobieganie gołoledzi / oblodzeniu"
    return None


def _przedzial_w_punkcie(temperatura: float, opad: float, wilgotnosc: float) -> Tuple[float, float]:
    if opad < 0.15 and wilgotnosc < 76:          # sucho - sól zbędna (NaCl nie wchłania wilgoci)
        return (0.0, 0.0)
    if temperatura > 1.0:                        # nawierzchnia wyraźnie dodatnia - woda nie zamarza
        return (0.0, 0.0)
    sytuacja = sytuacja_dla_warunkow(opad, wilgotnosc)
    if temperatura > 0.0:                        # 0…+1 °C: prewencja dopuszczalna [G], niewymagana
        sytuacja = sytuacja or "zapobieganie gołoledzi / oblodzeniu"
        return (0.0, przedzial_dawki(sytuacja, 0.0)[1])
    if sytuacja is None:                         # RH 76-85 %, bez opadu: prewencja dopuszczalna
        return (0.0, przedzial_dawki("zapobieganie gołoledzi / oblodzeniu", temperatura)[1])
    return przedzial_dawki(sytuacja, temperatura)


def przedzial_akceptowalny(temperatura: float, opad: float, wilgotnosc: float,
                           tol_T: float = 0.5, tol_RH: float = 3.0,
                           tol_opadu: float = 0.25) -> Tuple[float, float]:
    """Dopuszczalny przedział dawki wg rozporządzenia z uwzględnieniem dokładności pomiaru:
    temperatura nawierzchni ±0,5 °C, wilgotność ±3 %, opad ±25 % (min. ±0,1 mm/h - pomiar
    opadu, zwłaszcza śniegu, jest mało dokładny). Bierzemy sumę przedziałów dla skrajnych
    kombinacji wejść. Przy 0…+1 °C prewencja jest dopuszczalna (GDDKiA: od +1 °C)."""
    d_p = max(0.1, tol_opadu * opad)
    przedzialy = [_przedzial_w_punkcie(t, max(0.0, p), rh)
                  for t in (temperatura - tol_T, temperatura + tol_T)
                  for p in (opad - d_p, opad + d_p)
                  for rh in (wilgotnosc - tol_RH, wilgotnosc + tol_RH)]
    return (min(p[0] for p in przedzialy), max(p[1] for p in przedzialy))


# Przeliczenie jednostek amerykańskich [M]: 1 lb/lane-mile -> g/m² (pas 12 ft = 3,6576 m)
LB_NA_LANE_MILE_W_G_M2 = 453.59237 / (1609.344 * 3.6576)    # ≈ 0,0771 g/m²


if __name__ == "__main__":
    print("T [°C] | stężenie NaCl [%] | sól na 0,1 / 0,2 / 0,3 mm wody [g/m²]")
    for t in (-1, -2, -4, -6, -8, -10, -12, -15, -20):
        c = float(stezenie_nacl(t))
        d = [float(potrzebna_dawka(t, h)) for h in (0.1, 0.2, 0.3)]
        print(f"{t:6.0f} | {c:17.2f} | {d[0]:6.1f} / {d[1]:6.1f} / {d[2]:6.1f}")
    print(f"100 lb/lane-mile = {100 * LB_NA_LANE_MILE_W_G_M2:.1f} g/m²")
