# -*- coding: utf-8 -*-
"""
WARSTWA DECYZYJNA - zamienia wynik FIS (dawkę w g/m²) na konkretne polecenie dla piaskarki.

To NIE jest część wnioskowania rozmytego - to ostre ograniczenia techniczne i prawne,
nałożone na wynik FIS (tak działa każdy sterownik: regulator + ograniczenia wykonawcze):
  * rozsypywarki pracują w zakresie 5-30 g/m² [GDDKiA]  -> nastawa minimalna 5 g/m²,
  * dawka < 2,5 g/m² (połowa najmniejszej nastawy) -> nie posypujemy; 2,5-5 g/m² -> 5 g/m²
    (wynik FIS zaokrąglamy do najbliższej nastawy możliwej do wykonania),
  * maks. dawka NaCl w rozporządzeniu = 30 g/m²,
  * poniżej -10 °C rozporządzenie nie przewiduje samej NaCl -> mieszanina NaCl + CaCl2.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List

PROG_POMINIECIA = 2.5           # g/m² (połowa nastawy minimalnej)
NASTAWA_MIN = 5.0               # g/m²
NASTAWA_MAX = 30.0              # g/m²
GRANICA_NACL = -10.0            # °C
PROG_OPADU = 0.15               # mm/h - poniżej uznajemy, że nie pada
PROG_PLUGA = 1.0                # mm/h (≈ 1 cm śniegu/h) - najpierw odśnieżanie mechaniczne


@dataclass
class Decyzja:
    dawka_fis: float            # wynik FIS [g/m²]
    nastawa: float              # nastawa rozsypywarki [g/m²], 0 = nie posypujemy
    srodek: str                 # rodzaj środka
    dzialanie: str              # co robi kierowca piaskarki
    zuzycie_kg: float           # zużycie soli na zadanym odcinku [kg]
    uwagi: List[str] = field(default_factory=list)

    @property
    def posypujemy(self) -> bool:
        return self.nastawa > 0


def podejmij_decyzje(dawka_fis: float, temperatura: float, opad: float, wilgotnosc: float,
                     dlugosc_km: float = 10.0, szerokosc_m: float = 7.0) -> Decyzja:
    """Zamienia dawkę z FIS na nastawę rozsypywarki, rodzaj środka i działanie."""
    uwagi: List[str] = []
    if dawka_fis is None or math.isnan(dawka_fis):
        return Decyzja(float("nan"), 0.0, "-", "BŁĄD: żadna reguła nie zadziałała - sprawdź dane",
                       0.0, ["Brak aktywnych reguł"])

    if dawka_fis < PROG_POMINIECIA:
        nastawa = 0.0
    else:
        nastawa = float(min(max(round(dawka_fis), NASTAWA_MIN), NASTAWA_MAX))

    pada = opad >= PROG_OPADU
    if nastawa == 0:
        srodek = "-"
        if temperatura > 0.5:
            dzialanie = "Brak posypywania - nawierzchnia dodatnia, monitoring"
        elif not pada and wilgotnosc < 76:
            dzialanie = "Brak posypywania - sucha nawierzchnia i suche powietrze"
        else:
            dzialanie = "Brak posypywania - zagrożenie pomijalne, monitoring"
    else:
        if temperatura < GRANICA_NACL:
            srodek = "mieszanina NaCl + CaCl₂ (2:1…3:1)"
            uwagi.append("Poniżej -10 °C rozporządzenie nie przewiduje samej NaCl.")
        else:
            srodek = "sól zwilżona NaCl (70 % soli + 30 % solanki)"
        if not pada:
            dzialanie = "Posypywanie prewencyjne (szron / gołoledź)"
        elif opad >= PROG_PLUGA and temperatura <= 0.5:
            dzialanie = "Pług (jeśli pada śnieg), potem posypywanie"
            uwagi.append("Środki chemiczne stosuje się po mechanicznym usunięciu śniegu [R].")
        else:
            dzialanie = "Posypywanie w trakcie opadu"
        if temperatura < GRANICA_NACL and opad >= PROG_PLUGA:
            uwagi.append("Rozważ materiały uszorstniające (piasek 0,1-1 mm, kruszywo do 4 mm).")

    powierzchnia_m2 = dlugosc_km * 1000.0 * szerokosc_m
    zuzycie_kg = nastawa * powierzchnia_m2 / 1000.0
    return Decyzja(float(dawka_fis), nastawa, srodek, dzialanie, zuzycie_kg, uwagi)
