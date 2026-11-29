# -*- coding: utf-8 -*-
"""
STRATEGIE PORÓWNAWCZE - do oceny, co daje logika rozmyta.

1) Tabela ostra ("klasyczny system ekspertowy"): TA SAMA baza wiedzy co FIS
   (te same tabele reguł), ale zbiory są ostre - wartość należy do jednego przedziału,
   a dawka to wartość reprezentatywna zbioru konkluzji. Różnica względem FIS wynika
   więc wyłącznie z rozmycia, a nie z innej wiedzy.
2) Stała dawka ("praktyka uproszczona"): posyp zawsze tą samą dawką, gdy nawierzchnia
   ma ≤ +1 °C - bez patrzenia na opad i wilgotność.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from model_sol import (GRANICE_TEMPERATURY, KOLUMNY_P, KOLUMNY_RH, TABELA_BEZ_OPADU,
                       TABELA_Z_OPADEM, zmienna_dawka)
from silnik_mamdani import defuzyfikuj


@lru_cache(maxsize=1)
def wartosci_reprezentatywne() -> dict:
    """Dawka odpowiadająca każdemu zbiorowi wyjściowemu = jego środek ciężkości."""
    wyj = zmienna_dawka()
    y = wyj.siatka(1001)
    return {z.nazwa: defuzyfikuj(y, z.mu(y)) for z in wyj.zbiory}


def zbior_ostry_temperatury(t: float) -> str:
    g1, g2, g3, g4 = GRANICE_TEMPERATURY
    if t > g4:
        return "dodatnia"
    if t > g3:
        return "okolo_zera"
    if t > g2:
        return "umiarkowany_mroz"
    if t > g1:
        return "silny_mroz"
    return "bardzo_silny_mroz"


def zbior_ostry_opadu(p: float) -> str:
    if p < 0.15:
        return "brak"
    if p < 1.0:
        return "slaby"
    if p < 2.5:
        return "umiarkowany"
    return "silny"


def zbior_ostry_wilgotnosci(rh: float) -> str:
    if rh < 76:
        return "niska"
    if rh < 85:
        return "podwyzszona"
    return "wysoka"


def dawka_tabela_ostra(temperatura: float, opad: float, wilgotnosc: float) -> float:
    """Ta sama wiedza co w FIS, ale z ostrymi progami (bez interpolacji)."""
    t = zbior_ostry_temperatury(temperatura)
    if t == "dodatnia":
        konkl = "zero"
    else:
        p = zbior_ostry_opadu(opad)
        if p == "brak":
            konkl = TABELA_BEZ_OPADU[t][KOLUMNY_RH.index(zbior_ostry_wilgotnosci(wilgotnosc))]
        else:
            konkl = TABELA_Z_OPADEM[t][KOLUMNY_P.index(p)]
    return float(wartosci_reprezentatywne()[konkl])


def dawka_stala(temperatura: float, opad: float, wilgotnosc: float,
                dawka: float = 15.0, prog_temperatury: float = 1.0) -> float:
    """Praktyka uproszczona: stała dawka, gdy T_n ≤ +1 °C (opad i wilgotność pomijane)."""
    return float(dawka) if temperatura <= prog_temperatury else 0.0


def przeglad(funkcja, temperatury: np.ndarray, opad: float, wilgotnosc: float) -> np.ndarray:
    return np.array([funkcja(t, opad, wilgotnosc) for t in temperatury])
